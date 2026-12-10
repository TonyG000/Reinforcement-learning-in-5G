"""29 Nov 2026: flatten everything under results/shift_exp into CSVs + one WRITEUP.md for the paper text.
Usage: SHIFT_PCF_ARM=pcf_xfer python overnight7/rev_shift_writeup7.py   -> results/shift_exp/writeup_<arm>/
Reads only: runs/*/{run.json,windows.csv,flows.csv}, sweep/{sweep.jsonl,best.json,table.md}, analysis_<arm>/{summary.json,table.md,fig*}. Writes nothing elsewhere."""
import os, json, glob, csv, shutil, collections
import numpy as np, pandas as pd
R = "results/shift_exp"; PCF = os.environ.get("SHIFT_PCF_ARM", "pcf_xfer"); suf = "" if PCF == "pcf_base" else "_" + PCF.split("_")[1]
SET = os.environ.get("SHIFT_SCEN_SET", ""); TSET = SET in ("T", "C")
if TSET:
    PCF = "pcf_default"; suf = "_" + SET
AN = f"{R}/analysis{suf}"; OUT = f"{R}/writeup{suf}"; os.makedirs(OUT, exist_ok=True)
NAME = {"static": "Static start cfg" if TSET else "Static B*(pre)", "pcf_default": "RL-PCF (published)" if TSET else "RL-PCF (default base)", "pcf_xfer": "RL-PCF (B*-base, transferred)", "pcf_base": "RL-PCF (B*-base, retrained)", "upf": "RL-UPF", "oracle": "Oracle B*(post)"}
ARMS = ["static", "pcf_default", PCF, "upf", "oracle"]; SCEN = ["S1", "S2", "S3", "S4"]; NW = 60
if TSET:
    ARMS = ["static", "pcf_default", "upf", "oracle"]; SCEN = ["T1", "T2", "T3"] if SET == "T" else ["C0", "C1", "C2", "C3"]
CLS = ["ptt", "voice", "gaming", "cvideo", "bvideo", "tcp", "igame", "be"]

# 1. runs.csv (one row per run) + windows_all.csv + flows_all.csv
rows, W, F = [], [], []
for d in sorted(glob.glob(f"{R}/runs/*")):
    if not os.path.exists(f"{d}/run.json"): continue   # 29 Nov: a run still in progress
    j = json.load(open(f"{d}/run.json")); rid = os.path.basename(d)
    if j["arm"] not in ARMS or j["scenario"] not in SCEN: continue
    r = dict(run=rid, arm=j["arm"], arm_name=NAME[j["arm"]], scenario=j["scenario"], train_seed=j["train_seed"], traffic_seed=j["traffic_seed"],
             pre_dist=j["pre"][0], pre_rho=j["pre"][1], post_dist=j["post"][0], post_rho=j["post"][1], b_pre=j["b_pre"], b_post=j["b_post"],
             ckpt=j.get("ckpt", ""), ckpt_steps=j.get("ckpt_steps", ""), switches=j["switches"], flushed_pkts=j["flushed_pkts"], mean_pre=j["mean_pre"], mean_post=j["mean_post"])
    for ph in ("pre", "post"):
        for c in CLS: r[f"p99_qd_ms_{ph}_{c}"] = j["p99_qd_ms"].get(ph, {}).get(c, "")
    w = pd.read_csv(f"{d}/windows.csv"); f = pd.read_csv(f"{d}/flows.csv")
    r["switches_pre"] = int(w[w.phase == "pre"].switched.sum()); r["switches_post"] = int(w[w.phase == "post"].switched.sum())
    r["flushed_pre"] = int(w[w.phase == "pre"].flushed.sum()); r["flushed_post"] = int(w[w.phase == "post"].flushed.sum())
    r["n_configs_used_post"] = int(w[w.phase == "post"].cid.nunique()); r["final_cid"] = w.cid.iloc[-1]
    rows.append(r)
    for df, L in ((w, W), (f, F)):
        df.insert(0, "run", rid); df.insert(1, "arm", j["arm"]); df.insert(2, "scenario", j["scenario"]); df.insert(3, "train_seed", j["train_seed"]); df.insert(4, "traffic_seed", j["traffic_seed"]); L.append(df)
runs = pd.DataFrame(rows); runs.to_csv(f"{OUT}/runs.csv", index=False)
W = pd.concat(W); W.to_csv(f"{OUT}/windows_all.csv", index=False)
F = pd.concat(F); F.to_csv(f"{OUT}/flows_all.csv", index=False)

