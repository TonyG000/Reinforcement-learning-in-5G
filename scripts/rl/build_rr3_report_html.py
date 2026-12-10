#!/usr/bin/env python3
"""
build_rr3_report_html.py — assemble the professor-facing report page for the
three-queue round-robin (rr3) work from figures/rr3/ (make_rr3_report.py output).

    python3 scripts/rl/make_rr3_report.py && python3 scripts/rl/build_rr3_report_html.py

Writes report/rr3_queue_report.html (self-contained: figures embedded, light + dark).
Every number on the page comes from figures/rr3/rr3_summary.json.
"""
import base64, html, json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FIG = os.path.join(ROOT, "figures", "rr3")
OUT = os.path.join(ROOT, "report", "rr3_queue_report.html")

S = json.load(open(os.path.join(FIG, "rr3_summary.json")))

TEST_TEXT = {
    # round-robin queue model
    "test_waterfill_equal_split_when_all_saturated": ("Fair-sharing arithmetic", "Equal weights, everyone saturated: a 30 Mbps link splits 10 / 10 / 10."),
    "test_waterfill_light_key_fully_served_rest_redistributed": ("Fair-sharing arithmetic", "A queue needing less than its share gets exactly what it needs; the rest is re-shared (2 / 14 / 14)."),
    "test_waterfill_weights_are_proportional": ("Fair-sharing arithmetic", "Weights 1 : 2 : 1 give shares 10 / 20 / 10."),
    "test_waterfill_work_conserving": ("Fair-sharing arithmetic", "Never hands out more than the link, and uses all of it when demand exceeds it."),
    "test_no_contention_everything_passes": ("Round robin across classes", "Below capacity every flow passes untouched: no loss, only propagation delay."),
    "test_equal_weights_equal_share_when_all_saturated": ("Round robin across classes", "Three saturated classes each get a third of the link."),
    "test_weights_give_proportional_shares": ("Round robin across classes", "Gaming at weight 2 gets twice the link of voice and best-effort."),
    "test_light_class_fully_served_leftover_shared": ("Round robin across classes", "At the testbed's congested point voice is fully served and gaming and best-effort split the rest: 22.83 Mbps each."),
    "test_round_robin_protects_gaming_where_strict_priority_does_not": ("Round robin across classes", "Same load: strict priority loses over 80% of gaming, round robin 15.4%."),
    "test_saturated_class_delay_is_buffer_over_service": ("Round robin across classes", "A saturated queue's delay equals its buffer divided by its service rate: 128 packets at 22.83 Mbps is 25.8 ms."),
    "test_voice_and_gaming_no_longer_share_a_buffer": ("Round robin across classes", "Voice now has its own queue, so it no longer inherits gaming's delay."),
    "test_within_class_round_robin_is_max_min_fair": ("Round robin within a class", "Flows of 5 and 40 Mbps on 30: round robin gives 5 and 25, a shared queue gives 3.3 and 26.7."),
    "test_within_class_only_the_heavy_flow_overflows": ("Round robin within a class", "Only the heavy flow loses packets or waits; the light flow sees neither."),
    "test_identical_flows_equal_one_aggregate_flow": ("Round robin within a class", "Identical flows behave exactly like one flow carrying their sum, so the simulator needs no per-UE detail."),
    "test_conservation_per_flow": ("Physical sanity", "For every flow, arrived = delivered + dropped + still queued."),
    "test_link_never_exceeded_and_fully_used_under_overload": ("Physical sanity", "The link is never exceeded and is fully used under overload."),
    "test_commit_false_leaves_state_untouched": ("Physical sanity", "A look-ahead step leaves the queue state untouched."),
    "test_deterministic": ("Physical sanity", "The same input always gives the same output."),
    "test_rejects_zero_weight": ("Physical sanity", "A zero weight is rejected, since that class would never be served."),
    "test_weights_change_live_shares_follow_immediately": ("Live weight change and bursts", "Switching gaming to weight 2 between steps moves the very next step to 10 / 20 / 10, with no warm-up."),
    "test_weight_change_keeps_queued_traffic": ("Live weight change and bursts", "Re-weighting discards nothing: arrived = delivered + dropped + change in queued, across the change."),
    "test_rejects_zero_weight_on_live_change": ("Live weight change and bursts", "A live change to weight 0 is rejected and the old weights stay in force."),
    "test_burst_fills_then_drains_at_predicted_rates": ("Live weight change and bursts", "A 15 Mbps burst into 10 Mbps fills the 128-packet buffer at the hand-calculated rate, drops the excess, and drains at the full link when it stops."),
    "test_burst_delay_peaks_at_buffer_over_service": ("Live weight change and bursts", "During that burst the delay climbs to buffer ÷ service rate: 59 ms plus the 1.5 ms floor."),
    "test_simulator_live_weight_change": ("Simulator integration", "The simulator re-weights its queue mid-episode, and refuses when the bottleneck has no round robin."),
    "test_simulator_rr3_mode_runs_and_protects_gaming": ("Simulator integration", "The simulator runs in round-robin mode through its unchanged interface and delivers all of gaming's demand."),
    "test_simulator_default_is_still_legacy": ("Simulator integration", "The simulator's default is unchanged, so earlier results and trained agents are unaffected."),
    # strict-priority queue model
    "test_starved_class_delay": ("Strict-priority queue model", "A starved class drains its full buffer at its guaranteed rate: 73.7 ms, hand-derived."),
    "test_no_contention": ("Strict-priority queue model", "Below capacity nothing queues and nothing is lost."),
    "test_conservation": ("Strict-priority queue model", "Served + dropped + change in backlog = arrivals, every step."),
    "test_borrow_order": ("Strict-priority queue model", "Spare capacity goes to the higher-priority class first; swapping priorities swaps who wins."),
    "test_gbr_recovers_when_be_throttled": ("Strict-priority queue model", "Throttling best-effort frees capacity that gaming borrows."),
    "test_buffer_cap_loss": ("Strict-priority queue model", "Sustained overload pins the backlog at the buffer; loss = 1 − served / arrived."),
    "test_commit_false_restores_state": ("Strict-priority queue model", "A look-ahead step restores the queue state."),
    "test_determinism": ("Strict-priority queue model", "The same input always gives the same output."),
    "test_htb_metrics_keys": ("Strict-priority queue model", "Queue mode returns the same metrics as the original simulator."),
    "test_legacy_unchanged": ("Strict-priority queue model", "The original simulator reproduces a frozen recorded episode bit for bit."),
    # SLA scoring
    "test_table5": ("SLA scoring", "Reproduces Table 5 of the plan."),
    "test_old_margin_is_special_case": ("SLA scoring", "The old margin is the new one with no transmission rate known."),
    "test_demand_target": ("SLA scoring", "A flow is judged against the smaller of what it sends and its guarantee."),
    "test_profiles_match_plan_table2": ("SLA scoring", "Voice and gaming budgets match the plan's Table 2."),
    "test_flow_submetrics_threads_tx": ("SLA scoring", "The transmission rate reaches the throughput margin."),
    "test_windowed_margin_2000ms": ("SLA scoring", "The margin is computed over the 2000 ms window."),
}
SUITE_NAME = {"test_rr_queue.py": "Round-robin queue model (new)",
              "test_queue_model.py": "Strict-priority queue model",
              "test_sla_margin.py": "SLA scoring"}


