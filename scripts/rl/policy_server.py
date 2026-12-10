#!/usr/bin/env python3
"""
policy_server.py — serves the trained RL agent so the PCF can BE the agent.

The patched PCF (src/pcf/context.c:pcf_npcf_handel_congestion_qos via
src/pcf/rl_client.c) POSTs the realistic congestion state here each NWDAF
cycle; we run the trained policy and return a reduction_rate in [0.4, 1.0]
(the same quantity the hardcoded ladder produced). This is the bridge that
makes "the PCF is an RL agent" literal — inference only, no per-flow leakage
(uses the realistic observation).

CONTROL PLANE (for back-to-back testbed A/B without restarting the PCF):
  The PCF always runs in RL_MODE=live and POSTs /policy every NWDAF cycle,
  passing its own heuristic ladder value as `current_reduction_rate`. We can
  therefore emulate every baseline from HERE, keeping the PCF + its SM-policy
  associations up the whole time:
     serve_mode=rl        -> return the trained model's action  (the agent)
     serve_mode=heuristic -> echo current_reduction_rate        (Fatemeh's ladder)
     serve_mode=static    -> return 1.0                         (no throttle)
  Switch at runtime (no restart):  POST /mode {"mode":"rl","model":"concave"}

Run (no cluster needed):
  python3 policy_server.py --model ppo_concave.zip --port 8090

Request  (POST /policy):
  {"congestion_level":42,"prev_congestion_level":30,"current_reduction_rate":0.8,
   "seconds_since_action":5,"improvement_count":0}
Response:
  {"reduction_rate":0.70,"nongbr_mbr_mbps":10.5,"mode":"rl","model":"ppo_concave.zip"}
"""
from __future__ import annotations
import argparse, json, os, threading, socket, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np

from simulator import SimConfig
# realistic-obs layout must match env.SliceEnv._make_obs(obs_mode="realistic")

CFG = SimConfig()

# ── LIVE UPF per-flow telemetry ───────────────────────────────────────────────
# The agent (obs_mode="upf") observes the per-flow state the UPF actually exposes
# via its QoS-monitoring stream: per-flow downlink throughput + delay. We subscribe
# to the UPF event-exposure (nupf-ee) like the upf-subscriber does, receive the
# periodic QOS_MONITORING notifications, and keep a rolling per-class aggregate.
UPF_EE_URL = os.environ.get("UPF_EE_URL",
                            "http://upf2-service.open5gs.svc.cluster.local:4355/nupf-ee/v1/ee-subscriptions")
UPF_WINDOW_S = 12.0           # aggregate measurements seen in the last N seconds
UPF_HOLD_S = 30.0             # if delivery gaps leave the window empty, hold the last good aggregate this long
GAMING_PORT = 27000
VOICE_PORT = 16385