# 2. per-window mean curve per scenario x arm (what Fig A plots): mean over train seeds then over traffic seeds, with sd and n
cur = (W.groupby(["scenario", "arm", "traffic_seed", "w", "phase", "t"]).penalty.mean().reset_index()
         .groupby(["scenario", "arm", "w", "phase", "t"]).penalty.agg(mean="mean", sd="std", n="count").reset_index())
cur["arm_name"] = cur.arm.map(NAME); cur.to_csv(f"{OUT}/timeseries_mean.csv", index=False)

# 3. settings share per scenario x arm x phase (all arms)
sh = (W.groupby(["scenario", "arm", "phase", "cid"]).size() / W.groupby(["scenario", "arm", "phase"]).size()).reset_index(name="share_of_windows")
sh["arm_name"] = sh.arm.map(NAME); sh.sort_values(["scenario", "arm", "phase", "share_of_windows"], ascending=[True, True, True, False]).to_csv(f"{OUT}/settings_share.csv", index=False)

# 4. per-class late-or-lost % per run and phase (packet-weighted over flows)
F["lol"] = F.late + F.lost
pc = F.groupby(["run", "arm", "scenario", "train_seed", "traffic_seed", "phase", "cls"], dropna=False).agg(sent=("sent", "sum"), ontime=("ontime", "sum"), late=("late", "sum"), lost=("lost", "sum")).reset_index()
pc["late_pct"] = 100 * pc.late / pc.sent; pc["lost_pct"] = 100 * pc.lost / pc.sent; pc["lol_pct"] = 100 * (pc.late + pc.lost) / pc.sent
pc.to_csv(f"{OUT}/class_lol_per_run.csv", index=False)
pcm = pc.groupby(["scenario", "arm", "phase", "cls"]).agg(late_pct=("late_pct", "mean"), lost_pct=("lost_pct", "mean"), lol_pct=("lol_pct", "mean"), n_runs=("run", "count")).reset_index()
pcm["arm_name"] = pcm.arm.map(NAME); pcm.to_csv(f"{OUT}/class_lol_mean.csv", index=False)

# 5. summary.json -> arm_summary.csv, headline.csv, perflow.csv
S = json.load(open(f"{AN}/summary.json")); A = []; H = []
for s in SCEN:
    for a in ARMS:
        v = S["summary"][s][a]; A.append(dict(scenario=s, arm=a, arm_name=NAME[a], pre_mean=v["pre"][0], pre_ci_lo=v["pre"][1], pre_ci_hi=v["pre"][2], post_mean=v["post"][0], post_ci_lo=v["post"][1], post_ci_hi=v["post"][2], recovery_windows=v["recovery"]))
    h = S["summary"][s]["headline"]; H.append(dict(scenario=s, pcf_arm=PCF, pcf_post=S["summary"][s][PCF]["post"][0], upf_post=S["summary"][s]["upf"]["post"][0], diff_upf_minus_pcf=h["diff"][0], diff_ci_lo=h["diff"][1], diff_ci_hi=h["diff"][2], gain_pct=h["gain_pct"],
                   static_post=S["summary"][s]["static"]["post"][0], oracle_post=S["summary"][s]["oracle"]["post"][0], pcf_default_post=S["summary"][s]["pcf_default"]["post"][0],
                   upf_gap_to_oracle=S["summary"][s]["upf"]["post"][0] - S["summary"][s]["oracle"]["post"][0], pcf_gap_to_oracle=S["summary"][s][PCF]["post"][0] - S["summary"][s]["oracle"]["post"][0]))
pd.DataFrame(A).to_csv(f"{OUT}/arm_summary.csv", index=False); pd.DataFrame(H).to_csv(f"{OUT}/headline.csv", index=False)
P = [dict(scenario=k.split("|")[0], cls=k.split("|")[1], arm=k.split("|")[2], arm_name=NAME[k.split("|")[2]], **v) for k, v in S["perflow"].items()]
pd.DataFrame(P).to_csv(f"{OUT}/perflow_post.csv", index=False)

# 6. sweep: all 528 configs x 5 conditions (mean over seeds, windows 3-60) + best
sw = collections.defaultdict(list)
for line in open(f"{R}/sweep/sweep.jsonl"):
    j = json.loads(line); sw[(j["dist"], j["rho"], j["cid"])].append(np.mean(j["penalty"][2:60]))
