#!/usr/bin/env python3
"""build_report_docx.py — complete Section 3 (Results) + Section 4 (Discussion)
of 'RL report.docx'. Per-scenario analysis is hand-written from the measured
results (not templated). 3-figure rows are borderless 1x3 tables of inline
bordered charts; section dividers, captions, paragraphs, subheadings and the
per-scenario table replicate S1's styling. S1 throughput (page 7) is untouched.
"""
from copy import deepcopy
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

DOC = "report/RL report.docx"
FIGDIR = "figures_scenarios"
NOTE_TEXT = ("Note that aggregate goodput is consistently slightly below the configured N3 link rate, this is "
             "expected, since goodput measures only delivered application-layer bytes and excludes protocol and "
             "scheduling overhead.")

d = Document(DOC)
body = d.element.body

def find_p(pred):
    for ch in body.findall(qn('w:p')):
        if pred(''.join(t.text or '' for t in ch.iter(qn('w:t')))):
            return ch
    return None

# ---- templates ----
TPL_CAPTION = deepcopy(find_p(lambda t: t.strip().startswith("Fig 2: Plot")))
TPL_PARA    = deepcopy(find_p(lambda t: t.strip().startswith("As can be seen in Figure 2")))
TPL_SUB     = deepcopy(find_p(lambda t: t.strip() == "Throughput:"))
TPL_DIV = None
for ch in body.findall(qn('w:p')):
    for rect in ch.iter('{urn:schemas-microsoft-com:vml}rect'):
        if rect.get('{urn:schemas-microsoft-com:office:office}hr') == 't' and (rect.get('fillcolor') or '').upper() == '#A0A0A0':
            TPL_DIV = deepcopy(ch); break
    if TPL_DIV is not None:
        break
TPL_TABLE = deepcopy(d.tables[2]._tbl)

_id = [6000]
def nid():
    _id[0] += 1; return str(_id[0])

def _set_text(p_el, text):
    runs = p_el.findall(qn('w:r')); done = False
    for r in runs:
        for br in r.findall(qn('w:br')) + r.findall(qn('w:cr')):
            r.remove(br)
        ts = r.findall(qn('w:t'))
        if ts and not done:
            ts[0].text = text; ts[0].set(qn('xml:space'), 'preserve')
            for x in ts[1:]:
                r.remove(x)
            done = True
        else:
            for x in r.findall(qn('w:t')):
                r.remove(x)
    return p_el

def caption(text):
    el = deepcopy(TPL_CAPTION)
    for t in el.findall('.//'+qn('w:t')):
        if 'Fig' in (t.text or ''):
            t.text = t.text[:t.text.index('Fig')] + text; t.set(qn('xml:space'), 'preserve'); return el
    return _set_text(el, text)

def para(text): return _set_text(deepcopy(TPL_PARA), text)
def note():     return _set_text(deepcopy(TPL_PARA), NOTE_TEXT)
def sub(text):  return _set_text(deepcopy(TPL_SUB), text)
def empty():    return OxmlElement('w:p')
def divider():  return deepcopy(TPL_DIV)

def disc_item(bold, rest):
    """Body paragraph with a bold lead phrase + regular continuation (Goals style)."""
    el = deepcopy(TPL_PARA)
    base = el.findall(qn('w:r'))[0]
    boldr = deepcopy(base)
    _set_text(el, rest)
    rPr = boldr.find(qn('w:rPr'))
    if rPr is None:
        rPr = OxmlElement('w:rPr'); boldr.insert(0, rPr)
    if rPr.find(qn('w:b')) is None:
        rPr.append(OxmlElement('w:b'))
    for x in boldr.findall(qn('w:t')) + boldr.findall(qn('w:br')):
        boldr.remove(x)
    tt = OxmlElement('w:t'); tt.text = bold + " "; tt.set(qn('xml:space'), 'preserve'); boldr.append(tt)
    base.addprevious(boldr)
    return el