class UpfState:
    """Rolling per-class (voice/gaming/nongbr) downlink throughput + delay, built
    from the UPF QOS_MONITORING notifications (keyed per distinct flow)."""
    def __init__(self):
        self.lock = threading.Lock()
        self.flows = {}          # (ueIp, srcPort, dstPort) -> dict(cls, thr_mbps, delay_ms, ts)
        self.last_good = None    # last non-empty aggregate (survives delivery gaps)
        self.last_good_ts = 0.0

    @staticmethod
    def _cls_of(dst_port: int) -> str:
        # PORT RANGES (not a single port) so MULTI-gaming/voice flows classify right:
        # gaming iperf 27000+ & RTT probe 27500; non-GBR iperf 6000+ & probe 6500;
        # voice iperf 16385+ & probe 16500. (Single-port map mislabeled 27001+ as voice,
        # distorting the agent's obs in multi-gaming scenarios -> under-throttle.)
        if 27000 <= dst_port <= 27599:
            return "gaming"
        if 6000 <= dst_port <= 6999:
            return "nongbr"
        return "voice"

    @staticmethod
    def _parse_bps(v) -> float:
        try:
            return float(str(v).replace("bps", "").strip()) / 1e6
        except Exception:
            return 0.0

    def ingest(self, obj: dict):
        now = time.time()
        with self.lock:
            for item in obj.get("notificationItems", []) or []:
                ue = item.get("ueIpv4Addr", "?")
                for meas in item.get("QosMonitoringMeasurements", []) or []:
                    qf = meas.get("qosFlow", {}) or {}
                    try:
                        pf = json.loads(qf.get("packFiltId", "{}"))
                        sp = int(pf.get("SrcPort", 0)); dp = int(pf.get("DstPort", 0))
                    except Exception:
                        sp = dp = 0
                    thr = self._parse_bps(meas.get("dlAveThroughput", "0bps"))
                    dly = float(meas.get("dlPacketDelay", 0.0) or 0.0)
                    # TRANSMISSION (ingress, pre-QER) rate — plan §3.3. UPF image >= v16 reports
                    # dlIngressThroughput; older images don't, so fall back to delivered (tx=thr:
                    # the margin then degrades to the old target-only form, never to garbage).
                    tx = self._parse_bps(meas.get("dlIngressThroughput", meas.get("dlAveThroughput", "0bps")))
                    self.flows[(ue, sp, dp)] = dict(cls=self._cls_of(dp), thr_mbps=thr, tx_mbps=tx,
                                                    delay_ms=dly, ts=now)

    def aggregate(self) -> dict:
        """Sum throughput, mean delay, and active flow COUNT per class over the
        recent window (count is needed for per-UE normalization)."""
        now = time.time()
        agg = {c: dict(thr=0.0, tx=0.0, dly=[], flows=0) for c in ("voice", "gaming", "nongbr")}
        with self.lock:
            for (ue, sp, dp), f in list(self.flows.items()):
                if now - f["ts"] > UPF_WINDOW_S:
                    self.flows.pop((ue, sp, dp), None); continue
                a = agg[f["cls"]]; a["thr"] += f["thr_mbps"]; a["tx"] += f.get("tx_mbps", f["thr_mbps"])
                if f["thr_mbps"] > 0.05:
                    a["flows"] += 1
                if f["delay_ms"] > 0:
                    a["dly"].append(f["delay_ms"])
        out = {}
        for c, a in agg.items():
            out[c] = dict(thr_mbps=a["thr"], tx_mbps=a["tx"], n_flows=a["flows"],
                          delay_ms=(sum(a["dly"]) / len(a["dly"]) if a["dly"] else 0.0))
        # Robustness to intermittent notification delivery: if the window is empty
        # (a delivery gap), reuse the last non-empty aggregate for up to UPF_HOLD_S so
        # the agent keeps acting on the real load instead of seeing a phantom "no load".
        nonempty = (out["gaming"]["n_flows"] > 0 or out["nongbr"]["n_flows"] > 0)
        if nonempty:
            self.last_good = out; self.last_good_ts = now
        elif self.last_good is not None and (now - self.last_good_ts) <= UPF_HOLD_S:
            return self.last_good
        return out


UPF = UpfState()


# per-UE offered peak (Mbps) — MUST match simulator.PEAK_PER_UE so train==deploy
PEAK_PER_UE = {"voice": 0.12, "gaming": 12.0, "nongbr": 20.0}


def build_upf_obs(d: dict) -> np.ndarray:
    """obs_mode='upf': per-class downlink throughput + delay from the live UPF
    QoS-monitoring stream (REACTIVE — no current-MBR term). Throughput normalized by
    the FIXED base capacity (CFG.capacity_mbps) — identical to env._make_obs('upf')."""
    a = UPF.aggregate()
    NORM = CFG.capacity_mbps
    red = float(d.get("current_reduction_rate", 1.0))
    cur_mbr = red * CFG.nongbr_mbr_max
    mbr_norm = (cur_mbr - CFG.nongbr_mbr_min) / (CFG.nongbr_mbr_max - CFG.nongbr_mbr_min)
    cong = float(d.get("congestion_level", 0)) / 100.0
    return np.array([
        cong,
        a["voice"]["thr_mbps"] / NORM, a["gaming"]["thr_mbps"] / NORM, a["nongbr"]["thr_mbps"] / NORM,
        a["voice"]["delay_ms"] / 200.0, a["gaming"]["delay_ms"] / 200.0, a["nongbr"]["delay_ms"] / 200.0,
        mbr_norm,
    ], dtype=np.float32)