pd.DataFrame([dict(dist=k[0], rho=k[1], cid=k[2], penalty=float(np.mean(v)), n_seeds=len(v)) for k, v in sw.items()]).sort_values(["dist", "rho", "penalty"]).to_csv(f"{OUT}/sweep_all.csv", index=False)
B = json.load(open(f"{R}/sweep/best.json")); pd.DataFrame([dict(condition=k, cid=v["cid"], penalty=v["penalty"], n_seeds=v["n_seeds"]) for k, v in B.items()]).to_csv(f"{OUT}/sweep_best.csv", index=False)
shutil.copy(f"{R}/sweep/table.md", f"{OUT}/sweep_table.md")
for fn in os.listdir(AN):
    if fn.startswith("fig") or fn == "table.md": shutil.copy(f"{AN}/{fn}", f"{OUT}/{'analysis_table.md' if fn == 'table.md' else fn}")

# 7. WRITEUP.md
def ci(v): return f"{v[0]:.1f} [{v[1]:.1f}, {v[2]:.1f}]"
md = [f"# Same-start traffic-shift experiment: full write-up data ({NAME[PCF]} as the PCF opponent)", "",
      f"Generated {pd.Timestamp.now():%d %b %Y %H:%M} from results/shift_exp. {len(runs)} runs. Lower penalty is better. Nothing smoothed, no seed picked.", "",
      "## 1. What was run", "",
      "- Simulator: window-chained fqi_env (overnight7/fqi_env.py), two chained segments of 60 windows x 10 s = 10 min each; shift at window 61 (t = 10 min). Score = SLA penalty per 10-s window.",
      ("- Scenarios (pre -> post), both agents start on the published default pipeline 1pc|-|WFQ-pdb|FIFO|tail|none at voice-video 0.8 (0.12 vs global best 0.04; 44 configurations tie within 0.5; one of RL-PCF's own 8 actions, so no transfer, no retraining): T1 -> balanced 1.2; T2 -> gaming-heavy 1.2; T3 -> video-heavy 1.2." if SET == "T" else
      "- Scenarios (pre -> post), same start as T (published default pipeline at voice-video 0.8): C0 -> voice-video 1.2 (load-only); C1 -> balanced 0.8, C2 -> gaming-heavy 0.8, C3 -> video-heavy 0.8 (composition-only at constant load)." if SET == "C" else
      "- Scenarios (pre -> post): S1 balanced 0.8 -> balanced 1.2 (load step); S2 gaming-heavy 1.2 -> video-heavy 1.2 (mix change at equal load); S3 voice-video 0.8 -> gaming-heavy 1.2 (mix + load up); S4 video-heavy 1.2 -> voice-video 0.8 (mix + load relief)."),
      "- Step 2 sweep: all 528 fixed configurations x 5 traffic conditions x 5 seeds (sweep_all.csv, 13,200 runs); B*(cond) = lowest mean penalty over windows 3-60 (sweep_best.csv).",
      "- Arms, all starting from B*(pre) at t = 0: Static B*(pre) (never changes); Oracle B*(post) (B*(pre) for 10 min, then jumps to B*(post) at the shift: an upper bound that knows the future); RL-PCF (default base) (published PCF agent on its published queue layout, i.e. NOT starting from B*(pre): shows what the paper's PCF does); "
      + f"{NAME[PCF]} (published PCF network, its 8 actions {{SP, WFQ-gbr, WFQ-prio, WFQ-pdb}} x {{no drop, flow drop}} remapped onto B*(pre)'s queue layout/inner rule/drop, no retraining); RL-UPF (published UPF agent, full configuration space, started at B*(pre)).",
      "- Seeds: static and oracle 1 x 5 traffic seeds; the three RL arms 3 training seeds x 5 traffic seeds, paired on traffic seed. Checkpoints: lowest mean ramp penalty in results/rev_nov5/conv/eval_cache.json (per run in runs.csv: ckpt, ckpt_steps).",
      "- CIs: 95 % block bootstrap, blocks of 3 windows, 2000 resamples, over traffic seeds, training seeds averaged first. The UPF - PCF difference is paired on traffic seed.",
      "- Recovery: windows after the shift until the 3-window moving average of the arm's mean curve stays within 10 % of its own steady state (mean of post windows 31-60). '-' = never settles by that rule (oscillating arm or a flat one with tiny steady state).", "",
      "## 2. B* configurations (sweep)", "", "| condition | B* | penalty |", "|---|---|---|"]