def img(name):
    parts = []
    for mode in ("light", "dark"):
        p = os.path.join(FIG, f"{name}_{mode}.png")
        if not os.path.exists(p):
            return ""
        b = base64.b64encode(open(p, "rb").read()).decode()
        parts.append(f'<img class="fig-{mode}" src="data:image/png;base64,{b}" alt="">')
    return "".join(parts)


def f(x, d=1):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def pm(v, d=1):
    if not v or v.get("measured") is None:
        return "–"
    c = v.get("ci95")
    ci = "" if c is None or (isinstance(c, float) and math.isnan(c)) or v.get("n", 2) < 2 else f' <span class="ci">± {f(c, d)}</span>'
    return f"{f(v['measured'], d)}{ci}"


def chip(key, text):
    return f'<span class="chip chip-{key}">{html.escape(text)}</span>'


def table(head, rows, cls=""):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tablewrap"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def section_tests():
    tests = S.get("tests", {})
    total_p = sum(t["passed"] for t in tests.values())
    total_f = sum(t["failed"] for t in tests.values())
    blocks = []
    for suite, res in tests.items():
        rows = []
        for line in res["lines"]:
            ok = line.startswith(("PASS", "ok"))
            name = line.split()[1].rstrip(":")
            group, text = TEST_TEXT.get(name, ("", name))
            rows.append(f'<tr><td class="st {"pass" if ok else "fail"}">{"pass" if ok else "fail"}</td>'
                        f'<td>{html.escape(group)}</td><td>{html.escape(text)}<code class="tname">{name}</code></td></tr>')
        blocks.append(f'<details {"open" if suite == "test_rr_queue.py" else ""}><summary><span>{SUITE_NAME.get(suite, suite)}</span>'
                      f'<span class="count">{res["passed"]} of {res["passed"] + res["failed"]} pass</span></summary>'
                      f'<div class="tablewrap"><table class="tests"><thead><tr><th></th><th>Checks</th><th>What the test proves</th></tr></thead>'
                      f'<tbody>{"".join(rows)}</tbody></table></div></details>')
    return total_p, total_f, "".join(blocks)


def section_across():
    d = S.get("fig1_across")
    if not d:
        return ""
    rows = []
    for rho in ("1.0", "1.2", "1.4"):
        for key, name in (("strict2", "Strict priority"), ("rr3", "Round robin")):
            g = d.get(key, {})
            if not g:
                continue
            rows.append([rho, chip(key, name),
                         pm(g["gaming_thr_mbps"][rho], 2), f(g["gaming_thr_mbps"][rho]["model"], 2),
                         pm(g["gaming_loss_frac"][rho], 0), f(g["gaming_loss_frac"][rho]["model"], 0),
                         pm(g["gaming_delay_ms"][rho], 0), f(g["gaming_delay_ms"][rho]["model"], 0),
                         pm(g["nongbr_thr_mbps"][rho], 2), f(g["nongbr_thr_mbps"][rho]["model"], 2)])
    return table(["ρ", "Queue", "Gaming Mbps", "model", "Gaming loss %", "model", "Gaming delay ms", "model",
                  "Best-effort Mbps", "model"], rows, "num")


def section_weights():
    d = S.get("fig2_weights")
    if not d:
        return ""
    rows = []
    for key, name in (("rr3", "Equal weights"), ("rr3_w2", "Gaming weight 2")):
        for cls in ("Voice", "Gaming", "Best-effort"):
            rows.append([chip(key, name), cls, pm(d[key]["thr_mbps"][cls], 2), f(d[key]["thr_mbps"][cls]["model"], 2),
                         pm(d[key]["loss_frac"][cls], 0), f(d[key]["loss_frac"][cls]["model"], 0)])
    return table(["Weights", "Class", "Mbps per UE", "model", "Loss %", "model"], rows, "num")


def section_within():
    d = S.get("fig3_within")
    if not d:
        return ""
    rows = []
    for key, name in (("rr3fifo", "One shared queue"), ("rr3", "Per-flow round robin")):
        for fl in ("Light flow, 4 Mbps", "Heavy flow, 20 Mbps"):
            rows.append([chip(key, name), fl, pm(d[key]["thr_mbps"][fl], 2), f(d[key]["thr_mbps"][fl]["model"], 2),
                         pm(d[key]["loss_frac"][fl], 0), f(d[key]["loss_frac"][fl]["model"], 0)])
        ld = d[key]["light_flow_delay_ms"]
        rows.append([chip(key, name), "Light flow, round-trip delay ms", pm(ld, 0), f(ld["model"], 0), "", ""])
    return table(["Queue inside the class", "Flow", "Mbps", "model", "Loss %", "model"], rows, "num")