def _border(p_el):
    spPr = p_el.find('.//'+qn('pic:spPr'))
    ln = OxmlElement('a:ln'); ln.set('w', '25400')
    sf = OxmlElement('a:solidFill'); clr = OxmlElement('a:srgbClr'); clr.set('val', '000000')
    sf.append(clr); ln.append(sf); spPr.append(ln)
    for dp in p_el.findall('.//'+qn('wp:docPr')):
        dp.set('id', nid())

def figrow(scn, metric):
    t = d.add_table(rows=1, cols=3)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = t._tbl.tblPr
    bd = OxmlElement('w:tblBorders')
    for e in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        x = OxmlElement(f'w:{e}'); x.set(qn('w:val'), 'none'); bd.append(x)
    tblPr.append(bd)
    mar = OxmlElement('w:tblCellMar')
    for s in ('top', 'bottom', 'start', 'end', 'left', 'right'):
        x = OxmlElement(f'w:{s}'); x.set(qn('w:w'), '40'); x.set(qn('w:type'), 'dxa'); mar.append(x)
    tblPr.append(mar)
    for ci, cls in enumerate(('gaming', 'voice', 'be')):
        cell = t.rows[0].cells[ci]
        p = cell.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(); r.add_picture(f"{FIGDIR}/s{scn}_{cls}_{metric}.png", width=Inches(2.05))
        _border(p._p)
    el = t._tbl; body.remove(el); return el

def sla_fig(scn):
    p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(); r.add_picture(f"{FIGDIR}/s{scn}_sla.png", width=Inches(3.3))
    _border(p._p)
    el = p._p; body.remove(el); return el

def table_el(vals):
    tbl = deepcopy(TPL_TABLE)
    tblPr = tbl.find(qn('w:tblPr'))
    if tblPr is not None:
        fp = tblPr.find(qn('w:tblpPr'))
        if fp is not None:
            tblPr.remove(fp)
    cells = tbl.findall(qn('w:tr'))[1].findall(qn('w:tc'))
    for tc, v in zip(cells, vals):
        ts = tc.findall('.//'+qn('w:t'))
        if ts:
            ts[0].text = str(v); ts[0].set(qn('xml:space'), 'preserve')
            for x in ts[1:]:
                x.text = ''
    return tbl

def cap(metric, n, sc):
    kind = {"thr": "throughput", "delay": "delay", "loss": "packet loss"}[metric]
    return f"Fig {n}: Plot of the {kind} values in scenario {sc}."

def insert_after(ref, els):
    cur = ref
    for el in els:
        cur.addnext(el); cur = el

TVALS = {
    2: ("5", "2", "2", "1", "2x0.12= 0.24 Mbps", "2x12 = 24 Mbps", "1x20 = 20 Mbps", "~44 Mbps", "26 Mbps"),
    3: ("5", "1", "2", "2", "1x0.12= 0.12 Mbps", "2x12 = 24 Mbps", "2x20 = 40 Mbps", "~64 Mbps", "18 Mbps"),
    4: ("6", "1", "2", "3", "1x0.12= 0.12 Mbps", "2x12 = 24 Mbps", "3x20 = 60 Mbps", "~84 Mbps", "20 Mbps"),
    5: ("7", "1", "3", "3", "1x0.12= 0.12 Mbps", "3x12 = 36 Mbps", "3x20 = 60 Mbps", "~96 Mbps", "22 Mbps"),
    6: ("6", "1", "1", "4", "1x0.12= 0.12 Mbps", "1x12 = 12 Mbps", "4x20 = 80 Mbps", "~92 Mbps", "13 Mbps"),
    7: ("30", "10", "10", "10", "10x0.12= 1.20 Mbps", "10x2 = 20 Mbps", "10x3 = 30 Mbps", "~51 Mbps", "20 Mbps"),
}

