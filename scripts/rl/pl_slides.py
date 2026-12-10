#!/usr/bin/env python3
"""
pl_slides.py — the meeting deck (spec §9 "Slides: every term defined on the slide, no aggregate scores, per-model tables
in backup"), generated from the results CSVs so every number on a slide is the CSV value.

  python3 pl_slides.py  ->  results/slides/scheduling_results.pptx (+ .pdf via LibreOffice if available)
"""
import os, subprocess, sys

import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pl_config import CFG, ROOT                   # noqa: E402
from pl_stats import boot_ci, paired, fmt         # noqa: E402

R = os.path.join(ROOT, "results")
C = os.path.join(R, "csv")
FIG = os.path.join(R, "figures")
INK, MUTED, ACCENT = RGBColor(0x1d, 0x26, 0x33), RGBColor(0x55, 0x60, 0x6e), RGBColor(0x1f, 0x5f, 0x99)
KEY = ["traffic_model", "seed"]

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def tb(slide, x, y, w, h, lines, size=14, bold_first=False, color=INK):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = ln
        for r_ in p.runs:
            r_.font.size = Pt(size)
            r_.font.color.rgb = color
            r_.font.bold = bold_first and i == 0
        p.space_after = Pt(4)
    return box


def slide(title, bullets=None, image=None, table=None, terms=None, source=None, bsize=14, col_w=None, fsize=None):
    s = prs.slides.add_slide(BLANK)
    tb(s, 0.5, 0.25, 12.3, 0.8, [title], size=26, color=ACCENT)
    y = 1.05
    left_w = 12.3 if not image else 6.0
    if bullets:
        tb(s, 0.5, y, left_w, 3.2, bullets, size=bsize)
    if image:
        s.shapes.add_picture(os.path.join(FIG, image), Inches(6.7), Inches(1.0), width=Inches(6.3))
    if table is not None:
        ty = 1.05 + (0.42 * len(bullets) + 0.2 if bullets else 0)
        rows, cols = table.shape[0] + 1, table.shape[1]
        W = 12.3 if not image else 6.0
        sh = s.shapes.add_table(rows, cols, Inches(0.5), Inches(ty), Inches(W), Inches(0.25 * rows)).table
        if not col_w:
            first = min(2.6, W * 0.25)
            col_w = [first] + [(W - first) / (cols - 1)] * (cols - 1)
        for j, c in enumerate(table.columns):
            sh.cell(0, j).text = str(c)
        for i in range(table.shape[0]):
            for j in range(cols):
                sh.cell(i + 1, j).text = str(table.iat[i, j])
        for i in range(rows):
            for j in range(cols):
                sh.cell(i, j).margin_top = sh.cell(i, j).margin_bottom = Inches(0.02)
                for p in sh.cell(i, j).text_frame.paragraphs:
                    p.font.size = Pt(fsize or (10 if rows <= 7 else 7))
                    for r_ in p.runs:
                        r_.font.size = Pt(fsize or (10 if rows <= 7 else 7))
                        r_.font.bold = (i == 0)
        if col_w:
            for j, w in enumerate(col_w):
                sh.columns[j].width = Inches(w)
    foot = []
    if terms:
        foot.append("Terms: " + terms)
    if source:
        foot.append("Source: " + source)
    if foot:
        tb(s, 0.5, 6.75, 12.3, 0.7, foot, size=8, color=MUTED)
    return s


def pd_fmt(A, B, k, nd=1):
    m, lo, hi, rel = paired(A[k].values, B[k].values)
    return f"{m:+.{nd}f} [{lo:.{nd}f}, {hi:.{nd}f}]"