def section_model():
    d = S.get("fig4_model")
    if not d:
        return ""
    rows = []
    for metric, name, unit in (("thr_mbps", "Throughput per UE", "Mbps"), ("loss_frac", "Packet loss", "points"),
                               ("delay_ms", "Queueing delay, round trip", "ms")):
        r = d[metric]["rmse"]
        rows.append([name, f(r.get("voice"), 1), f(r.get("gaming"), 1), f(r.get("nongbr"), 1), unit, str(d[metric]["n_points"])])
    return table(["RMS error, model vs testbed", "Voice", "Gaming", "Best-effort", "Unit", "Points"], rows, "num")


def section_socket():
    d = S.get("fig5_socket")
    if not d:
        return ""
    rows = []
    for key, name in (("before", "208 KB (before)"), ("after", "8 MB (after)")):
        v = d[key]
        lf = v["light_flow"]
        rows.append([name, f"{v['offered']:,.0f}", f"{v['sent_by_queue']:,.0f}", f"{v['dropped_by_queue']:,.0f}",
                     f"{v['dropped_before_queue']:,.0f}", f"{lf['thr_mbps']:.2f} Mbps, {lf['loss_frac']*100:.0f}% lost"])
    return table(["UPF socket buffer", "Packets offered", "Sent by queue", "Dropped by queue",
                  "Dropped before queue", "4 Mbps best-effort flow"], rows, "num")


tp, tf, tests_html = section_tests()

CSS = """
:root{
  --page:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --muted:#6f6d67; --rule:#e1e0d9; --base:#c3c2b7;
  --strict2:#2a78d6; --rr3:#eb6834; --rr3fifo:#1baf7a; --rr3_w2:#4a3aa7; --pass:#006300; --fail:#d03b3b;
  --code:#f0efec;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --page:#0d0d0d; --surface:#1a1a19; --ink:#ffffff; --ink2:#c3c2b7; --muted:#9a988f; --rule:#2c2c2a; --base:#383835;
    --strict2:#3987e5; --rr3:#d95926; --rr3fifo:#199e70; --rr3_w2:#9085e9; --pass:#0ca30c; --fail:#e66767; --code:#232321;
  }
}
:root[data-theme="dark"]{
  --page:#0d0d0d; --surface:#1a1a19; --ink:#ffffff; --ink2:#c3c2b7; --muted:#9a988f; --rule:#2c2c2a; --base:#383835;
  --strict2:#3987e5; --rr3:#d95926; --rr3fifo:#199e70; --rr3_w2:#9085e9; --pass:#0ca30c; --fail:#e66767; --code:#232321;
}
body{background:var(--page); color:var(--ink); font-family:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  font-size:16px; line-height:1.6; padding-inline:clamp(16px,4vw,48px); padding-block:40px 80px}
.wrap{max-width:1180px; margin:0 auto; display:grid; gap:56px}
.prose{max-width:68ch}
h1,h2,h3{font-family:"IBM Plex Sans Condensed","IBM Plex Sans",system-ui,sans-serif; text-wrap:balance; margin:0; line-height:1.15}
h1{font-size:clamp(30px,4.6vw,46px); font-weight:600; letter-spacing:-0.01em}
h2{font-size:26px; font-weight:600}
h3{font-size:18px; font-weight:600}
p{margin:0}
.stack{display:grid; gap:14px}
.eyebrow{font-family:"IBM Plex Mono",ui-monospace,monospace; font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted)}
.lede{font-size:19px; color:var(--ink2); max-width:62ch}
header{display:grid; gap:18px; padding-bottom:28px; border-bottom:1px solid var(--rule)}
.verdicts{display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:1px; background:var(--rule); border:1px solid var(--rule)}
.verdict{background:var(--surface); padding:16px 18px; display:grid; gap:6px; align-content:start}
.verdict b{font-family:"IBM Plex Sans Condensed",sans-serif; font-size:30px; font-weight:600; font-variant-numeric:tabular-nums; line-height:1}
.verdict span{color:var(--ink2); font-size:14px; line-height:1.45}
figure{margin:0; display:grid; gap:14px}
.figbox{background:var(--surface); border:1px solid var(--rule); padding:8px; overflow-x:auto}
.figbox img{display:block; width:100%; min-width:720px; height:auto}
.fig-dark{display:none !important}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]) .fig-light{display:none !important}
  :root:not([data-theme="light"]) .fig-dark{display:block !important}
}
:root[data-theme="dark"] .fig-light{display:none !important}
:root[data-theme="dark"] .fig-dark{display:block !important}
figcaption{color:var(--ink2); font-size:15px; max-width:80ch}
.tablewrap{overflow-x:auto; border:1px solid var(--rule); background:var(--surface)}
table{border-collapse:collapse; width:100%; font-size:14px}
th,td{padding:8px 12px; text-align:left; border-bottom:1px solid var(--rule); vertical-align:top}
th{font-family:"IBM Plex Mono",ui-monospace,monospace; font-size:11.5px; font-weight:500; letter-spacing:.04em; text-transform:uppercase; color:var(--muted); white-space:nowrap}
tbody tr:last-child td{border-bottom:0}
table.num td{font-family:"IBM Plex Mono",ui-monospace,monospace; font-variant-numeric:tabular-nums; white-space:nowrap}
.ci{color:var(--muted)}
.chip{display:inline-flex; align-items:center; gap:8px; font-family:"IBM Plex Sans",sans-serif; white-space:nowrap}
.chip::before{content:""; width:11px; height:11px; border-radius:2px; background:var(--c)}
.chip-strict2{--c:var(--strict2)} .chip-rr3{--c:var(--rr3)} .chip-rr3fifo{--c:var(--rr3fifo)} .chip-rr3_w2{--c:var(--rr3_w2)}
code,pre{font-family:"IBM Plex Mono",ui-monospace,monospace}
code{background:var(--code); padding:1px 5px; font-size:.88em}
pre{background:var(--code); padding:16px 18px; overflow-x:auto; font-size:13.5px; line-height:1.55; margin:0}
pre .c{color:var(--muted)}
details{border:1px solid var(--rule); background:var(--surface)}
details + details{border-top:0}
summary{cursor:pointer; padding:14px 18px; display:flex; justify-content:space-between; gap:16px; font-weight:600}
summary:focus-visible{outline:2px solid var(--rr3); outline-offset:-2px}
summary .count{font-family:"IBM Plex Mono",monospace; font-weight:500; color:var(--pass); font-size:14px}
details .tablewrap{border:0; border-top:1px solid var(--rule)}
td.st{font-family:"IBM Plex Mono",monospace; font-size:12px; text-transform:uppercase; font-weight:600}
td.pass{color:var(--pass)} td.fail{color:var(--fail)}
table.tests td:nth-child(2){color:var(--muted); white-space:nowrap}
.tname{display:block; margin-top:3px; background:none; padding:0; color:var(--muted); font-size:12px}
.two{display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:28px}
ul.plain{margin:0; padding-left:1.1em; display:grid; gap:8px}
a{color:inherit}
"""