def build_upf_tx_obs(d: dict) -> np.ndarray:
    """obs_mode='upf_tx' (11 dims): build_upf_obs + per-class TRANSMISSION rate (UPF
    ingress, pre-QER) normalised like throughput — identical to env._make_obs('upf_tx')."""
    base = build_upf_obs(d)
    a = UPF.aggregate()
    NORM = CFG.capacity_mbps
    tx = np.array([a["voice"]["tx_mbps"] / NORM, a["gaming"]["tx_mbps"] / NORM, a["nongbr"]["tx_mbps"] / NORM],
                  dtype=np.float32)
    return np.concatenate([base, tx]).astype(np.float32)


def subscribe_upf(callback_url: str):
    """Subscribe to the UPF nupf-ee QoS-monitoring stream so the UPF POSTs per-flow
    notifications to our /upf-notify. Best-effort; retries a few times."""
    body = {"subscription": {
        "eventList": [{"type": "QOS_MONITORING", "immediateFlag": False,
                       "measurementTypes": ["VOLUME_MEASUREMENT"], "appIds": None,
                       "trafficFilters": None, "granularityOfMeasurement": "PER_FLOW",
                       "reportingSuggestionInfo": {"reportingUrgency": "", "reportingTimeInfo": 0}}],
        "eventNotifyUri": callback_url, "notifyCorrelationId": "rl-policy",
        "eventReportingMode": {"trigger": "PERIODIC", "maxReports": 0, "expiry": "",
                               "repPeriod": 1, "sampRatio": 0, "partitioningCriteria": None,
                               "notifFlag": "", "mutingExcInstructions": {"subscription": "", "bufferedNotifs": ""}},
        "nfId": "rlpcf", "ueIpAddressVersion": "",
        "ueIpAddress": {"ipv4Addr": "", "ipv6Addr": "", "ipv6Prefix": ""},
        "supi": "", "gpsi": "", "pei": "", "anyUe": True, "dnn": "",
        "snssai": {"sst": 0, "sd": ""}}, "supportedFeatures": ""}
    data = json.dumps(body).encode()
    for attempt in range(10):
        try:
            req = urllib.request.Request(UPF_EE_URL, data=data,
                                         headers={"Content-Type": "application/json"})
            r = urllib.request.urlopen(req, timeout=8)
            print(f"[upf-sub] subscribed ({r.status}) callback={callback_url}", flush=True)
            return
        except Exception as e:
            print(f"[upf-sub] subscribe attempt {attempt} failed: {e}", flush=True)
            time.sleep(5)


def build_realistic_obs(d: dict) -> np.ndarray:
    cong      = float(d.get("congestion_level", 0)) / 100.0
    prev_cong = float(d.get("prev_congestion_level", 0)) / 100.0
    red       = float(d.get("current_reduction_rate", 1.0))     # 0.4..1.0
    cur_mbr   = red * CFG.nongbr_mbr_max                          # ladder: MBR = rate * 15
    mbr_norm  = (cur_mbr - CFG.nongbr_mbr_min) / (CFG.nongbr_mbr_max - CFG.nongbr_mbr_min)
    secs      = min(float(d.get("seconds_since_action", 5)), 30) / 30.0
    improve   = min(float(d.get("improvement_count", 0)), 5) / 5.0
    return np.array([cong, prev_cong, mbr_norm, secs, improve], dtype=np.float32)