# ===================== HAND-WRITTEN PER-SCENARIO ANALYSIS =====================
TXT = {
 1: {
  "delay": ("Delay tells the same story from the latency side. RL keeps the gaming flow at 24 ms, comfortably inside "
            "its 50 ms budget, while carrying nine times the traffic of either baseline. Static looks fast at 6 ms only "
            "because almost nothing is getting through, and the heuristic bloats to 73 ms — past the budget — as its "
            "half-throttled queue fills. Voice tracks gaming under each policy (24 ms for RL), and best-effort takes the "
            "residual queuing delay, which is acceptable as it carries no latency guarantee."),
  "loss":  ("The loss figures show where the throughput goes. RL loses only 11% of the gaming packets, against 82% "
            "under static and 72% under the heuristic — the protected flow is actually being delivered, not merely "
            "admitted. The cost is pushed onto best-effort, whose loss rises to 94% as the agent drops its excess at the "
            "per-flow shaper; this is by design, since best-effort has no delivery guarantee and exists to be squeezed "
            "when the guaranteed flows need the capacity."),
  "sla":   ("Collapsing throughput into the convex SLA score makes the gap stark: RL scores -0.01, essentially meeting "
            "the guarantee, while static and the heuristic sit deep in violation at -0.93 and -0.69. Because the score "
            "is +1 only when the GBR is fully served and decays sharply once it is missed, RL's near-zero value "
            "confirms it recovers almost the entire guarantee in this low-contention regime, where neither baseline "
            "comes close."),
 },
 2: {
  "thr":   ("Scenario 2 introduces a second gaming flow, so 20 Mbps of guaranteed demand now competes for a 26 Mbps "
            "link. RL lifts each gaming flow to 5.4 Mbps — 54% of the 10 Mbps guarantee, and the best of the three — "
            "versus 3.0 Mbps under static and just 0.3 Mbps under the heuristic. The heuristic is instructive here: its "
            "fixed ladder under-throttles best-effort, leaving it at 17.7 Mbps, which starves the gaming flows worse "
            "than doing nothing at all. RL instead drives best-effort down to 0.2 Mbps and keeps voice above its 64 kbps "
            "target. With two GBR flows sharing the link the full guarantee is out of reach, but RL protects them far "
            "more effectively than either baseline."),
  "delay": ("RL also delivers the lowest latency in this scenario: gaming sits at just 4 ms, deep inside the 50 ms "
            "budget, while the heuristic balloons to 74 ms as its under-throttled queue saturates. Static stays low at "
            "6 ms but, as the throughput plot shows, only by leaving most gaming traffic undelivered. Voice tracks "
            "gaming at 5 ms under RL, and best-effort absorbs the residual delay."),
  "loss":  ("Gaming loss falls to 38% under RL, against 65% for static and 86% for the heuristic, consistent with RL "
            "delivering the most gaming throughput. The heuristic's high loss follows directly from its under-"
            "throttling: best-effort keeps flooding the link, so the gaming packets are the ones dropped. RL pushes that "
            "loss onto best-effort instead (89%), which is the intended trade."),
  "sla":   ("On the convex score RL leads at -0.10, ahead of static (-0.24) and well clear of the heuristic (-0.98). "
            "No policy reaches +1, because the two gaming flows cannot both be fully served on this link, but RL's score "
            "is closest to the boundary — it comes nearest to honouring both guarantees at once."),
 },
 3: {
  "thr":   ("Scenario 3 is the first infeasible case: two gaming flows demand 20 Mbps of guaranteed rate from an 18 Mbps "
            "link, so no policy can serve the full GBR. Within that hard limit RL still delivers 3.0 Mbps per gaming "
            "flow — about ten times the static (0.3 Mbps) and heuristic (0.4 Mbps) results — by throttling the two "
            "best-effort floods to 0.2 Mbps, and it keeps voice at 0.07 Mbps above its 64 kbps floor. The point is not "
            "that RL meets the guarantee here (it cannot) but that it extracts far more of it from an over-committed "
            "link than either baseline."),
  "delay": ("Despite carrying far more guaranteed traffic, RL holds gaming delay to 25 ms, inside the 50 ms budget, "
            "while the heuristic runs at 69 ms, beyond it. Static's 15 ms is again a by-product of near-zero delivery "
            "rather than good scheduling. Voice mirrors gaming at 26 ms under RL, and best-effort takes the queuing "
            "penalty."),
  "loss":  ("Gaming loss under RL is 52% — high in absolute terms, but far below the 86% suffered under both baselines, "
            "and the difference is exactly the throughput RL recovers. Because the link genuinely cannot carry all the "
            "guaranteed demand, some gaming loss is unavoidable; RL minimises it by clearing best-effort (whose loss "
            "rises to 91%) rather than letting it compete."),
  "sla":   ("The convex score places RL at -0.25, far above static (-0.98) and the heuristic (-0.95), both near total "
            "violation. RL cannot reach +1 on an infeasible link, but its score shows it delivers a substantial "
            "fraction of the guarantee where the baselines deliver essentially none."),
 },
 4: {
  "thr":   ("Scenario 4 keeps the two gaming flows but adds a third best-effort flood (84 Mbps offered into 20 Mbps), "
            "and the guaranteed demand again equals the link, leaving no headroom for the full GBR. RL still delivers "
            "2.3 Mbps per gaming flow against 0.2–0.4 Mbps for the baselines, throttling the three best-effort flows to "
            "a combined 0.5 Mbps. Voice is now squeezed for every policy as the contention grows. As in Scenario 3, RL "
            "extracts the most guaranteed throughput available, but the link cannot supply the full guarantee."),
  "delay": ("RL keeps gaming at 27 ms, within budget, while the heuristic sits at 61 ms, past it. Static's 2 ms again "
            "reflects an almost-empty pipe rather than protection. Best-effort, throttled hard, sees very low delay "
            "because little of it is admitted."),
  "loss":  ("Gaming loss is 57% under RL versus 86% for both baselines. The heavier best-effort flood makes the link "
            "more contended than in Scenario 3, so absolute loss rises for everyone, but RL still loses far fewer "
            "guaranteed packets by shifting the drops onto best-effort (89%)."),
  "sla":   ("RL scores -0.33 on the convex metric, comfortably above static (-0.99) and the heuristic (-0.96). The "
            "score is more negative than in the lighter scenarios because the link is more heavily over-committed, but "
            "RL remains the only policy that registers meaningful protection."),
 },
 5: {
  "thr":   ("Scenario 5 is the most over-committed of the GBR-heavy cases: three gaming flows demand 30 Mbps from a "
            "22 Mbps link — 136% of capacity. Full protection is impossible, and it shows: RL delivers 0.9 Mbps per "
            "gaming flow, the baselines only 0.2 Mbps. RL is still roughly five times better, throttling best-effort to "
            "0.9 Mbps to get there, but with guaranteed demand so far above the link even the learned policy can recover "
            "only a small fraction of the GBR."),
  "delay": ("RL holds gaming delay to 35 ms, the lowest of the three and within the 50 ms budget, while the heuristic "
            "reaches 70 ms. Static is also elevated here (41 ms) because the link is saturated regardless of policy. "
            "That RL keeps both the highest throughput and the lowest delay under such extreme GBR contention is "
            "notable."),
  "loss":  ("Gaming loss is 75% under RL against 91% for both baselines. With demand far above capacity these are all "
            "high, but RL's lower figure is the same throughput advantage seen in the previous plot; best-effort absorbs "
            "the difference at 83% loss."),
  "sla":   ("Here the convex score begins to saturate: static and the heuristic both bottom out at the -1.00 floor, "
            "while RL is still distinguishable at -0.71. The score cannot reward an unservable guarantee, but the gap "
            "shows RL alone delivers enough gaming throughput to register above the floor."),
 },
 6: {
  "thr":   ("Scenario 6 pairs a single gaming flow with the heaviest best-effort flood in the study — four flows "
            "offering 80 Mbps into the tightest 13 Mbps link. The guarantee is nominally feasible (10 Mbps < 13 Mbps), "
            "but the sheer volume of best-effort makes it hard to clear: RL recovers 3.3 Mbps of gaming, roughly six "
            "times the baselines' 0.5–0.6 Mbps, by throttling the four flows to a combined 0.1 Mbps. This is the case "
            "where RL's single lever is most strained — even fully throttling best-effort leaves gaming short of its "
            "guarantee, which motivates the richer actions discussed in Section 4 — yet it still protects the flow far "
            "better than either baseline. Voice is squeezed for every policy at this contention."),
  "delay": ("Gaming delay under RL is 28 ms, within the 50 ms budget. The heuristic's delay is lower at 5 ms, but only "
            "because it barely delivers the gaming flow (0.5 Mbps), so its queue stays short by default. Static, which "
            "also fails to protect gaming, sits at 34 ms. RL is the only policy combining a within-budget delay with "
            "substantial delivered throughput."),
  "loss":  ("Gaming loss falls to 47% under RL versus roughly 80% for both baselines, again tracking the throughput "
            "recovery. Best-effort loss is the highest in the study (94%), reflecting how aggressively RL must throttle "
            "four simultaneous floods to free room for the single guaranteed flow."),
  "sla":   ("RL scores -0.21 on the convex metric, far above static (-0.87) and the heuristic (-0.88). Because the "
            "guarantee is feasible in principle, RL's score is closer to the boundary than in the infeasible scenarios, "
            "but the extreme best-effort pressure keeps it from reaching +1 with a throttle-only action."),
 },
 7: {
  "thr":   ("Scenario 7 stresses the system with thirty flows — ten of each class — sharing the 20 Mbps link. At this "
            "fan-out every policy collapses: RL delivers 0.14 Mbps per gaming flow and the baselines 0.06 Mbps, so RL "
            "is still more than twice as good, but all are around 1% of the guarantee. With aggregate demand several "
            "times the link capacity, throttling best-effort cannot create enough room — the problem here is one of "
            "admission, not shaping, which is why this scenario chiefly motivates the future extensions in Section 4."),
  "delay": ("Even here RL makes a visible difference to latency: gaming delay is 47 ms under RL versus 73 ms under both "
            "baselines, a consequence of RL clearing some of the best-effort backlog that otherwise bloats the shared "
            "queue. It is the one dimension on which RL still clearly helps at this extreme load, though with throughput "
            "so low the practical benefit is limited."),
  "loss":  ("Gaming loss is 74% under RL against 84% for the baselines. The improvement is real but modest — with "
            "thirty flows contending for the link, the great majority of every flow's packets are dropped regardless of "
            "policy."),
  "sla":   ("The convex SLA score, which is +1 when the guarantee is met and decays to a floor of -1 as the shortfall "
            "grows, saturates completely in this scenario: gaming throughput is so far below the 10 Mbps guarantee for "
            "every policy that all three score -1.00, and the metric can no longer tell them apart. The underlying "
            "throughput still favours RL (0.14 Mbps versus 0.06 Mbps), but the honest conclusion is that at this level "
            "of oversubscription no policy — learned or otherwise — can protect the GBR by shaping alone."),
 },
}