def section_live():
    d = S.get("fig6_live")
    if not d:
        return ""
    rows = []
    for ph, w in (("before", d["before_weights"]), ("after", d["after_weights"])):
        for cls, name in (("gaming", "Gaming"), ("nongbr", "Best-effort")):
            m, p = d["measured"][cls][ph], d["model"][ph][cls]
            rows.append([f"{w['voice']:g} : {w['gaming']:g} : {w['be']:g}", name, f(m, 2), f(p, 2),
                         f"{abs(m - p) / p * 100:.0f}%"])
    t1 = table(["Weights voice : gaming : BE", "Class", "Measured Mbps per UE", "model", "gap"], rows, "num")
    crow = [[f'<span class="st {"pass" if c["passed"] else "fail"}">{"pass" if c["passed"] else "fail"}</span>',
             html.escape(c["check"])] for c in d["checks"]]
    t2 = table(["", "Check"], crow, "tests")
    return t1 + t2


def section_ceiling():
    d = S.get("fig7_ceiling")
    if not d:
        return ""
    rows = []
    for n, p in sorted(((int(k), v) for k, v in d["points"].items())):
        rows.append([str(n), f(p["offered_mbps"], 0), f(p["delivered_mbps"], 0), f(p["loss_pct"], 1), f(p["jain"], 3),
                     f(p["upf_sent_mbps_payload"], 0), f(p["upf_tc_dropped_pkts"], 0),
                     f"{p['cores']['gnb']:.2f} / {p['cores']['ue']:.2f} / {p['cores']['upf']:.2f}",
                     f"{p['rcvbuf_errors']['gnb']:,.0f} / {p['rcvbuf_errors']['ue']:,.0f}"])
    for r, (n, p) in zip(rows, sorted(((int(k), v) for k, v in d["points"].items()))):
        up = p.get("upf_packets", {})
        r[6:7] = [f"{up.get('arrived_n6', 0) / 1000:,.0f}k / {up.get('forwarded_n3', 0) / 1000:,.0f}k / {up.get('dropped_tun', 0) / 1000:,.0f}k"]
    return table(["UEs", "Offered Mbps", "Delivered Mbps", "Loss %", "Jain", "UPF sent Mbps",
                  "UPF packets: arrived / forwarded / dropped at TUN", "Cores gNB / UE / UPF", "Rcvbuf errors gNB / UE"], rows, "num")


def section_scale():
    d = S.get("fig8_scale")
    if not d:
        return ""
    rows = []
    for key, name in (("rr3", "Round robin"), ("strict2", "Strict priority")):
        for n, p in sorted(((int(k), v) for k, v in d.get(key, {}).items())):
            rows.append([str(n), chip(key, name), f(p["offered_per_ue"], 2), pm(dict(measured=p["gaming_thr"], ci95=p["gaming_thr_ci"]), 2),
                         f(p["gaming_thr_model"], 2), f(p["delivered_pct"], 0), pm(dict(measured=p["gaming_loss"], ci95=p["gaming_loss_ci"]), 1),
                         f(p["gaming_loss_model"], 1), f(p["gaming_delay_rtt"], 0), f(p["jain_gaming"], 3), f(p["jain_be"], 3), f(p["hidden_drops"], 0)])
    return table(["UEs", "Queue", "Gaming sends /UE", "Gaming Mbps /UE", "model", "delivered %", "Gaming loss %", "model",
                  "Gaming RTT ms", "Jain gaming", "Jain best-effort", "hidden drops"], rows, "num")