# throttle floor = nongbr_mbr_min/max so the agent can throttle down to the 2.4M
# survival MBR from the 40M base (reduction ~0.06), not just 0.4.
_RED_FLOOR = round(CFG.nongbr_mbr_min / CFG.nongbr_mbr_max, 4)   # 0.02


def action_to_reduction(action) -> float:
    """Agent action -> non-GBR MBR -> reduction_rate (MBR / max), clamped to [floor,1.0]."""
    a0 = float(np.atleast_1d(action).ravel()[0])               # non-GBR knob
    mbr = CFG.nongbr_mbr_min + np.clip(a0, 0, 1) * (CFG.nongbr_mbr_max - CFG.nongbr_mbr_min)
    return float(np.clip(mbr / CFG.nongbr_mbr_max, _RED_FLOOR, 1.0))


# ── runtime-mutable serving state (one process; guarded by a lock) ────────────
class Server:
    """Holds the current serve_mode + loaded model; supports hot model-swap."""
    MODEL_DIR = os.environ.get("MODEL_DIR", "/models")
    ALIASES = {"concave": "ppo_concave.zip", "convex": "ppo_convex.zip",
               "realistic": "ppo_realistic.zip",
               # freshly-trained (sweep-calibrated) agents — congestion-scalar obs
               "minmin": "ppo_minmin_v2.zip", "concave_v2": "ppo_concave_v2.zip",
               "convex_v2": "ppo_convex_v2.zip",
               # UPF-observation agents — behavior-cloned optimal (per-flow obs)
               "minmin_upf": "ppo_minmin_upf.pt", "concave_upf": "ppo_concave_upf.pt",
               "convex_upf": "ppo_convex_upf.pt"}

    def __init__(self, model_path: str, mode: str):
        from stable_baselines3 import PPO
        self._PPO = PPO
        self.lock = threading.Lock()
        self.mode = mode                       # rl | heuristic | static | const
        self.const_rate = 1.0                  # fixed reduction for mode=const (sweep)
        self.last_reduction = 1.0              # the agent's OWN last action (consistent MBR signal)
        self.model = None
        self.model_name = None
        self._load(model_path)

    def _resolve(self, name_or_path: str) -> str:
        if name_or_path in self.ALIASES:
            name_or_path = self.ALIASES[name_or_path]
        if os.path.isabs(name_or_path) or os.path.exists(name_or_path):
            return name_or_path
        return os.path.join(self.MODEL_DIR, name_or_path)

    def _load(self, name_or_path: str):
        path = self._resolve(name_or_path)
        if path.endswith(".pt"):                       # behavior-cloned MLP (bc_model.BCPolicy)
            from bc_model import load_bc
            self.model = load_bc(path)
            self.model_name = os.path.basename(path)
            print(f"loaded BC model {path}", flush=True)
            return
        self.model = self._PPO.load(path)
        self.model_name = os.path.basename(path)
        warm = build_realistic_obs({"congestion_level": 50, "prev_congestion_level": 50,
                                    "current_reduction_rate": 1.0, "seconds_since_action": 5,
                                    "improvement_count": 0})
        for _ in range(3):
            self.model.predict(warm, deterministic=True)
        print(f"warm-load complete (model={path})", flush=True)

    def set_mode(self, mode=None, model=None, rate=None):
        with self.lock:
            if model is not None:
                self._load(model)
            if rate is not None:
                self.const_rate = float(np.clip(float(rate), 0.0, 1.0))
            if mode is not None:
                self.mode = mode
        return {"mode": self.mode, "model": self.model_name, "const_rate": self.const_rate}

    def decide(self, d: dict) -> dict:
        with self.lock:
            mode = self.mode
            if mode == "static":
                rate = 1.0
            elif mode == "const":                  # fixed reduction (controllability sweep)
                rate = float(self.const_rate)
            elif mode == "heuristic":
                rate = float(np.clip(float(d.get("current_reduction_rate", 1.0)), 0.4, 1.0))
            else:  # rl — pick the observation the loaded model expects (UPF by name/dim)
                try:
                    obs_dim = int(self.model.observation_space.shape[0])
                except Exception:
                    obs_dim = 7
                use_upf = ("upf" in (self.model_name or "")) or obs_dim == 7
                if obs_dim == 11:                     # upf_tx agent (plan §3.3 observation)
                    d = dict(d); d["current_reduction_rate"] = self.last_reduction
                    obs = build_upf_tx_obs(d)
                elif use_upf:
                    # use the agent's OWN last action as the MBR signal (the PCF's
                    # current_reduction_rate can lag/mismatch -> off-distribution obs)
                    d = dict(d); d["current_reduction_rate"] = self.last_reduction
                    obs = build_upf_obs(d)
                else:
                    obs = build_realistic_obs(d)
                action, _ = self.model.predict(obs, deterministic=True)
                rate = action_to_reduction(action)
                self.last_reduction = rate
            return {"reduction_rate": round(rate, 4),
                    "nongbr_mbr_mbps": round(rate * CFG.nongbr_mbr_max, 3),
                    "mode": mode, "model": self.model_name}