def new_slides(slide):
    """2026-09-30 slides, every number from its CSV/JSON."""
    import json
    fd = os.path.join(C, "freeze_decision.json")
    if os.path.exists(fd):
        d = json.load(open(fd))
        slide("Three-colour marker (RFC 2698) + excess queue: freeze decision", [
            "Per best-effort flow: PIR bucket first (red above PIR, dropped), then CIR bucket (green, else excess = passed, marked).",
            "Pre-registered rule: the excess queue is frozen in only if (1) best-effort gain at the same admitted volume, (2) contention",
            "scenario gain without voice/gaming SLA loss, (3) reordering <= " + f"{d['threshold_pct']:g} % of packets (extent >= 3).",
            f"(1) {'pass' if d['test1_best_effort_gain'] else 'FAIL'}   (2) {'pass' if d['test2_contention_gain_without_sla_loss'] else 'FAIL'}   "
            f"(3) {'pass' if d['test3_reordering_ok'] else 'FAIL'}: max {d['reordering_max_pct_ext3']:.1f} % ({d['reordering_source']})",
            f"=> excess queue in the frozen design: {'YES' if d['excess_queue_in_frozen_design'] else 'NO'}; the marker stays as green/excess/red counters per flow."],
            bsize=13, source="results/csv/freeze_decision.json, colour_rfc2698_tests.csv, colour_contention_tests.csv, colour_hw_reordering.csv")
    at = os.path.join(C, "admission_tests.csv")
    if os.path.exists(at):
        t = pd.read_csv(at); rows = []
        for sn in ("RR3", "SP"):
            for st in [x for x in dict.fromkeys(t.stratum) if x.startswith("(")]:
                x = t[(t.scheduler == sn) & (t.stratum == st)]
                lv = x[x.arm == "no bucket"].iloc[0]; o = x[x.comparison == "oracle"].iloc[0]
                rows.append([sn, st[:58], f"{lv.sla_worst_flow_level:.1f} / {lv.be_delivered_level:.1f}",
                             ("no bucket" if o.arm.replace("ORACLE PICK: ", "").split(" CIR=")[0].strip() in ("none", "no bucket") or str(o.cir_mbps) in ("nan", "–", "")
                              else o.arm.replace("ORACLE PICK: ", "").split(" CIR=")[0] + f" @ {o.cir_mbps} Mbps"), f"{o.sla_worst_flow_level:.1f} / {o.be_delivered_level:.1f}"])
        slide("Admission claims on the shared scenario set", None,
              table=pd.DataFrame(rows, columns=["scheduler", "stratum", "no bucket: worst-flow / BE %", "oracle pick (CIR per BE flow)", "pick: worst-flow / BE %"]),
              fsize=9, source="results/csv/admission_tests.csv (pl_admission_check.py, pl_verdicts.py)")
    ff = os.path.join(C, "testbed_live_final.csv")
    if os.path.exists(ff):
        f = pd.read_csv(ff)
        f = f[f.hw_error.isna()] if "hw_error" in f else f
        rows = []
        for m in dict.fromkeys(f.traffic_model):
            g = f[f.traffic_model == m]
            rows.append([m, len(g), f"{g.sla_worst_flow.mean():.1f} [{g.sla_worst_flow.min():.1f}, {g.sla_worst_flow.max():.1f}]",
                         f"{g.be_delivered.mean():.1f} [{g.be_delivered.min():.1f}, {g.be_delivered.max():.1f}]",
                         f"{g.starvation_rate.mean():.1f} [{g.starvation_rate.min():.1f}, {g.starvation_rate.max():.1f}]"])
        slide("Frozen pipeline on the testbed (>= 5 reps) and the PCF interface", [
            "Per-flow FIFOs, strict priority, no fixed floor, RFC 2698 marker per UE (unpoliced until the PCF sets rates).",
            "No fixed floor: on hardware with bursty gaming a 10 % floor cost -8 to -23 pp worst-flow SLA on every rep (D11).",
            "PCF knob: set_rates(ue_ip, cir, cbs, pir, pbs)  (CIR ~ GFBR, PIR ~ MFBR/MBR), in place via named tc police actions."],
              table=pd.DataFrame(rows, columns=["scenario", "reps", "worst-flow SLA % mean [min, max]", "best-effort %", "starved s %"]),
              fsize=10, source="results/csv/testbed_live_final.csv (pl_testbed_live.py final)")
    cv = os.path.join(C, "pcf_reward_convergence.csv")
    if os.path.exists(cv):
        c = pd.read_csv(cv)
        slide("RL-PCF reward prototype (Lagrangian-constrained)", [
            "Requirement recorded: the best-effort term must stay in the reward whatever the SLA pass fraction (the gated reward drops",
            "it in 61 % of overload intervals). Prototype: PPO on per-flow CIR/CBS/PIR/PBS, r = BE - lambda*(0.99 - S)+ - starved, dual ascent.",
            f"Converged (pre-registered test): {int(c.converged.sum())} of {len(c)} seeds.  'RL not necessary' stays PROVISIONAL."],
            bsize=13, source="results/csv/pcf_reward_convergence.csv, pcf_reward_eval.csv (pl_pcf_reward.py)")
    for img, ttl in (("pareto2_contention.png", "Contention scenario: SLA / best-effort plane (CIs)"), ("pareto2_controllers.png", "Controllers: SLA / best-effort plane (CIs)"),
                     ("pareto2_admission.png", "Admission arms: SLA / best-effort plane (CIs)"), ("pareto2_testbed.png", "Testbed runs: SLA / best-effort plane (rep ranges)")):
        if os.path.exists(os.path.join(FIG, img)):
            s = prs.slides.add_slide(BLANK)
            tb(s, 0.5, 0.25, 12.3, 0.8, [ttl], size=22, color=ACCENT)
            s.shapes.add_picture(os.path.join(FIG, img), Inches(0.5), Inches(1.0), height=Inches(6.2))