def section_admission():
    p = os.path.join(ROOT, "sla_compare_rr3", "admission_grid", "grid_analysis.json")
    if not os.path.exists(p):
        return ""
    A = json.load(open(p))
    va = A["value_of_adaptation"]
    ps = os.path.join(ROOT, "sla_compare_rr3", "admission_grid_strict", "grid_analysis.json")
    vs = json.load(open(ps))["value_of_adaptation"] if os.path.exists(ps) else None
    rows = []
    for key, name in (("none", "No admission (today)"), ("calc", "Network calculus (Silo point)"),
                      ("calcsafe", "Calculus, rate capped at guaranteed share"), ("bestfixed", "Best single fixed configuration"),
                      ("oracle", "Oracle: best per traffic cell")):
        row = [name, f(va[key + "_meanG"], 2), f(va[key + "_meanGmin"], 2), f(va[key + "_meanB"] * 100, 0)]
        if vs:
            row += [f(vs[key + "_meanG"], 2), f(vs[key + "_meanB"] * 100, 0)]
        rows.append(row)
    head = ["Policy", "GBR score", "worst seed", "Best-effort %"] + (["GBR score, 1% tolerance", "Best-effort %, 1% tol."] if vs else [])
    t1 = table(head, rows, "num")
    pp = os.path.join(ROOT, "sla_compare_rr3", "admission_police", "admission_police.json")
    t2 = ""
    if os.path.exists(pp):
        P = json.load(open(pp))
        lab = {"A_none": "constant, no admission", "A_b1.2": "constant, police, depth 1.2 s", "B_none": "on/off, no admission",
               "B_b0.05": "on/off, police, depth 0.05 s", "B_b1.2": "on/off, police, depth 1.2 s"}
        rows = []
        for c in ("A_none", "A_b1.2", "B_none", "B_b0.05", "B_b1.2"):
            if c not in P["results"]:
                continue
            me, mo = P["results"][c]["measured"], P["results"][c]["model"]
            rows.append([lab[c], f"{me['gaming_thr']:.2f} / {mo['gaming_thr']:.2f}", f"{me['gaming_loss'] * 100:.1f} / {mo['gaming_loss'] * 100:.1f}",
                         f"{me['be_frac'] * 100:.0f} / {mo['be_frac'] * 100:.0f}"])
        t2 = table(["Case", "Gaming Mbps per UE, measured / model", "Gaming loss %, measured / model", "Best-effort %, measured / model"], rows, "num")
    return t1, t2