def make_handler(srv: "Server"):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _json(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            try:
                n = int(self.headers.get("Content-Length", 0))
                d = json.loads(self.rfile.read(n) or b"{}")
                # live UPF QoS-monitoring notification (by path or by payload shape)
                if self.path.startswith("/upf-notify") or "notificationItems" in d:
                    UPF.ingest(d)
                    self._json(200, {"ok": True})
                    return
                if self.path == "/mode":               # control plane: switch serving mode
                    self._json(200, srv.set_mode(d.get("mode"), d.get("model"), d.get("rate")))
                    return
                self._json(200, srv.decide(d))         # /policy
            except Exception as e:
                self._json(500, {"error": str(e), "reduction_rate": 1.0})

        def do_GET(self):
            if self.path == "/upf":                    # debug: current per-class UPF aggregate
                self._json(200, UPF.aggregate()); return
            if self.path in ("/health", "/info"):
                self._json(200, {"status": "ok", "mode": srv.mode, "model": srv.model_name}); return
            self.send_response(404); self.end_headers()
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("MODEL_PATH", "ppo_concave.zip"))
    ap.add_argument("--mode",  default=os.environ.get("SERVE_MODE", "rl"),
                    choices=["rl", "heuristic", "static"])
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8090)))
    ap.add_argument("--host", default="0.0.0.0")
    args = ap.parse_args()

    srv = Server(args.model, args.mode)
    httpd = ThreadingHTTPServer((args.host, args.port), make_handler(srv))
    # subscribe to the live UPF QoS-monitoring stream so UPF-observation agents can
    # see per-flow throughput/delay. Best-effort, in a background thread.
    try:
        # callback = our POD IP (the open5gs UPF delivers notifications to pod IPs, not
        # cluster service DNS). Re-subscribe PERIODICALLY so delivery self-heals if the
        # UPF drops/round-robins the subscription.
        cb = os.environ.get("SELF_CALLBACK",
                            f"http://{socket.gethostbyname(socket.gethostname())}:{args.port}/upf-notify")
        threading.Thread(target=subscribe_upf, args=(cb,), daemon=True).start()  # ONE subscription
    except Exception as e:
        print(f"[upf-sub] could not start subscription: {e}", flush=True)
    print(f"RL-PCF policy server on {args.host}:{args.port}  (mode={srv.mode} model={srv.model_name})", flush=True)
    print("POST /policy  {congestion_level, prev_congestion_level, current_reduction_rate, ...}")
    print('POST /mode    {"mode":"rl|heuristic|static","model":"concave|convex|minmin_upf|..."}  (runtime switch)')
    print("POST /upf-notify  (UPF QoS-monitoring notifications)   GET /upf  (current per-class aggregate)")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