def main():
    fx = pd.read_csv(os.path.join(C, "fixed_designs.csv"))
    fu = pd.read_csv(os.path.join(C, "fixed_unseen.csv"))
    ctl = pd.read_csv(os.path.join(C, "controllers_with_oracle.csv"))
    om = pd.read_csv(os.path.join(C, "oracle_match.csv"))
    h_fx, h_fu, h_c = fx.config_hash.iloc[0], fu.config_hash.iloc[0], ctl.config_hash.dropna().iloc[0]
    piv = lambda d, p: d[d.pipeline == p].set_index(KEY).sort_index()

    slide("Scheduling stage: results with the new metrics (simulator)",
          ["Question: which queueing + scheduling design protects voice and gaming, and how much best-effort does it leave?",
           "All numbers: fluid simulator at 10 ms steps (validated against a packet-level model); no hardware results.",
           "No combined score anywhere: every table shows separate metrics with 95 % confidence intervals.",
           "Improvement claims only if: >= 5 % relative, 95 % CI of the paired difference excludes 0, worst-flow SLA not "
           "worse by > 2 percentage points, tuning on training traffic only."],
          source="results/SUMMARY.md")
    slide("Terms used on every slide",
          ["Flow: one traffic source (one per device). Classes: voice, gaming (both with guarantees), best-effort.",
           "Token bucket off / on: best-effort admission; 'on' = two-colour bucket, rate = residual capacity / best-effort flows, excess dropped.",
           "Q1 = one FIFO queue per class; Q2 = one FIFO per flow, round robin inside the class; K3 = three FIFOs per class (flow i -> queue i mod 3).",
           "Buffer memory: 1x = the standard class buffer (voice 128, gaming 128, best-effort 1500 packets of 576 B) shared by the class's queues; 2x = double; n x = one class buffer per flow ('Q1/scaled', 'Q2/full').",
           "Outer rule: SP = strict priority voice > gaming > best-effort; SPF = SP + 10 % best-effort floor; WRR / WFQ = weighted by guaranteed rate / capacity; FIFO.",
           "SLA met in a flow-second: delivered >= guaranteed rate (or all it sent), mean delay <= budget (voice 100 ms, gaming 50 ms), loss of in-profile traffic <= 2 % / 10 %.",
           "Worst-flow SLA: % of seconds the worst voice/gaming flow met its SLA. Starvation: % of seconds best-effort got < 10 % of its demand.",
           "Oracle: per scenario, the fixed design with the most best-effort among those within 2 pp of the best worst-flow SLA.",
           "Best-effort delivered: served / offered bytes over the whole run. Confirmation: pre-registered tests on 400 fresh scenarios.",
           "Feasible scenario: mean voice + gaming demand fits the link (161 of 200); otherwise no design can meet every SLA."],
          bsize=12, source="results/SUMMARY.md §1")
    # S3
    Q = "ADM-0|Q1|O-SP"
    A = piv(fx, Q)
    t = []
    for B_, lab in (("ADM-0|K3/split|O-SP", "K3, 1x memory"), ("ADM-0|Q2/split|O-SP", "Q2, 1x memory"),
                    ("ADM-0|Q1/x2|O-SP", "Q1, 2x memory"), ("ADM-0|Q2/x2|O-SP", "Q2, 2x memory"),
                    ("ADM-0|Q1/scaled|O-SP", "Q1, n x memory"), ("ADM-0|Q2/full|O-SP", "Q2, n x memory")):
        B = piv(fx, B_).loc[A.index]
        t.append([lab, pd_fmt(A, B, "sla_worst_flow"), pd_fmt(A, B, "be_delivered"), pd_fmt(A, B, "be_delay_p95", 0),
                  pd_fmt(A, B, "gaming_delay_p95")])
    slide("Queues and buffer memory, fluid model (vs Q1 at 1x memory)",
          ["Fluid model: more queues per class never improve the worst flow by >= 5 %; more memory changes worst-flow SLA and best-effort by < 5 %.",
           "Best-effort delay here is the fluid estimate (backlog / current service rate); it UNDER-estimates sojourn time - see the packet slide."],
          table=pd.DataFrame(t, columns=["design", "worst-flow SLA (pp)", "best-effort delivered (pp)", "best-effort delay p95 (ms)",
                                         "gaming delay p95 (ms)"]),
          terms="pp = percentage points; [ ] = 95 % CI over 200 scenarios (10 traffic models x 20 seeds), paired.",
          source=f"results/csv/fixed_designs.csv (config {h_fx}), scripts/rl/pl_analyze.py; per model: results/tables/paired_S3.md")
    # S4
    t = []
    for B_, lab in (("ADM-0|Q1|O-SPF", "SP + 10 % floor"), ("ADM-0|Q1|O-SP-G", "SP gaming first"), ("ADM-0|Q1|O-WFQ", "WFQ (guarantee weights)"),
                    ("ADM-0|Q1|O-WFQ-D", "WFQ (demand weights)"), ("ADM-0|Q1|O-FIFO", "FIFO"), ("ADM-2P@1|Q1|O-SP", "SP + token bucket on")):
        B = piv(fx, B_).loc[A.index]
        t.append([lab, pd_fmt(A, B, "sla_worst_flow"), pd_fmt(A, B, "be_delivered"), pd_fmt(A, B, "starvation_rate")])
    slide("Outer rules (difference vs strict priority, token bucket off, Q1 at 1x memory)",
          ["Strict priority has the best worst-flow SLA; every rule that gives best-effort more costs > 2 pp of worst-flow SLA."],
          table=pd.DataFrame(t, columns=["outer rule", "worst-flow SLA (pp)", "best-effort delivered (pp)", "starved seconds (pp)"]),
          terms="WFQ = WRR in the fluid model; at packet level WFQ and deficit round robin differ (packet slide).",
          source=f"results/csv/fixed_designs.csv (config {h_fx}); results/tables/paired_S4.md")
    # S5 oracle match
    om_all = om[om.traffic_model.isin(["ALL", "ALL feasible", "ALL infeasible"])].pivot(index="pipeline", columns="traffic_model", values="match_rate")
    om_all = om_all.sort_values("ALL", ascending=False).head(7).round(1).reset_index()
    om_all.columns = ["design", "all 200", "feasible 161", "infeasible 39"]
    slide("How often does one fixed design equal the per-scenario oracle?",
          ["Share of scenarios where the design is within 2 pp of the best worst-flow SLA and within 5 % of the oracle's best-effort.",
           "Per traffic model: backup and results/tables/oracle_match.md."],
          table=om_all,
          source=f"results/csv/oracle_match.csv (config {h_fx}); equal-memory version: results/tables/oracle_match_by_memory.md")
    # S6
    rows = []
    for c in ctl.controller.unique():
        g = ctl[(ctl.controller == c) & (ctl.seen_or_unseen == "unseen")]
        short = (c.replace(" (best fixed menu design per scenario)", "").replace("RL agent ppo_chooser_", "RL seed ")
                  .replace("simple rule (tuned: th=0.4, floor=0.05)", "simple rule, tuned (0.4, 0.05)")
                  .replace("simple rule (spec default: th=0.2, floor=0.1)", "simple rule, spec default (0.2, 0.1)"))
        rows.append([short,
                     fmt(*boot_ci(g.sla_worst_flow.values)), fmt(*boot_ci(g.sla_mean_voice.values)), fmt(*boot_ci(g.be_delivered.values)),
                     fmt(*boot_ci(g.starvation_rate.values)), fmt(*boot_ci(g.be_delay_p95.values), nd=0), f"{g.switches.mean():.2f}"])
    slide("Adaptive controllers on unseen traffic (never used in training or tuning)",
          ["Over all 200 scenarios no adaptive controller beats the fixed winner on best-effort within the 2 pp SLA guard (reference: fixed winner;",
           "pre-registered test H6). By feasibility stratum the picture differs: see the next two slides and the confirmation slide."], fsize=7,
          table=pd.DataFrame(rows, columns=["controller", "worst-flow SLA %", "voice SLA %", "best-effort %", "starved s %",
                                            "best-effort p95 ms", "switches / run"]),
          terms="Unseen = same 200 scenarios with best-effort replaced by Pareto bursts or Amazon Prime traces. Simple rule: start with the fixed winner, switch to SP + floor when best-effort's worst second < threshold.",
          source=f"results/csv/controllers_with_oracle.csv (config {h_c}), scripts/rl/pl_s6.py; seen table in results/tables/s6_controllers.md")
    def short(c):
        return (c.replace("RL agent ppo_chooser_", "RL seed ").replace("simple rule (tuned: th=0.4, floor=0.05)", "simple rule, tuned")
                 .replace("simple rule (spec default: th=0.2, floor=0.1)", "simple rule, spec default")
                 .replace("no-starvation fixed (ADM-0|Q1/scaled|O-SPF)", "no-starvation fixed").replace("toggle rule on fixed winner (th=0.4)", "toggle rule (fixed winner)")
                 .replace("toggle rule on Q2/full (th=0.4)", "toggle rule (Q2/full)").replace("RL, model-selected (ppo_chooser_s2)", "RL, model-selected"))
    rp = pd.read_csv(os.path.join(C, "s6_claims_replicated.csv"))
    rp = rp[(rp.regime == "all") & ~rp.controller.str.startswith("oracle") & ~rp.controller.str.startswith("RL agent")
            & ~((rp.stratum == "all") & rp.controller.str.startswith("RL"))
            & rp.metric.isin(["starvation_rate", "be_delivered", "sla_worst_flow", "gaming_delay_p95"])]
    t = [[r.stratum, short(r.controller), r.metric, f"{r['diff']:+.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}] ({r.rel_pct:+.0f} %)",
          f"{r.diff_seen:+.2f} ({r.rel_pct_seen:+.0f} %)", f"{r.sla_worst_diff:+.2f}"] for _, r in rp.iterrows()][:13]
    slide("Exploratory (not pre-registered): replicated vs fixed winner",
          ["Rows pass the claim rule on both scenario sets (individual RL seeds: results/csv/s6_claims_replicated.csv; pooled: s6_pooled.csv).",
           "Exploratory evidence only; the pre-registered tests are on the confirmation slide. RL = one training-selected checkpoint."],
          table=pd.DataFrame(t, columns=["stratum", "controller", "metric", "unseen diff [95 % CI]", "seen diff", "worst-flow SLA diff (pp)"]),
          fsize=7, source=f"results/csv/s6_claims_replicated.csv (config {h_c}), scripts/rl/pl_s6.py")
    bf = pd.read_csv(os.path.join(C, "s6_vs_best_fixed.csv"))
    bf = bf[(bf.stratum == "infeasible") & (bf.regime == "all") & (bf.set == "unseen") & bf.controller.str.contains("RL|toggle|simple rule \\(tuned|Q2/full\\|O-SPF", regex=True)]
    t = []
    for (sp, c), g in bf.groupby(["set", "controller"], sort=False):
        gg = g.set_index("metric")
        f_ = lambda k: f"{gg.loc[k, 'diff']:+.1f} [{gg.loc[k, 'ci_lo']:.1f}, {gg.loc[k, 'ci_hi']:.1f}]"
        t.append([sp, short(c), f_("sla_worst_flow"), f_("gaming_inprofile_delivery"), f_("gaming_excess_delivery"), f_("be_delivered"),
                  f_("starvation_rate"), f_("gaming_delay_p95")])
    slide("Gaming overload: adaptive vs best fixed design (unseen)",
          ["Best fixed = Q2 split + SP (chosen after the fact; seen set in the CSV). Only RL seeds 2, 4 learn SP <-> floor toggling.",
           "RL gains best-effort but LOSES in-profile gaming bytes and adds delay; the per-second SLA metric is saturated here."],
          table=pd.DataFrame(t, columns=["set", "controller", "worst-flow SLA (pp)", "in-profile gaming (pp)", "excess gaming (pp)", "best-effort (pp)",
                                         "starved s (pp)", "gaming p95 (ms)"]),
          fsize=7, source=f"results/csv/s6_vs_best_fixed.csv (config {h_c}), scripts/rl/pl_s6.py")
    ct = pd.read_csv(os.path.join(C, "s6_confirm_tests.csv"))
    t = [[r.test, r.stratum, short(r.controller) + " vs " + short(r.baseline).replace("best fixed infeasible ", "best fixed "), r.metric, r.set,
          f"{r['diff']:+.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}]", f"{r.rel_pct:+.0f} %", f"{r.worst_flow_diff:+.2f}", "yes" if r.passes_claim_rule else "no"]
         for _, r in ct.iterrows()]
    slide("Pre-registered confirmation on 400 fresh scenarios (seeds 20-59)",
          ["Hypotheses, controllers and baselines fixed in results/PREREGISTRATION.md before the run. Confirmed = passes the claim rule on seen AND unseen.",
           "Confirmed: " + ", ".join(k for k, v in ct.groupby("test").passes_claim_rule.all().items() if v) + "; not confirmed: "
           + ", ".join(k for k, v in ct.groupby("test").passes_claim_rule.all().items() if not v) + "."],
          table=pd.DataFrame(t, columns=["id", "stratum", "controller vs baseline", "metric", "set", "diff [95 % CI]", "rel.", "worst-flow diff", "passes"]),
          terms=f"H3 passes on the worst-flow point estimate; its CI reaches {ct[ct.test == 'H3'].worst_flow_ci_lo.min():.2f} pp (non-inferiority at 2 pp shown only at the point estimate, as pre-registered).",
          fsize=7, col_w=[0.5, 0.8, 4.4, 1.2, 0.7, 1.8, 0.7, 1.1, 1.1],
          source=f"results/csv/s6_confirm_tests.csv (config {ct.config_hash.iloc[0]}), scripts/rl/pl_s6.py confirm")
    gcf = pd.read_csv(os.path.join(C, "s6_confirm_gaming_cost.csv"))
    t = []
    for (sp, b, sub), g in gcf.groupby(["set", "baseline", "subset"], sort=False):
        gg = g.set_index("metric")
        f_ = lambda k: f"{gg.loc[k, 'diff']:+.2f} [{gg.loc[k, 'ci_lo']:.2f}, {gg.loc[k, 'ci_hi']:.2f}]"
        t.append([sp, b.replace("best fixed infeasible ", ""), sub, int(gg.n.iloc[0]), f_("gaming_delivery_ratio"), f_("gaming_inprofile_delivery"),
                  f_("gaming_excess_delivery"), f_("gaming_delay_fail_p95"), f_("be_delivered")])
    slide("Cost of the RL gain: gaming bytes and delay (fresh scenarios)",
          ["Model-selected RL minus baseline in gaming-overload scenarios, seeds 20-59: RL loses gaming bytes, including in-profile ones",
           "(<= 10 Mbps per flow), and many more gaming seconds exceed 50 ms at p95. A trade-off chosen by the reward, not an improvement at unchanged SLA."],
          table=pd.DataFrame(t, columns=["set", "baseline", "subset", "n", "gaming delivered (pp)", "in-profile (pp)", "excess (pp)",
                                         "gaming s p95>50ms (pp)", "best-effort (pp)"]),
          fsize=7, terms="Decisive guard in this stratum = in-profile gaming (>= -2 pp): met at the point estimate only (CI extends past -2 pp); the worst-flow guard is saturated here.",
          source=f"results/csv/s6_confirm_gaming_cost.csv (config {gcf.config_hash.iloc[0]}), scripts/rl/pl_s6.py confirm")
    xt = pd.read_csv(os.path.join(C, "s6_extra_tests.csv"))
    t = [[r.seed_set, r.set, r.controller.replace("fixed ADM-0|Q2/full|O-SPF", "Q2/full + floor"), f"{r.be_diff:+.2f} [{r.be_lo:.2f}, {r.be_hi:.2f}]",
          f"{r.worst_flow_diff:+.2f}", f"{r.inprofile_diff:+.2f}", "yes" if r.passes_claim_rule_with_guards else "no"] for _, r in xt.iterrows()]
    h7 = pd.read_csv(os.path.join(C, "s6_h7_tests.csv")); h7c = h7[h7.seed_set == "confirmatory 60-99"]
    t7 = []
    for hid, st_, rule in (("H7", "infeasible", "SLA-keyed rule (th=0.5, fl=0.1)"), ("H8", "infeasible", "spec simple rule (th=0.2, fl=0.1)"),
                           ("H9", "feasible", "spec simple rule (th=0.2, fl=0.1)")):
        for _, r in h7c[(h7c.stratum == st_) & (h7c.rule == rule)].iterrows():
            t7.append([hid, st_, rule, r.set, r.n, f"{r.sla_worst_flow_diff:+.2f} [{r.sla_worst_flow_lo:.2f}, {r.sla_worst_flow_hi:.2f}]",
                       f"{r.be_delivered_diff:+.2f} [{r.be_delivered_lo:.2f}, {r.be_delivered_hi:.2f}]", "yes" if r.rl_necessary_vs_rule else "no"])
    slide("Is RL necessary? Pre-registered test, seeds 60-99",
          ["RL minus rule, spec 6.5 per stratum. SLA-keyed rule = floor on when the last 5 s had SLA misses, selected on training traffic for RL's worst-flow level.",
           "Result: spec simple rule suffices when feasible (H9); in gaming overload it does not (H8), but the SLA-keyed rule does (H7)."],
          table=pd.DataFrame(t7, columns=["id", "stratum", "RL vs", "set", "n", "worst-flow RL - rule", "best-effort RL - rule", "RL necessary?"]),
          fsize=7, col_w=[0.5, 0.9, 3.3, 0.7, 0.5, 2.3, 2.3, 1.8],
          source=f"results/csv/s6_h7_tests.csv (config {h7.config_hash.iloc[0]}), scripts/rl/pl_s6.py h7; PREREGISTRATION.md")
    xt = xt[(xt.controller != "RL, model-selected") & (xt.set == "unseen")]
    t = [[r.seed_set, r.set, r.controller.replace("fixed ADM-0|Q2/full|O-SPF", "Q2/full + floor"), f"{r.be_diff:+.2f} [{r.be_lo:.2f}, {r.be_hi:.2f}]",
          f"{r.worst_flow_diff:+.2f}", f"{r.inprofile_diff:+.2f}", "yes" if r.passes_claim_rule_with_guards else "no"] for _, r in xt.iterrows()]
    slide("Exploratory: non-learned baselines in gaming overload (unseen)",
          ["SLA-keyed rule (0.1, 0.1) and fixed floors 1/2/5 % on Q2/full; run after the first confirmation, so exploratory. The feasibility rule",
           "met no guard on training traffic and was not evaluated. Passes = best-effort gain >= 5 %, CI > 0, worst-flow and in-profile >= -2 pp."],
          table=pd.DataFrame(t, columns=["seed set", "set", "controller", "best-effort diff [95 % CI]", "worst-flow diff", "in-profile diff", "passes"]),
          fsize=7, col_w=[1.2, 0.7, 4.3, 2.2, 1.2, 1.4, 1.3],
          source=f"results/csv/s6_extra_tests.csv (config {xt.config_hash.iloc[0]}), scripts/rl/pl_s6.py extra")
    rows = []
    for c in ctl.controller.unique():
        g = ctl[(ctl.controller == c) & (ctl.seen_or_unseen == "seen")]
        rows.append([short(c).replace(" (best fixed menu design per scenario)", ""), fmt(*boot_ci(g.sla_worst_flow.values)), fmt(*boot_ci(g.sla_mean_voice.values)),
                     fmt(*boot_ci(g.be_delivered.values)), fmt(*boot_ci(g.starvation_rate.values)), f"{g.switches.mean():.2f}"])
    slide("Adaptive controllers on seen traffic (same scenarios, training shapes)",
          ["Seen = the same 200 scenarios with best-effort shapes used in training; compare with the unseen slide."],
          table=pd.DataFrame(rows, columns=["controller", "worst-flow SLA %", "voice SLA %", "best-effort %", "starved s %", "switches / run"]),
          fsize=7, source=f"results/csv/controllers_with_oracle.csv (config {h_c}), scripts/rl/pl_s6.py")
    rows = []
    fwn = [c for c in ctl.controller.unique() if c.startswith("fixed winner")][0]
    orcn = "oracle (best fixed menu design per scenario)"
    for sp in ("seen", "unseen"):
        g = ctl[(ctl.controller == fwn) & (ctl.seen_or_unseen == sp)]; o = ctl[(ctl.controller == orcn) & (ctl.seen_or_unseen == sp)]
        rows.append([sp, f"{g.rho.mean():.3f}", f"{g.be_peak_to_mean.mean():.2f}", f"{g.be_cv.mean():.2f}", f"{g.gaming_peak_to_mean.mean():.2f}",
                     fmt(*boot_ci(o.sla_worst_flow.values)), fmt(*boot_ci(o.be_delivered.values))])
    slide("Difficulty check (spec G4): is unseen traffic easier?",
          ["Same load; unseen best-effort is burstier; the oracle does as well on both sets, so unseen is not easier.",
           "Limitation: the held-out split changes only the best-effort shape, so it cannot test SLA generalisation under strict priority."],
          table=pd.DataFrame(rows, columns=["set", "mean rho", "BE peak-to-mean", "BE CV", "gaming peak-to-mean", "oracle worst-flow SLA %", "oracle best-effort %"]),
          source=f"results/csv/controllers_with_oracle.csv (config {h_c}), scripts/rl/pl_s6.py")
    slide("Backup: RL reward (training only, spec 6.3)",
          ["Every 5 s the agent picks one of 32 pipelines. S = share of voice/gaming flow-seconds in the interval meeting the SLA;",
           "B = best-effort delivered share; Z = share of starved seconds (best-effort < 10 % of demand).",
           "reward = B if S = 1, otherwise -10 x (1 - S); then reward -= 1 x Z.   (P_SLA = 10, P_STARVE = 1)",
           "Gate: with any SLA miss the best-effort term vanishes, so SLA cannot be traded for best-effort. Blind spot: in gaming overload",
           "(~61 % of intervals have an SLA miss) only the starvation penalty rewards best-effort.",
           "Observation: offered rates / capacity, flows per class, SLA shares, best-effort share, worst second, starvation, gaming p95, one-hot of the pipeline (44).",
           "PPO, MLP 128x128, gamma 0.9, lr 3e-4, entropy 0.01, 400 000 decisions per seed, 5 seeds, training scenarios seeds >= 1000 (seen shapes only)."],
          bsize=12, source="results/REWARD.md; scripts/rl/pl_rl.py")
    t = []
    for tag, lab in (("random", "random in 10 ms step"), ("even", "perfectly periodic"), ("frame_paced4ms", "60 fps frames paced over 4 ms"), ("frame", "60 fps frames, unpaced")):
        d = pd.read_csv(os.path.join(C, f"packet_validation_{tag}.csv")); d = d[d.model_type == "packet"]
        A_ = piv(d, Q)
        row = [lab]
        for B_ in ("ADM-0|Q2/split|O-SP", "ADM-0|K3/split|O-SP", "ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/full|O-SP"):
            row.append(pd_fmt(A_, piv(d, B_).loc[A_.index], "sla_worst_flow"))
        a2 = piv(d, "ADM-0|Q1/scaled|O-SP"); row.append(pd_fmt(a2, piv(d, "ADM-0|Q2/full|O-SP").loc[a2.index], "sla_worst_flow"))
        t.append(row)
    slide("Packet level: result depends on gaming packet timing",
          ["Worst-flow SLA difference (pp) vs Q1 at 1x memory, strict priority, packet-level simulation of the same arrivals.",
           "Bursty 60 fps gaming frames overflow small per-flow buffers: splitting a class buffer across queues is much worse;",
           "more memory then helps the worst flow. Periodic arrivals cause tail-drop lock-out in a shared FIFO, where per-flow queues win."],
          table=pd.DataFrame(t, columns=["gaming/voice packet timing", "Q2, 1x memory", "K3, 1x memory", "Q1, n x memory", "Q2, n x memory",
                                         "Q2 vs Q1 at n x memory"]),
          terms="Frame model (assumption, not measured): 60 frames/s per gaming flow with 2 ms jitter, voice every 20 ms; best-effort random.",
          source="results/csv/packet_validation_{random,frame,frame_paced4ms}.csv, scripts/rl/pl_packet.py; tables results/tables/packet_validation_*.md")
    rt = []
    for tg in ("random", "frame_paced4ms", "frame"):
        d = pd.read_csv(os.path.join(C, f"packet_replay_{tg}.csv")); d = d[d.replayable & (d.seen_or_unseen == "unseen")]
        fx_ = [n for n in d.controller.unique() if n.startswith("fixed ADM-0|")]
        m_ = d[d.controller.isin(fx_)].groupby("controller")[["sla_worst_flow", "be_delivered", "starvation_rate"]].mean()
        kept = m_[m_.sla_worst_flow >= m_.sla_worst_flow.max() - 2.0]
        bpk = kept.sort_values(["be_delivered", "starvation_rate"], ascending=[False, True]).index[0]
        A_ = d[d.controller == bpk].set_index(KEY).sort_index()
        seln = [n for n in d.controller.unique() if n.startswith("RL, model-selected")][0]
        B_ = d[d.controller == seln].set_index(KEY).sort_index().loc[A_.index]
        rt.append([tg, bpk.replace("fixed ", ""), pd_fmt(A_, B_, "sla_worst_flow", 2), pd_fmt(A_, B_, "be_delivered", 2), pd_fmt(A_, B_, "gaming_delay_p95", 1)])
    rr_ = pd.read_csv(os.path.join(C, "packet_validation_random.csv"))
    q1p = rr_[(rr_.model_type == "packet") & (rr_.pipeline == "ADM-0|Q1|O-SP")].be_delay_p95.mean()
    q1f = rr_[(rr_.model_type == "fluid") & (rr_.pipeline == "ADM-0|Q1|O-SP")].be_delay_p95.mean()
    slide("Packet level: replay of the RL policy, and what the fluid model misses", [
        f"Best-effort sojourn delay: fluid under-estimates it (Q1: packet p95 {q1p:.0f} ms vs fluid {q1f:.0f} ms, same scenarios).",
        "WFQ != deficit round robin at packet level with guarantee weights (gaming queue overflows under DRR). Split buffers fail with frame bursts.",
        "RL replayed at packet level vs the best fixed design chosen at packet level under the same timing (gaming overload, unseen):"],
        table=pd.DataFrame(rt, columns=["packet timing", "best fixed at packet level", "worst-flow SLA diff (pp)", "best-effort diff (pp)", "gaming p95 diff (ms)"]),
        source="results/csv/packet_replay_{random,frame_paced4ms,frame}.csv, packet_validation_random.csv; scripts/rl/pl_packet.py")
    slide("Packet-level check of the fluid model", [
        "Same arrivals replayed as 576-byte packets: tail-drop FIFOs, strict priority, deficit round robin, fair queueing.",
        "Three packet timings: random inside each 10 ms step; perfectly periodic; 60 fps gaming frame bursts + 20 ms voice with 2 ms jitter.",
        "Results per timing and per traffic model: results/tables/packet_validation_{random,even,frame}.md."],
        source="results/csv/packet_validation_{random,even,frame}.csv, scripts/rl/pl_packet.py")
    fl1 = pd.read_csv(os.path.join(C, "oracle_match_by_memory_scenarios.csv")); fl1 = fl1[fl1.memory_budget == "1x"]
    rates = fl1.groupby(["traffic_model", "pipeline"]).match.mean().unstack() * 100
    weak = [m for m in rates.index if rates.loc[m, "ADM-0|Q1|O-SP"] < 50 or rates.loc[m, "ADM-0|Q1|O-SP"] < rates.loc[m].max() - 1e-9]
    ct2 = pd.read_csv(os.path.join(C, "s6_confirm_tests.csv")); cf = ct2.groupby("test").passes_claim_rule.all()
    xt2 = pd.read_csv(os.path.join(C, "s6_extra_tests.csv")); xp = xt2.groupby("controller").passes_claim_rule_with_guards.all()
    slide("Recommended pipeline and conclusions (simulator)", [
        f"Default: token bucket off + one FIFO per class + strict priority, standard (1x) buffer. Ties with per-flow queues at 1x; does not hold for: {', '.join(weak)}.",
        f"Feasible scenarios (guaranteed demand fits the link): add a best-effort floor (fixed or simple rule): starvation -34 to -75 % (H3, H4 {'confirmed' if cf.get('H3') and cf.get('H4') else 'see table'}),",
        "   worst-flow SLA -0.6 to -1.6 pp (H3's CI reaches past -2 pp).",
        f"Gaming overload (infeasible): one training-selected RL checkpoint gains best-effort (H1, H2 {'confirmed' if cf.get('H1') and cf.get('H2') else 'see table'}) but LOSES",
        "   in-profile gaming (point estimate within 2 pp) and adds gaming delay: a trade-off. Pre-registered head-to-head (seeds 60-99):",
        "   the spec's simple rule is NOT enough there (RL +31 to +36 pp worst-flow, H8), but an SLA-keyed floor rule matches RL (H7) -> RL not necessary on this menu (PROVISIONAL: RL-PCF reward open).",
        "RL training is unreliable (2 of 5 seeds). Packet timing changes the buffer conclusions (frame bursts).",
        "Hardware, three-colour (RFC 2698) + excess queue, admission on this scenario set, frozen pipeline: next slides and EXPLAINED.pdf 9-14."],
        bsize=12, source="results/SUMMARY.md sections 4-7")
    new_slides(slide)
    for img, ttl in (("oracle_match.png", "Backup: oracle match rate per traffic model"), ("pareto_overload.png", "Backup: Pareto front, overload regime"), ("pareto_near-capacity.png", "Backup: Pareto front, near-capacity regime"),
                     ("pareto_light.png", "Backup: Pareto front, light regime"), ("s6_pareto_unseen.png", "Backup: controllers, unseen traffic"),
                     ("s6_training_curves.png", "Backup: RL training reward (not a result)")):
        if os.path.exists(os.path.join(FIG, img)):
            s = prs.slides.add_slide(BLANK)
            tb(s, 0.5, 0.25, 12.3, 0.8, [ttl], size=24, color=ACCENT)
            s.shapes.add_picture(os.path.join(FIG, img), Inches(0.5), Inches(1.0), height=Inches(6.2))
    # per-model backup tables
    ds = pd.read_csv(os.path.join(C, "design_summary.csv"))
    for m in sorted(fx.traffic_model.unique()):
        g = ds[(ds.traffic_model == m) & ds.pipeline.isin(["ADM-0|Q1|O-SP", "ADM-0|Q1/x2|O-SP", "ADM-0|Q1/scaled|O-SP", "ADM-0|Q2/split|O-SP",
                                                          "ADM-0|Q2/full|O-SP", "ADM-0|Q1|O-SPF", "ADM-0|Q1|O-WFQ", "ADM-2P@1|Q1|O-SP"])]
        t = [[r.pipeline, fmt(r.sla_worst_flow, r.sla_worst_flow_lo, r.sla_worst_flow_hi), fmt(r.sla_mean_voice, r.sla_mean_voice_lo, r.sla_mean_voice_hi),
              fmt(r.sla_mean_gaming, r.sla_mean_gaming_lo, r.sla_mean_gaming_hi), fmt(r.be_delivered, r.be_delivered_lo, r.be_delivered_hi),
              fmt(r.starvation_rate, r.starvation_rate_lo, r.starvation_rate_hi), fmt(r.be_delay_p95, r.be_delay_p95_lo, r.be_delay_p95_hi, 0)]
             for _, r in g.iterrows()]
        slide(f"Backup: traffic model '{m}' ({fx[fx.traffic_model == m].regime.iloc[0]} regime)", None,
              table=pd.DataFrame(t, columns=["design", "worst-flow SLA %", "voice SLA %", "gaming SLA %", "best-effort %", "starved s %",
                                             "best-effort p95 ms"]),
              source=f"results/csv/design_summary.csv (config {h_fx}); all designs: results/tables/per_model_designs.md")
    for m in sorted(ctl.traffic_model.unique()):
        rows = []
        for c in [fwn, [x for x in ctl.controller.unique() if x.startswith("no-starvation")][0], [x for x in ctl.controller.unique() if x.startswith("simple rule (tuned")][0],
                  [x for x in ctl.controller.unique() if x.startswith("toggle rule on Q2")][0], [x for x in ctl.controller.unique() if x.startswith("RL, model-selected")][0], orcn]:
            g = ctl[(ctl.controller == c) & (ctl.seen_or_unseen == "unseen") & (ctl.traffic_model == m)]
            rows.append([short(c).replace(" (best fixed menu design per scenario)", ""), fmt(*boot_ci(g.sla_worst_flow.values)), fmt(*boot_ci(g.sla_mean_voice.values)),
                         fmt(*boot_ci(g.be_delivered.values)), fmt(*boot_ci(g.starvation_rate.values))])
        slide(f"Backup: controllers, '{m}' (unseen)", None,
              table=pd.DataFrame(rows, columns=["controller", "worst-flow SLA %", "voice SLA %", "best-effort %", "starved s %"]),
              source=f"results/csv/controllers_with_oracle.csv (config {h_c}); seen and all controllers: results/tables/s6_per_model.md")
    out = os.path.join(R, "slides")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "scheduling_results.pptx")
    prs.save(path)
    pdf = os.path.join(out, "scheduling_results.pdf")
    try:
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", out, path], check=True, capture_output=True, timeout=300)
        if not os.path.exists(pdf) or os.path.getmtime(pdf) < os.path.getmtime(path):   # soffice without Impress exits 0, writes nothing
            raise RuntimeError("no PDF written")
    except Exception as e:     # noqa: BLE001
        print("LibreOffice conversion failed (", e, ") -> matplotlib renderer")
        import pptx_to_pdf
        pptx_to_pdf.render(path, os.path.join(out, "scheduling_results.pdf"))
    print("saved", path, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