# ===================== DISCUSSION & FUTURE EXTENSIONS =====================
DISC_INTRO = ("Across the seven scenarios a consistent picture emerges. Acting on a single lever — the best-effort MBR "
              "— the reinforcement-learning PCF protects the guaranteed flows far better than both a do-nothing static "
              "policy and a fixed heuristic, recovering most of the gaming guarantee wherever the link can physically "
              "serve it (Scenario 1) and degrading gracefully where it cannot (Scenarios 3–5 and 7). Two limits recur. "
              "First, where guaranteed demand exceeds the link the guarantee is simply unservable and the convex score "
              "saturates for every policy. Second, even where it is feasible, a single uniform throttle cannot always "
              "clear enough room when many best-effort flows compete (Scenario 6). Both point in the same direction: "
              "give the agent more to work with. Several extensions follow naturally.")
DISC_ITEMS = [
 ("Expanding the action space.",
  "The agent currently emits one scalar — a single reduction applied uniformly to all best-effort traffic. A richer "
  "action space would let it set per-flow and per-slice MBRs independently, tune scheduler priorities and weights, "
  "adjust the GBR allocation itself, and combine several of these at once, turning a single lever into a full "
  "resource-allocation policy. This is the most direct way to address the cases where one uniform throttle was not "
  "enough."),
 ("Admission and congestion control under extreme load.",
  "In Scenario 7 the link is oversubscribed several times over, so shaping best-effort cannot create room and every "
  "policy collapses. Allowing the agent to admit, defer, or temporarily block flows would let it protect a subset of "
  "guarantees rather than failing them all — turning an unservable problem into a feasible one."),
 ("Richer observations, including post-shaper telemetry.",
  "The agent observes per-flow throughput and loss measured before the bottleneck. Feeding it delivered (post-shaper) "
  "rates, queue occupancy, one-way delay, and short-horizon demand trends would remove blind spots and let it react to "
  "latency and actual served rate, not just offered rate."),
 ("A delay-aware reward.",
  "The present reward is driven by throughput and loss. Folding the packet-delay budget directly into the reward would "
  "let the agent trade rate for latency explicitly in the scenarios where delay, rather than throughput, is the binding "
  "SLA constraint."),
 ("Fairness across multiple guaranteed flows.",
  "Where several gaming flows compete (Scenarios 2–5) the agent protects them in aggregate but cannot fully serve each. "
  "A max-min-fair objective, combined with the per-flow actions above, would let it balance the guarantees rather than "
  "optimise their sum."),
 ("Scaling and sim-to-real validation.",
  "Finally, evaluating across multiple cells, user mobility, real radios, and additional slices — and hardening the "
  "simulation-to-reality transfer used to train the agent — would test the policy well beyond the single-bottleneck "
  "emulated environment studied here."),
]