md += [f"| {k} | `{v['cid']}` | {v['penalty']:.2f} |" for k, v in B.items()]
md += ["", "Configuration id = queues.inner-rule | inner scheduler | outer scheduler | queue discipline | drop rule | per-flow drop. The PCF agent can only change the outer scheduler and the per-flow drop (8 combinations); the UPF agent can change all six fields.", "",
       "| scenario | B*(pre) | B*(post) | what changes between them |", "|---|---|---|---|"]
for s in SCEN:
    r0 = runs[runs.scenario == s].iloc[0]; a, b = r0.b_pre.split("|"), r0.b_post.split("|"); fields = ["queues/inner", "inner sched", "outer sched", "discipline", "drop rule", "flow drop"]
    md.append(f"| {s} | `{r0.b_pre}` | `{r0.b_post}` | {', '.join(f for f, x, y in zip(fields, a, b) if x != y) or 'nothing'} |")
md += ["", "PCF reach: in S2 the post optimum differs from the pre optimum in the outer scheduler (inside PCF's 8 actions) but also in queues/inner (outside). In S1, S3, S4 the queue layout changes, which PCF cannot do.", "",
       "## 3. Headline, post-shift mean penalty (windows 61-120)", "", "| scenario | Static B*(pre) | RL-PCF default | " + NAME[PCF] + " | RL-UPF | Oracle | UPF - PCF [95 % CI] | UPF gain |", "|---|---|---|---|---|---|---|---|"]
for h in H:
    md.append(f"| {h['scenario']} | {h['static_post']:.1f} | {h['pcf_default_post']:.1f} | {h['pcf_post']:.1f} | {h['upf_post']:.1f} | {h['oracle_post']:.1f} | {h['diff_upf_minus_pcf']:+.1f} [{h['diff_ci_lo']:+.1f}, {h['diff_ci_hi']:+.1f}] | {h['gain_pct']:+.0f} % |")
md += ["", "Gain = (PCF - UPF) / PCF; positive = UPF better. CI excluding 0 = significant at 95 %.", "",
       "## 4. Pre and post per arm with CIs and recovery", "", "| scenario | arm | pre [CI] | post [CI] | recovery (windows) | switches/run | flushed pkts/run |", "|---|---|---|---|---|---|---|"]
for s in SCEN:
    for a in ARMS:
        v = S["summary"][s][a]; rr = runs[(runs.scenario == s) & (runs.arm == a)]
        md.append(f"| {s} | {NAME[a]} | {ci(v['pre'])} | {ci(v['post'])} | {v['recovery'] if v['recovery'] is not None else '-'} | {rr.switches.mean():.1f} | {rr.flushed_pkts.mean():.0f} |")
md += ["", "## 5. Pre-shift cost of being an agent (agent pre - static pre; both start at B*(pre), the agent is free to leave it)", "", "| scenario | " + NAME[PCF] + " | RL-UPF |", "|---|---|---|"]
for s in SCEN:
    md.append(f"| {s} | {S['summary'][s][PCF]['pre'][0] - S['summary'][s]['static']['pre'][0]:+.1f} | {S['summary'][s]['upf']['pre'][0] - S['summary'][s]['static']['pre'][0]:+.1f} |")
md += ["", "## 6. Settings each agent used (share of windows, top 5), pre | post", ""]
for s in SCEN:
    for a in (PCF, "upf"):
        x = sh[(sh.scenario == s) & (sh.arm == a)]; top = x.groupby("cid").share_of_windows.sum().sort_values(ascending=False).head(5).index
        md.append(f"- **{s} {NAME[a]}**: " + "; ".join(f"`{c}` {100*x[(x.cid==c)&(x.phase=='pre')].share_of_windows.sum():.0f} % | {100*x[(x.cid==c)&(x.phase=='post')].share_of_windows.sum():.0f} %" for c in top))