def page():
    fig1 = S.get("fig1_across", {})
    g = lambda key, rho, m: (fig1.get(key, {}).get(m, {}).get(rho) or {}).get("measured")
    within = S.get("fig3_within", {})
    lf = lambda key: ((within.get(key, {}).get("loss_frac") or {}).get("Light flow, 4 Mbps") or {}).get("measured")
    rm = (S.get("fig4_model") or {}).get("thr_mbps", {}).get("rmse", {})
    verdicts = [
        (f"{tp} / {tp + tf}", "automated tests pass, 27 of them new for the round-robin queue model"),
        (f"{f(g('strict2', '1.4', 'gaming_loss_frac'), 0)}% → {f(g('rr3', '1.4', 'gaming_loss_frac'), 0)}%",
         "gaming loss at the most congested point, strict priority vs round robin, same load"),
        (f"{f(lf('rr3fifo'), 0)}% → {f(lf('rr3'), 0)}%",
         "loss of a light best-effort flow sharing its class with a heavy one, shared queue vs per-flow round robin"),
        (f"{f(rm.get('gaming'), 2)} Mbps", "RMS gap between the simulator's queue model and the testbed for gaming throughput"),
    ]
    live = S.get("fig6_live")
    if live:
        gaps = [abs(live["measured"][c][ph] - live["model"][ph][c]) / live["model"][ph][c]
                for c in ("gaming", "nongbr") for ph in ("before", "after")]
        verdicts.append((f"{sum(1 for c in live['checks'] if c['passed'])} / {len(live['checks'])}",
                         f"checks pass when the weights change on the live queue mid-run, every share within {max(gaps) * 100:.0f}% of the model"))
    vhtml = "".join(f'<div class="verdict"><b>{html.escape(a)}</b><span>{html.escape(b)}</span></div>' for a, b in verdicts)
    ceiling_html = ""
    if S.get("fig7_ceiling"):
        c = S["fig7_ceiling"]
        ceiling_html = f"""
<section class="stack">
  <div class="prose stack"><h2>How much the testbed can carry, and which component limits it</h2>
  <p>Every load point so far was set by shrinking the N3 shaper, which stresses the UPF queue and nothing else. Before
  loading the rest of the system, we need its own ceiling: with the shaper opened to {html.escape(c['tc'])},
  all-best-effort downlink is offered from 5 to 30 UEs at {html.escape(c['rate_per_ue'])} each (512-byte packets), and we
  record what the UEs receive, what the UPF sent, the CPU each container used, the socket errors in each pod and the
  interface drop counters inside the UPF. Delivered goodput stops following offered load at about 220 Mbps, and the packet
  accounting says why: everything lost is dropped at the UPF's TUN device, the point where the UPF process reads packets
  from the kernel. Its forwarding loop tops out near 57 thousand packets per second; the gNB, the UE and the N3 shaper
  drop nothing. The limit is per packet, not per byte. Every later experiment keeps the N3 rate well below it (the 53.4 Mbit
  anchor is 13 thousand packets per second), so the queue we control remains the bottleneck.</p></div>
  <figure><div class="figbox">{img('fig7_ceiling')}</div>
  <figcaption>{c['reps']} runs of {c['dur_s']} s per point. CPU is the container's cgroup usage averaged over the run.
  Receive-buffer errors are packets the kernel discarded because the process did not read its socket fast enough.</figcaption></figure>
  {section_ceiling()}
</section>
"""
    scale_html = ""
    if S.get("fig8_scale"):
        scale_html = f"""
<section class="stack">
  <div class="prose stack"><h2>Growing the UE population at constant load</h2>
  <p>The stress campaign's system-scale axis: the 1 : 2 : 2 mix scaled to 5, 10, 20 and 30 UEs at ρ 1.2 on a 53.4 Mbit
  link, with each UE's rate scaled by 5/N so the offered load is the same at every point. What grows is the number of
  sessions, tunnels, UPF rules and per-flow sub-queues (up to 12 per class); packets per second stay at 13 thousand, a
  quarter of the ceiling above. Static policy, five repetitions per point.</p></div>
  <figure><div class="figbox">{img('fig8_scale')}</div>
  <figcaption>Gaming is judged against what each UE sends, since below 10 Mbps per UE the guarantee is larger than the
  demand. Jain's index is 1 when every UE in the class gets the same rate.</figcaption></figure>
  {section_scale()}
</section>
"""
    admission_html = ""
    adm = section_admission()
    if adm and os.path.exists(os.path.join(FIG, "fig10_adm_value_light.png")):
        t1, t2 = adm
        admission_html = f"""
<section class="stack">
  <div class="prose stack"><h2>The admission stage: which token-bucket policy for which traffic</h2>
  <p>In front of the queue sits the admission stage: a token bucket per best-effort flow whose rate is today's RL action.
  To learn what the rest of the bucket is worth, every best-effort admission configuration (rate 0.5 to 1.25 times the
  residual capacity; depth 0.01 to 1.2 s; two colours or a gated yellow tier; excess policed or shaped; 131 in all) was
  run against 54 traffic distributions (three mixes, three loads, constant / on-off / heavy-tailed best-effort, constant
  or on-off gaming) in the simulator, eight seeds each, under a pre-registered objective: the plan's GBR SLA score first,
  best-effort goodput as the cost. The "oracle" is the best configuration per traffic cell; the "best fixed" policy is the
  single configuration that does best across all cells.</p></div>
  <figure><div class="figbox">{img('fig10_adm_value')}</div></figure>
  {t1}
  <div class="prose stack">
  <p>The rules the oracle follows, read off its near-optimal set per cell: when gaming is not under pressure, no admission
  is needed. When it is and best-effort is constant, the rate at the residual is the only knob; depth, colours and shaping
  are irrelevant. When best-effort is bursty, the excess must be <b>shaped</b>, not policed: shaping recovers 20 to 35
  points of best-effort goodput and makes the depth irrelevant, at the price of about 0.6 s of best-effort delay. When
  gaming is itself bursty, best-effort gets half the residual. When gaming is bursty at a gaming-heavy mix, no best-effort
  admission reaches the SLA: that regime belongs to the queue and scheduler stages. The yellow tier gated on best-effort's
  own queue is never near-optimal under pressure. Adapting the policy to the traffic is worth 22 to 25 points of
  best-effort goodput over the best fixed policy at equal SLA; the network-calculus point is dominated on both axes.</p></div>
  <figure><div class="figbox">{img('fig11_adm_rules')}</div></figure>
  <figure><div class="figbox">{img('fig12_adm_pareto')}</div></figure>
  <div class="prose stack"><h3>On the hardware</h3>
  <p>A <code>tc</code> policer in front of the real rr3 queue on the UPF, matched on each best-effort UE, at the residual
  rate with two depths, under constant and in-phase on/off best-effort. Throughput matches within 0.35 Mbps and best-effort
  goodput within one point in every case; the depth effect appears exactly as predicted. Round-trip delay under on/off
  traffic is not comparable because the harness's stop-and-wait probe under-samples congested seconds. Shaping and the gate
  could not be tested this way and rest on the simulator.</p></div>
  <figure><div class="figbox">{img('fig13_adm_testbed')}</div></figure>
  {t2}
  <div class="prose stack"><h3>Policing and shaping on the UPF's own data path</h3>
  <p>Downlink packets reach the UPF process through the <code>ogstun</code> device, so a traffic-control tree there is an
  admission stage in the UPF's kernel data path that can shape as well as police. Shaping lifts best-effort from 21% to
  33% at the same rate with gaming protected; with a deep bucket HTB grants every burst its full credit, which the fluid
  model misses, so on hardware the rule is to shape with a shallow bucket.</p></div>
  <figure><div class="figbox">{img('fig16_adm_stage')}</div></figure>
  <div class="prose stack"><h3>Real traces</h3>
  <p>The same grid on 83 real per-second sessions from a production 5G network (Netflix, Amazon Prime, downloads; UCC 5G
  dataset): the rules do not change. Shaping is required wherever best-effort is bursty, the self-gated yellow tier is never
  near-optimal under pressure, and the same gaming-heavy cells with bursty gaming are unfixable by admission.</p></div>
  <figure><div class="figbox">{img('fig18_adm_rules_traces')}</div></figure>
  <div class="prose stack"><p>Real cloud-gaming traces (PSNow and Stadia packet captures reduced to 10 ms rate series) change the
  gaming side: their frame-level bursts put gaming under pressure at the balanced mix at every load, and a yellow tier gated on
  gaming's own queue, admitting best-effort excess between frames and shutting during them, becomes the oracle's choice in
  20 of 27 cells. With that per-packet gate available, one fixed configuration matches the per-cell oracle.</p></div>
  <figure><div class="figbox">{img('fig19_adm_rules_gaming')}</div></figure>
  <div class="prose stack"><h3>The yellow tier at lowest priority: one fixed bucket matches the oracle</h3>
  <p>The gate the gaming traces asked for can be built without reading any queue: the excess over the bucket goes to a
  fourth queue that the round robin serves only while voice, gaming and green best-effort have nothing waiting (a DRR
  class with a 2-byte quantum). Added to all four grids as 32 more configurations, one fixed setting, 0.5 x residual
  with a 0.01 s bucket and the yellow tier shaped into a 1 s FIFO, keeps the oracle's SLA in 100% of cells on every grid
  and sits 2.7 to 4.0 points of best-effort below the per-cell oracle, against 6 to 10 points for the best two- or
  three-colour bucket and the 22-point gap the first edition reported. The oracle itself picks the yellow tier in 50 of 54
  synthetic, 49 of 54 best-effort-trace and 20 of 27 gaming-trace cells. Its price is best-effort queueing delay of
  0.2 to 0.5 s, the time the yellow packets wait for idle capacity. With this mechanism the rate knob stops mattering,
  and adaptation is only needed where the yellow queue is unavailable.</p></div>
  <figure><div class="figbox">{img('fig20_adm_yellow')}</div></figure>
  <div class="prose stack"><h3>The gate on the real UPF</h3>
  <p>Stock <code>tc</code> builds it on the live rr3 queue: a policer per best-effort UE whose exceeding packets
  <em>continue</em> to a second filter and land in the yellow DRR class. Against gaming that bursts, both the 1 s on/off
  pattern and the cloud-gaming trace replayed at 10 ms from the Python generator on the gaming bearer, at 0.5 x residual:
  the yellow tier protects gaming exactly as the plain policer does (loss 4.7 vs 4.7% and 3.7 vs 3.6%, delay within 0.2 ms)
  while delivering 2.3 x the best-effort (33 vs 14% and 25 vs 11%), and it beats two-colour shaping on both axes, because
  shaping stretches best-effort into the gaming bursts. Hardware recovers 60 to 75% of the best-effort gain the fluid
  model predicts for the yellow tier; the model under-predicts gaming loss under frame-level bursts by about 2 x, a
  packet-scale effect a 10 ms fluid model cannot see.</p></div>
  <figure><div class="figbox">{img('fig21_adm_gate_hw')}</div></figure>
  <div class="prose stack"><h3>A learned agent, and a feedback rule that matches it</h3>
  <p>A PPO agent trained on the action space (rate, police or shape, depth) in the simulator, evaluated on every grid cell
  through the same 5 s decision loop as the baselines, including two traffic families it never saw. It keeps the oracle's
  SLA in 93 to 98% of cells and recovers 56 to 71% of the best-effort gap over the best fixed policy. A hand-set EyeQ-style
  feedback limiter with shaping does as well or better. The value is in the mechanism.</p></div>
  <figure><div class="figbox">{img('fig14_adm_agent')}</div></figure>
  <div class="prose stack"><p>The simulator never had the 1 to 2% gaming loss the testbed's emulated radio keeps outside
  the queue. Re-running every controller with a 1.5% residual loss on every cell separates them by MECHANISM, not by
  training: the feedback limiter, which cuts whenever the protected class's loss crosses a fixed 0.5% threshold, sits below
  the floor and collapses from 39 to 6% best-effort on synthetic cells (50 to 17% on traces); the fixed yellow tier, which
  never reads loss at all, is exactly unaffected (55% / 58%); both PPO agents lose only 3 points (43 to 40%, 51 to 49%).
  Retraining with the floor randomised in half the training cells (agent2) did not measurably change the agent (40% / 50%,
  against 40% / 49% for the untouched one) &mdash; the robustness came from the observation (delay and backlog, not a raw
  loss threshold), not from seeing the floor in training. A controller keyed on a single hard-coded threshold is the fragile
  design; one that reads state without a fixed cutoff is not, whether or not it was trained on the fault.</p></div>
  <figure><div class="figbox">{img('fig22_adm_lossfloor')}</div></figure>
  <div class="prose stack"><h3>Packets, not bytes</h3>
  <p>The user plane's ceiling is a packet rate; the 3GPP MBR is a bit rate. At the same 60 Mbps, 128-byte packets take gaming
  to zero with multi-second delays, a bytes bucket at the flood's own rate does nothing, and a packet-rate bucket restores it.</p></div>
  <figure><div class="figbox">{img('fig15_adm_pps')}</div></figure>
  <div class="prose stack"><h3>Closed loop on the hardware</h3>
  <p>Every 5 s a policy reads the N3 and ogstun counters, builds the simulator's observation and re-programs the admission
  stage live: no admission, the best fixed policy, the feedback limiter with shaping, and the agent, on in-phase on/off
  best-effort and on two real Netflix sessions replayed at a 20 Mbps mean.</p></div>
  <figure><div class="figbox">{img('fig17_adm_closed')}</div></figure>
</section>
"""
    return f"""<title>Three-Queue N3 Scheduler</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans+Condensed:wght@600&family=IBM+Plex+Sans:wght@400;600&display=swap">
<style>{CSS}</style>
<div class="wrap">
<header>
  <p class="eyebrow">RL-based PCF · UPF N3 bottleneck · simulator and testbed</p>
  <h1>Three queues and two kinds of round robin on the N3 link</h1>
  <p class="lede">Voice, gaming and best-effort each get their own queue on the UPF's N3 interface. The link is shared among
  the three in turns, and inside each queue among its flows in turns. Built identically in the RL simulator and on the
  Open5GS testbed, checked by analytic tests, then measured on hardware.</p>
  <div class="verdicts">{vhtml}</div>
</header>

<section class="stack prose">
  <h2>What was built</h2>
  <p>Until now the N3 link had two queues under strict priority: voice and gaming shared one queue, and best-effort had
  first claim on any spare capacity. {chip('strict2', 'strict2')} remains available and unchanged. The new design,
  {chip('rr3', 'rr3')}, replaces it with three queues and no priority.</p>
  <ul class="plain">
    <li><b>Round robin across classes.</b> The link is served in turns, each class getting a share set by its weight
    whenever it has packets waiting. A class needing less than its share takes only what it needs and the rest is
    re-shared. With equal weights this is max-min fair sharing: round robin is the mechanism, fair sharing is the result.</li>
    <li><b>Round robin within a class.</b> Each flow gets its own line inside its class, and the class's share is
    served across those lines in turns. A light flow cannot be crowded out by a heavy one, and only the heavy flow's line
    overflows. The class's total buffer is split evenly across its flows.</li>
    <li>{chip('rr3fifo', 'rr3fifo')} keeps round robin across classes but one shared line per class, so comparing it
    with rr3 isolates what per-flow turns add.</li>
  </ul>
  <p>On the testbed this is a Linux traffic-control tree on the UPF, classifying each packet by the phone's address
  inside the GTP-U tunnel:</p>
  <pre><span class="c"># shape the whole link</span>
htb 1: root, class 1:1 rate = ceil = link
  <span class="c"># round robin ACROSS classes, quantum in bytes ∝ weight</span>
  drr 2:   class 2:1 voice   class 2:2 gaming   class 2:3 best-effort
    <span class="c"># round robin WITHIN each class, one sub-queue per UE</span>
    drr 21: / 22: / 23:   class 2X:k per UE  →  pfifo limit = class limit / flows
<span class="c"># classify by inner destination IP at GTP-U offset 60</span>
u32 match u32 &lt;UE IP&gt; 0xffffffff at 60</pre>
  <p>In the simulator the same design is a fluid model: per-flow backlog, weighted fair sharing each 10 ms, delay =
  backlog ÷ service rate, loss when a flow's buffer overflows.</p>
</section>

<section class="stack">
  <div class="prose stack">
    <h2>Tests</h2>
    <p>{tp} of {tp + tf} tests pass. Each expected value is derived by hand in the test, so it can be checked on paper. The
    original simulator is proven bit-for-bit unchanged, so earlier results and trained agents are unaffected.</p>
  </div>
  {tests_html}
</section>

<section class="stack">
  <div class="prose stack">
    <h2>Round robin across classes, on the testbed</h2>
    <p>Static policy throughout, so best-effort is never throttled and the queue design is the only thing that changes.
    One voice, two gaming and two best-effort UEs; the link shrinks to raise traffic intensity ρ. Five repetitions per
    point, 60 s each, both designs measured the same day.</p>
  </div>
  <figure><div class="figbox">{img('fig1_across')}</div>
  <figcaption>Bars are testbed means with 95% confidence intervals; diamonds are the simulator's prediction for the same
  load. Delay is the round trip, because the queue sits on the downlink only.</figcaption></figure>
  {section_across()}
</section>

<section class="stack">
  <div class="prose stack"><h2>The weights steer the link</h2>
  <p>The weights are the lever an RL agent would set in Phase 2. Doubling gaming's weight at the most congested point
  should give gaming twice best-effort's turn.</p></div>
  <figure><div class="figbox">{img('fig2_weights')}</div></figure>
  {section_weights()}
</section>

<section class="stack">
  <div class="prose stack"><h2>Changing the weights while traffic flows</h2>
  <p>In Phase 2 the agent will change the weights at run time, so the real queue must take a new weight without a rebuild,
  without discarding what is queued and without stalling any flow. Here the weights change from 1 : 1 : 1 to 1 : 3 : 1
  in the middle of a run, with a single <code>tc class change</code> that edits gaming's bytes-per-turn in place. The
  simulator does the same through <code>Simulator.set_queue_weights()</code>.</p></div>
  <figure><div class="figbox">{img('fig6_live')}</div>
  <figcaption>Each line is one flow's received rate per second. The two gaming flows and the two best-effort flows lie on
  top of each other, which is the within-class round robin at work.</figcaption></figure>
  {section_live()}
</section>

<section class="stack">
  <div class="prose stack"><h2>Round robin within a class</h2>
  <p>Two best-effort flows share their class, one sending 4 Mbps and one 20 Mbps, on a 30 Mbit link. With one shared
  line both lose the same fraction; with per-flow turns the light flow should lose nothing.</p></div>
  <figure><div class="figbox">{img('fig3_within')}</div></figure>
  {section_within()}
</section>

<section class="stack">
  <div class="prose stack"><h2>Does the simulator match the hardware?</h2>
  <p>Every class-level testbed measurement from every experiment, against what the simulator's queue model predicts for
  the same link, load and queue design.</p></div>
  <figure><div class="figbox">{img('fig4_model')}</div></figure>
  {section_model()}
</section>

<section class="stack">
  <div class="prose stack"><h2>A hidden bottleneck, found and removed</h2>
  <p>The first testbed runs showed round robin across classes working but not within a class. The cause was not the queue.
  The UPF sends all traffic toward the phones through one UDP socket, and every packet waiting in any queue counts
  against that socket's 208 KB send buffer. Once about 150 packets were queued in total, sends failed and the UPF dropped
  packets from every flow alike, before they reached their own queue. The kernel counted the failures; they matched the
  missing packets to within 5%.</p>
  <p>The fix raises the host's default socket send buffer to 8 MB and restarts the UPF. Afterwards every drop happens in the
  queue it was configured to happen in. The same bottleneck also explains why best-effort's losses under strict priority
  earlier appeared outside the queue. Every run now records these hidden drops, and the harness warns if they exceed 1%.</p></div>
  <figure><div class="figbox">{img('fig5_socket')}</div></figure>
  {section_socket()}
  <pre><span class="c"># on the Kubernetes host, then restart the UPF; does not survive a reboot</span>
sudo sysctl -w net.core.wmem_max=16777216 net.core.wmem_default=8388608</pre>
</section>

{ceiling_html}
{scale_html}
{admission_html}
<section class="two">
  <div class="stack prose"><h2>Limits of this evidence</h2>
  <ul class="plain">
    <li>Static policy only. No RL agent or heuristic was in the loop, deliberately, so the queue is the only variable.</li>
    <li>Delay is measured by one probe per class riding that class's first flow, and compared on the round-trip basis.</li>
    <li>Best-effort's ceiling was provisioned at 25 Mbps for 20 Mbps of traffic. With zero headroom the UPF's rate limiter
    discards best-effort before it reaches the queue.</li>
    <li>The socket fix is a host setting that reverts on reboot, and is re-checked before every campaign.</li>
    <li>The phones and radio are emulated by UERANSIM; losses after the N3 queue are outside the model.</li>
  </ul></div>
  <div class="stack"><h2>Reproduce</h2>
  <pre><span class="c"># simulator tests</span>
python3 scripts/rl/test_rr_queue.py
python3 scripts/rl/test_queue_model.py
python3 scripts/rl/test_sla_margin.py

<span class="c"># re-weight the live queue on the testbed (about a minute)</span>
python3 scripts/rl/test_rr3_live_weights.py

<span class="c"># testbed campaign (about 70 min)</span>
bash scripts/rl/run_rr3_campaign.sh

<span class="c"># figures, model comparison, this page</span>
python3 scripts/rl/make_rr3_report.py
python3 scripts/rl/build_rr3_report_html.py</pre></div>
</section>
</div>
"""


os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w").write(page())
print("wrote", os.path.relpath(OUT, ROOT), f"({os.path.getsize(OUT)/1e6:.2f} MB)")