# ===================== BUILD: complete S1 =====================
sh = find_p(lambda t: t.strip() == "Delay:")
insert_after(sh, [figrow(1, "delay"), caption(cap("delay", 3, 1)), para(TXT[1]["delay"])])
for ph in (find_p(lambda t: t.strip().startswith("[3 figures")), find_p(lambda t: t.strip() == "Some text in relation to SLA")):
    if ph is not None: ph.getparent().remove(ph)
sh = find_p(lambda t: t.strip() == "Loss:")
insert_after(sh, [figrow(1, "loss"), caption(cap("loss", 4, 1)), para(TXT[1]["loss"])])
for ph in (find_p(lambda t: t.strip().startswith("[3 figures")), find_p(lambda t: t.strip() == "Some text")):
    if ph is not None: ph.getparent().remove(ph)
sh = find_p(lambda t: t.strip() == "SLA Scoring Function:")
insert_after(sh, [sla_fig(1), caption("Fig 5: SLA scoring function for scenario 1."), para(TXT[1]["sla"])])
ph = find_p(lambda t: t.strip().startswith("[just one central figure"))
if ph is not None: ph.getparent().remove(ph)

# ===================== BUILD: S2-S7 =====================
fign = 5
for sc in range(2, 8):
    head = find_p(lambda t, s=sc: t.strip().startswith(f"3.{s} Scenario {s}"))
    b = [table_el(TVALS[sc]), empty(), sub("Throughput:")]
    fign += 1; b += [figrow(sc, "thr"), caption(cap("thr", fign, sc)), para(TXT[sc]["thr"]), note()]
    b += [divider(), sub("Delay:")]
    fign += 1; b += [figrow(sc, "delay"), caption(cap("delay", fign, sc)), para(TXT[sc]["delay"])]
    b += [divider(), sub("Loss:")]
    fign += 1; b += [figrow(sc, "loss"), caption(cap("loss", fign, sc)), para(TXT[sc]["loss"])]
    b += [divider(), sub("SLA Scoring Function:")]
    fign += 1; b += [sla_fig(sc), caption(f"Fig {fign}: SLA scoring function for scenario {sc}."), para(TXT[sc]["sla"]), empty()]
    insert_after(head, b)

# ===================== BUILD: Discussion =====================
dh = find_p(lambda t: "Discussion" in t and "Future" in t)
disc = [para(DISC_INTRO)] + [disc_item(b, r) for b, r in DISC_ITEMS]
insert_after(dh, disc)

d.save(DOC)
print("saved", DOC, "| last figure:", fign)