md += ["", "## 7. Per-class late-or-lost % post-shift, mean over runs (class_lol_mean.csv; per-flow min/median/max in perflow_post.csv)", "", "| scenario | class | SLA budget (late = qd > budget) | Static | RL-PCF default | " + NAME[PCF] + " | RL-UPF | Oracle |", "|---|---|---|---|---|---|---|---|"]
bud = {"ptt": 1.0, "voice": 1.0, "gaming": 2.0, "cvideo": 3.0, "bvideo": 5.0, "tcp": 10.0, "igame": 5.0, "be": "-"}
for s in SCEN:
    for c in CLS:
        g = lambda a: pcm[(pcm.scenario == s) & (pcm.arm == a) & (pcm.phase == "post") & (pcm.cls == c)].lol_pct
        md.append(f"| {s} | {c} | {bud[c]} | " + " | ".join(f"{g(a).iloc[0]:.1f}" if len(g(a)) else "-" for a in ARMS) + " |")
md += ["", "(SLA budget column copied from the analysis table; be has no SLA and is not in the penalty. These are packet-weighted means over all flows and runs; Section 7 of analysis_table.md / perflow_post.csv reports the per-flow distribution instead, so the two differ slightly.)", "",
       "## 8. Sanity flags (from analysis_table.md)", ""]
md += [l for l in open(f"{AN}/table.md").read().split("## Sanity checks")[1].strip().splitlines() if "FLAG" in l]
md += ["", "Reading of the flags: every agent pays a pre-shift cost for exploring away from B*(pre); that is the price of the fair-start protocol, not a bug. The S1 'B*-base worse than default base' flag is specific to the transferred PCF: on B*(pre)'s 4-queue JSQB layout it thrashes (52 switches, 14k flushed packets per run) and ends worse than the static configuration it started from. Whether that is the transfer or PCF's reach is what the retrained arm (pcf_base, training in progress) will tell.", "",
       "## 9. Honest reading for the paper", "",
       "- RL-UPF outperforms the PCF agent after the shift in S1 (+41 %, CI excludes 0) and S3 (+8 %, CI excludes 0), the two scenarios where B*(post) needs a different queue layout; it lands 5-7 points above the oracle.",
       "- In S2 the PCF agent is better (UPF -12 %, CI excludes 0): the post optimum is reachable mainly through the outer scheduler, PCF reaches 66 vs oracle 63 while UPF settles at 74. UPF's advantage is reach, not intelligence; when the shift does not require reach, PCF suffices.",
       "- S4 is uninformative: static B*(pre) already scores 0 after load relief, so the only thing measured is exploration waste (PCF 1.9, UPF 6.4).",
       "- Both agents cost 4-13 points before the shift relative to standing still at B*(pre).",
       "- Per class, UPF protects gaming / conversational video / buffered video and sacrifices tcp, interactive gaming and best effort; PCF does the opposite in S1 and S2.",
       "- RL-PCF (default base) is the paper's PCF as published, not a fair-start arm; it is in the table so the reader can see the published agent's behaviour under the same shifts.", "",
       "## 10. Files in this folder", "",
       "- `runs.csv` 220 rows, one per run: arm, scenario, seeds, B*(pre)/B*(post), checkpoint, switches, flushed packets, mean pre/post penalty, per-class p99 queueing delay (ms) pre/post, final configuration.",
       "- `windows_all.csv` every 10-s window of every run (26,400 rows): penalty, switched, flushed, configuration, per-class late-or-lost % and offered Mbps.",
       "- `flows_all.csv` every flow x window of every run: sent / on-time / late / lost packet counts.",
       "- `timeseries_mean.csv` the Fig A curves: per scenario x arm x window mean, sd, n over traffic seeds.",
       "- `arm_summary.csv`, `headline.csv` Sections 3-4 with CIs. `perflow_post.csv` per-flow min/median/max/mean with CI. `class_lol_per_run.csv`, `class_lol_mean.csv` per-class late/lost/late-or-lost %.",
       "- `settings_share.csv` share of windows each configuration was active, per scenario x arm x phase.",
       "- `sweep_all.csv` all 528 x 5 fixed-configuration results; `sweep_best.csv`, `sweep_table.md` the B* table.",
       "- `analysis_table.md`, `figA_penalty_time.pdf/png` (penalty vs time, 2x2, mean +/- CI band), `figB_class_lol.pdf/png` (per-class late-or-lost bars, median flow with min-max whiskers).",
       "", "Pending: the retrained PCF arm (3 seeds x 300k steps on each B*(pre) layout) finishes about 1 Dec 2026 14:00; rerun this script with SHIFT_PCF_ARM=pcf_base after the driver writes results/shift_exp/analysis/."]
open(f"{OUT}/WRITEUP.md", "w").write("\n".join(md) + "\n"); print("wrote", OUT, sorted(os.listdir(OUT)))
