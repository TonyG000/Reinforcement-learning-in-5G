#!/usr/bin/env python3
"""
build_rr3_slides.py — the "5G Focus Meeting" deck for the three-queue round-robin work,
in the format of the earlier meeting decks (peach title card, red first word in titles,
numbered grey cards, black table headers, chart + bullets result slides).

Reads figures/rr3/*_light.png, figures/rr3/rr3_summary.json and
sla_compare_rr3/live_weights/live_weights.json.  Writes report/rr3_focus_meeting.pptx.
"""
import json, os, sys
import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
FIG = os.path.join(ROOT, "figures", "rr3")
OUT = os.path.join(ROOT, "report", "rr3_focus_meeting.pptx")
TMP = os.environ.get("SLIDE_TMP", os.path.join(ROOT, "figures", "rr3", "slides"))
DATE = sys.argv[1] if len(sys.argv) > 1 else "16th of September"

S = json.load(open(os.path.join(FIG, "rr3_summary.json")))
LIVE = S.get("fig6_live", {})

RED, BLACK, GREY = RGBColor(0xFF, 0x3B, 0x3B), RGBColor(0x1A, 0x1A, 0x1A), RGBColor(0x59, 0x59, 0x59)
WHITE, PEACH = RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xF6, 0xCB, 0xA6)
CARD, CARD_LINE, RULE = RGBColor(0xF5, 0xF5, 0xF5), RGBColor(0xE3, 0xE3, 0xE3), RGBColor(0xD9, 0xD9, 0xD9)
ORANGE, BLUE = RGBColor(0xE8, 0x84, 0x2B), RGBColor(0x2E, 0x7B, 0xB8)
FONT = "Arial"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ── helpers ──────────────────────────────────────────────────────────────────

def runs(p, parts, size):
    for text, color, bold in parts:
        r = p.add_run()
        r.text = text
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
        r.font.color.rgb = color


def tb(slide, x, y, w, h, text="", size=14, bold=False, color=BLACK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap, tf.vertical_anchor = True, anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    if text:
        runs(p, [(text, color, bold)], size)
    return tf


def bullets(slide, x, y, w, h, items, size=13):
    tf = tb(slide, x, y, w, h)
    for k, it in enumerate(items):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        p.space_after = Pt(5)
        if isinstance(it, tuple):
            runs(p, [("•  ", GREY, False), (it[0], BLACK, True), (it[1], GREY, False)], size)
        else:
            runs(p, [("•  " + it, GREY, False)], size)
    return tf


def title(slide, first, rest):
    tf = tb(slide, 0.8, 0.42, 11.7, 0.9)
    runs(tf.paragraphs[0], [(first + " ", RED, True), (rest, BLACK, True)], 34)
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.8), Inches(1.38), Inches(12.53), Inches(1.38))
    ln.line.color.rgb, ln.line.width = RULE, Pt(1.5)


def rounded(slide, x, y, w, h, fill, line=None, radius=0.1):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = radius
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb, shp.line.width = line, Pt(1)
    shp.shadow.inherit = False
    shp.text_frame.text = ""
    return shp


def circle(slide, x, y, d, color, label, size=18):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    c.fill.solid()
    c.fill.fore_color.rgb = color
    c.line.fill.background()
    c.shadow.inherit = False
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    runs(p, [(label, WHITE, True)], size)


def card_rows(slide, items, colors, y0=1.72, gap=0.17, bottom=7.1):
    n = len(items)
    h = (bottom - y0 - gap * (n - 1)) / n
    for i, (head, desc) in enumerate(items):
        y = y0 + i * (h + gap)
        rounded(slide, 0.7, y, 11.93, h, CARD, CARD_LINE, radius=0.14)
        d = 0.72
        circle(slide, 0.95, y + (h - d) / 2, d, colors[i], str(i + 1))
        tb(slide, 1.9, y + 0.16, 10.4, 0.5, head, 19, True, BLACK)
        tb(slide, 1.9, y + 0.66, 10.4, h - 0.72, desc, 13, False, GREY)


def card_cols(slide, items):
    w, gap, y, h = 3.85, 0.19, 1.72, 5.35
    for i, (head, desc) in enumerate(items):
        x = 0.7 + i * (w + gap)
        rounded(slide, x, y, w, h, CARD, CARD_LINE, radius=0.08)
        circle(slide, x + w / 2 - 0.5, y + 0.35, 1.0, RED, f"0{i + 1}", 20)
        tb(slide, x + 0.2, y + 1.55, w - 0.4, 0.95, head, 18, True, BLACK, PP_ALIGN.CENTER)
        tb(slide, x + 0.3, y + 2.5, w - 0.6, h - 2.7, desc, 13, False, GREY, PP_ALIGN.CENTER)


def borders(cell, color="BFBFBF", w=6350):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        ln = etree.SubElement(tcPr, qn(tag), w=str(w), cap="flat", cmpd="sng", algn="ctr")
        sf = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(sf, qn("a:srgbClr"), val=color)
        etree.SubElement(ln, qn("a:prstDash"), val="solid")


def table(slide, x, y, col_w, rows, header_size=12, body_size=11, row_h=0.38, first_col_left=False, body_left=False):
    n, m = len(rows), len(rows[0])
    shp = slide.shapes.add_table(n, m, Inches(x), Inches(y), Inches(sum(col_w)), Inches(row_h * n))
    tbl = shp._element.graphic.graphicData.tbl
    tblPr = tbl.tblPr
    tblPr.set("bandRow", "0")
    tblPr.set("firstRow", "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is None:
        sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
    sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"          # "No Style, No Grid"
    t = shp.table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        t.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.margin_left = c.margin_right = Inches(0.08)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            borders(c)                                            # borders BEFORE fill: schema order
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor(0, 0, 0) if i == 0 else WHITE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if (i > 0 and (body_left or (first_col_left and j == 0))) else PP_ALIGN.CENTER
            runs(p, [(str(val), WHITE if i == 0 else BLACK, i == 0)], header_size if i == 0 else body_size)
    return shp


def slide_fig(name, crop=None, compose=None):
    """Load a report figure, force its near-white surface to pure white, optionally crop
    (fractions of height) or compose [header fraction + bottom-from fraction]."""
    os.makedirs(TMP, exist_ok=True)
    im = Image.open(os.path.join(FIG, f"{name}_light.png")).convert("RGB")
    arr = np.array(im)
    arr[(arr == [252, 252, 251]).all(-1)] = 255
    im = Image.fromarray(arr)
    W, H = im.size
    if crop:
        im = im.crop((0, int(crop[0] * H), W, int(crop[1] * H)))
    if compose:
        hdr = im.crop((0, 0, W, int(compose[0] * H)))
        bot = im.crop((0, int(compose[1] * H), W, H))
        out = Image.new("RGB", (W, hdr.height + bot.height), (255, 255, 255))
        out.paste(hdr, (0, 0))
        out.paste(bot, (0, hdr.height))
        im = out
    tag = "" if not (crop or compose) else ("_top" if crop else "_bottom")
    path = os.path.join(TMP, f"{name}{tag}.png")
    im.save(path)
    return path, im.size


def picture(slide, path, size, y=1.6, max_h=4.75, w=12.3):
    W, H = size
    h = w * H / W
    if h > max_h:
        h = max_h
        w = h * W / H
    x = (13.333 - w) / 2
    slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
    return y + h


def f(x, d=1):
    return "—" if x is None or x != x else f"{x:.{d}f}"


# ── data pulled from the summary ─────────────────────────────────────────────

fig1 = S.get("fig1_across", {})
g = lambda key, rho, m: (fig1.get(key, {}).get(m, {}).get(rho) or {}).get("measured")
within = S.get("fig3_within", {})
lf = lambda key, m, flow="Light flow, 4 Mbps": ((within.get(key, {}).get(m) or {}).get(flow) or {}).get("measured")
rm = S.get("fig4_model", {})
w2 = S.get("fig2_weights", {})
sock = S.get("fig5_socket", {})
tests = S.get("tests", {})
n_pass = sum(t["passed"] for t in tests.values())
n_all = sum(t["passed"] + t["failed"] for t in tests.values())
live_gaps = ([abs(LIVE["measured"][c][ph] - LIVE["model"][ph][c]) / LIVE["model"][ph][c]
              for c in ("gaming", "nongbr") for ph in ("before", "after")] if LIVE else [float("nan")])


# ── slides ───────────────────────────────────────────────────────────────────

def title_slide(main, sub=None, date=None):
    s = prs.slides.add_slide(BLANK)
    rounded(s, 0.85, 0.95, 11.63, 5.6, PEACH, RGBColor(0xE6, 0xE6, 0xE6), radius=0.09)
    tf = tb(s, 1.5, 2.45, 10.3, 1.0, align=PP_ALIGN.CENTER)
    if main == "5G Focus Meeting":
        runs(tf.paragraphs[0], [("5G ", RED, True), ("Focus Meeting", BLACK, True)], 48)
    else:
        runs(tf.paragraphs[0], [(main, BLACK, True)], 48)
    if sub:
        tb(s, 1.5, 4.15, 10.3, 0.5, sub, 20, True, BLACK, PP_ALIGN.CENTER)
    if date:
        tb(s, 1.5, 4.6, 10.3, 0.5, date, 20, True, BLACK, PP_ALIGN.CENTER)
    return s


# 1 title
title_slide("5G Focus Meeting", "Ali Elaswad & Tony Gerges", DATE)

# 2 last meeting tasks
s = prs.slides.add_slide(BLANK)
title(s, "Last Meeting", "Tasks")
card_cols(s, [
    ("Queue Model in the Simulator",
     "The testbed has a real queue on the N3 link; the simulator trained the agent with none. Build one and validate it on hardware."),
    ("Re-measure the Testbed",
     "Three load points (ρ = 1.0, 1.2, 1.4) on the current setup, so simulator and testbed are compared under the same conditions."),
    ("Fairer Scheduling",
     "Separate queues for voice, gaming and best-effort, served round robin across classes and within each class, in both simulator and testbed."),
])

# 3 what we did
s = prs.slides.add_slide(BLANK)
title(s, "What We", "Did")
card_rows(s, [
    ("Three queues, two round robins",
     "Voice, gaming and best-effort each get their own queue on the UPF's N3 link. The link is shared in turns across "
     "classes, proportional to a weight per class, and inside each class in turns across its flows. Built identically as a "
     "fluid model in the simulator and as a Linux tc tree on the UPF."),
    ("Validated the simulator against the hardware",
     f"{n_pass} analytic tests with hand-derived expected values. Six testbed experiments, 27 runs, every run checked for "
     f"link enforcement, tc verification and zero hidden drops. The model lands within {f(rm.get('thr_mbps', {}).get('rmse', {}).get('gaming'), 1)} Mbps, "
     f"{f(rm.get('loss_frac', {}).get('rmse', {}).get('gaming'), 0)} loss points and {f(rm.get('delay_ms', {}).get('rmse', {}).get('gaming'), 0)} ms of the testbed for gaming."),
    ("Found and removed a hidden bottleneck",
     "The UPF sends everything through one UDP socket with a 208 KB send buffer, which dropped packets before they reached any "
     "queue. Raised to 8 MB on the host; per-flow isolation is now real and every run records hidden drops."),
], [RED, ORANGE, BLUE])

# 4 queue design
s = prs.slides.add_slide(BLANK)
title(s, "Queue", "Design")
table(s, 0.7, 1.72, [1.9, 3.0, 3.0], [
    ["", "Before: strict priority, 2 queues", "Now: round robin, 3 queues"],
    ["Queues", "voice + gaming share one; best-effort", "voice, gaming, best-effort"],
    ["Spare capacity", "best-effort takes it first (priority)", "shared in turns, in proportion to weight"],
    ["Inside a class", "one shared line, tail drop", "one line per flow, served in turns"],
    ["Voice delay", "inherits gaming's queue", "its own queue"],
    ["Lever for the agent", "best-effort rate ceiling only", "+ per-class weights, changeable live"],
], row_h=0.62, first_col_left=True)
tb(s, 9.05, 1.72, 3.6, 0.4, "On the UPF (Linux tc)", 13, True, BLACK)
tf = tb(s, 9.05, 2.1, 3.7, 3.2)
for k, line in enumerate(["htb 1:  root, rate = link",
                          " drr 2:  voice | gaming | be",
                          "         quantum ~ weight",
                          "  drr 21/22/23:  one per UE",
                          "   pfifo per flow",
                          "classify: inner UE IP",
                          "          at GTP-U offset 60"]):
    p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
    r = p.add_run()
    r.text = line
    r.font.size, r.font.name, r.font.color.rgb = Pt(11), "Courier New", BLACK
bullets(s, 0.7, 5.75, 12.0, 1.4, [
    ("Round robin is the mechanism, fair sharing is the result: ",
     "each queue is served a quantum of bytes in turn; in steady state that is weighted max-min fair sharing, which the simulator computes directly."),
    ("A light flow gets all it needs; ", "only a heavy flow's own line overflows."),
], 13)

# 4b how we know the queue exists and does round robin
s = prs.slides.add_slide(BLANK)
title(s, "Verifying", "the Queue")
table(s, 0.7, 1.65, [2.3, 5.0, 4.6], [
    ["Claim", "How it is checked", "Evidence"],
    ["The tc tree exists as designed",
     "After every build the harness reads the kernel's view back (tc class show) and counts the round-robin classes and "
     "per-flow sub-queues against what it asked for; a mismatch or a failed command raises and the run is discarded. "
     "After a live weight change it reads the quanta back the same way.",
     "79 of 79 runs verified, recorded in each run's manifest. Live change 1 : 3 : 1 read back as quanta 1514 / 4542 / 1514 bytes."],
    ["Round robin across classes",
     "Predict the share with the fluid model before the run, measure on hardware, then move the weight and measure again. "
     "Strict priority at the identical load isolates the scheduler as the only change.",
     "ρ 1.4: gaming 9.8 Mbps (model 10.2) vs 1.7 under strict priority. Weight 2 → 12.0 (model 12.0). Live 1:1:1 → 1:3:1: "
     "shares move on the next second, within 4% of the model."],
    ["Round robin within a class",
     "Control experiment: same three queues, same load, only the inside of the class changes: one shared line vs one line per "
     "flow. A light 4 Mbps flow sits beside a 20 Mbps flow; the per-flow tc counters say which sub-queue dropped.",
     "Shared line: light flow 2.1 Mbps, loss 11–88% run to run. Per-flow lines: 4.00 Mbps, 0 drops in its sub-queue, every "
     "repetition; heavy flow's sub-queue dropped 164 k. 12 flows per class: Jain 1.00."],
    ["Nothing is lost outside the queue",
     "Per run: link utilisation ≈ 1, UPF socket send errors = 0, per-flow counters reconcile offered = delivered + dropped. "
     "This is how the socket bottleneck was caught and removed.",
     "All 79 runs: utilisation 1.00, hidden drops 0."],
], body_size=10.5, row_h=0.9, body_left=True)
tb(s, 0.7, 6.55, 12, 0.5, "Simulator side: 43 analytic tests with hand-derived expected values (conservation, work-conserving, "
   "weighted fair shares, per-flow isolation, live re-weighting).", 12, False, GREY)

# 5 experimental setup
s = prs.slides.add_slide(BLANK)
title(s, "Experimental", "Setup")
tb(s, 0.7, 1.6, 6, 0.4, "Traffic (one flow per UE)", 14, True, BLACK)
table(s, 0.7, 2.0, [1.5, 1.1, 1.6, 1.1, 1.1], [
    ["Flow", "5QI", "Offered per UE", "GBR", "MBR"],
    ["voice", "1 (GBR)", "0.12 Mbps", "64 Kbps", "128 Kbps"],
    ["gaming", "3 (GBR)", "12 Mbps", "10 Mbps", "20 Mbps"],
    ["best-effort", "9", "20 Mbps", "—", "25 Mbps"],
])
tb(s, 7.3, 1.6, 5.5, 0.4, "Runs", 14, True, BLACK)
table(s, 7.3, 2.0, [2.0, 3.5], [
    ["Parameter", "Value"],
    ["UEs", "1 voice + 2 gaming + 2 best-effort"],
    ["Offered load", "64.1 Mbps in total"],
    ["N3 link", "64.1 / 53.4 / 45.8 Mbit → ρ = 1.0 / 1.2 / 1.4"],
    ["Policy", "static: best-effort never throttled"],
    ["Repetitions", "5 per load point (3 for the weight and within-class runs)"],
    ["Delay", "round trip, one probe per class"],
    ["Checks per run", "link enforced, tc verified, 0 hidden drops"],
], row_h=0.42)
bullets(s, 0.7, 4.05, 6.2, 2.8, [
    ("Why static policy: ", "the queue design is the only thing that changes between runs."),
    ("Why 25 Mbps for best-effort: ", "with the ceiling exactly at the sending rate, the UPF's rate limiter discards best-effort before the queue and there is no contention to study."),
    ("Six experiments: ", "round robin across classes (ρ sweep), weights, within a class (per-flow vs shared queue), strict priority at the same load, and one live re-weighting run."),
], 12)

# 6–7 results: across classes (fig1 split in two)
p1, sz1 = slide_fig("fig1_across", crop=(0, 0.56))
p2, sz2 = slide_fig("fig1_across", compose=(0.128, 0.56))
s = prs.slides.add_slide(BLANK)
title(s, "Results:", "Round Robin Across Classes")
yb = picture(s, p1, sz1, y=1.55)
bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
    ("Gaming throughput per UE at ρ 1.4: ",
     f"{f(g('strict2', '1.4', 'gaming_thr_mbps'), 1)} → {f(g('rr3', '1.4', 'gaming_thr_mbps'), 1)} Mbps; "
     f"loss {f(g('strict2', '1.4', 'gaming_loss_frac'), 0)}% → {f(g('rr3', '1.4', 'gaming_loss_frac'), 0)}%. "
     "At ρ 1.0 gaming is fully served with no loss at all."),
    ("Diamonds are the simulator's prediction ", "for the same load, before the run."),
], 13)
s = prs.slides.add_slide(BLANK)
title(s, "Results:", "Delay and Best-Effort Under Round Robin")
yb = picture(s, p2, sz2, y=1.55)
bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
    ("Gaming round-trip delay at ρ 1.4: ",
     f"{f(g('strict2', '1.4', 'gaming_delay_ms'), 0)} → {f(g('rr3', '1.4', 'gaming_delay_ms'), 0)} ms, inside the 50 ms budget at every load point."),
    ("Best-effort no longer takes the whole link: ",
     f"{f(g('strict2', '1.4', 'nongbr_thr_mbps'), 1)} → {f(g('rr3', '1.4', 'nongbr_thr_mbps'), 1)} Mbps per UE at ρ 1.4; it gets its fair turn, not first claim."),
], 13)

# 8 weights
s = prs.slides.add_slide(BLANK)
title(s, "Results:", "The Weights Steer the Link")
pth, sz = slide_fig("fig2_weights")
yb = picture(s, pth, sz, y=1.55, max_h=4.4)
gw = lambda key, cls, m: (w2.get(key, {}).get(m, {}).get(cls) or {})
bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
    ("Gaming weight 2 at ρ 1.4: ",
     f"gaming {f(gw('rr3_w2', 'Gaming', 'thr_mbps').get('measured'), 1)} Mbps, {f(gw('rr3_w2', 'Gaming', 'loss_frac').get('measured'), 0)}% loss "
     f"(equal weights: {f(gw('rr3', 'Gaming', 'thr_mbps').get('measured'), 1)} Mbps, {f(gw('rr3', 'Gaming', 'loss_frac').get('measured'), 0)}%); "
     f"best-effort {f(gw('rr3_w2', 'Best-effort', 'thr_mbps').get('measured'), 1)} Mbps, model {f(gw('rr3_w2', 'Best-effort', 'thr_mbps').get('model'), 1)}."),
    ("This weight is the Phase-2 action: ", "one number per class that decides how the link is shared."),
], 13)

# 9 live re-weighting
s = prs.slides.add_slide(BLANK)
title(s, "Results:", "Re-weighting the Live Queue")
pth, sz = slide_fig("fig6_live")
yb = picture(s, pth, sz, y=1.55, max_h=4.4)
if LIVE:
    m, mo = LIVE["measured"], LIVE["model"]
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Weights 1 : 1 : 1 → 1 : 3 : 1 at t = 23 s, one tc command, traffic never stopped: ",
         f"gaming {f(m['gaming']['before'], 2)} → {f(m['gaming']['after'], 2)} Mbps per UE (model {f(mo['before']['gaming'], 2)} → {f(mo['after']['gaming'], 2)}), "
         f"best-effort {f(m['nongbr']['before'], 2)} → {f(m['nongbr']['after'], 2)} (model {f(mo['before']['nongbr'], 2)} → {f(mo['after']['nongbr'], 2)})."),
        ("Shares move on the next second, ", f"no flow stalls, nothing queued is dropped; every share within {max(live_gaps) * 100:.0f}% of the model. "
         "The simulator does the same through Simulator.set_queue_weights()."),
    ], 13)

# 10 within a class
s = prs.slides.add_slide(BLANK)
title(s, "Results:", "Round Robin Within a Class")
pth, sz = slide_fig("fig3_within")
yb = picture(s, pth, sz, y=1.55, max_h=4.4)
bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
    ("A light 4 Mbps flow beside a heavy 20 Mbps flow, 30 Mbit link: ",
     f"one shared queue gives it {f(lf('rr3fifo', 'thr_mbps'), 1)} Mbps and {f(lf('rr3fifo', 'loss_frac'), 0)}% loss on average, "
     "swinging 11–88% run to run (tail-drop lock-out); per-flow round robin gives it "
     f"{f(lf('rr3', 'thr_mbps'), 2)} Mbps and {f(lf('rr3', 'loss_frac'), 0)}% loss in every repetition."),
    ("Gaming is identical under both ", "(6.39 Mbps per UE), as expected: sharing across classes did not change."),
], 13)

# 11 simulator vs testbed
s = prs.slides.add_slide(BLANK)
title(s, "Simulator", "vs Testbed")
pth, sz = slide_fig("fig4_model")
yb = picture(s, pth, sz, y=1.55, max_h=4.0)
r = lambda m, c: rm.get(m, {}).get("rmse", {}).get(c)
table(s, 0.7, yb + 0.15, [2.0, 2.4, 2.4, 2.4], [
    ["RMS error", "Throughput (Mbps per UE)", "Packet loss (points)", "Delay, round trip (ms)"],
    ["voice", f(r("thr_mbps", "voice"), 2), f(r("loss_frac", "voice"), 1), f(r("delay_ms", "voice"), 1)],
    ["gaming", f(r("thr_mbps", "gaming"), 2), f(r("loss_frac", "gaming"), 1), f(r("delay_ms", "gaming"), 1)],
    ["best-effort", f(r("thr_mbps", "nongbr"), 2), f(r("loss_frac", "nongbr"), 1), f(r("delay_ms", "nongbr"), 1)],
], row_h=0.34)
bullets(s, 10.2, yb + 0.15, 2.7, 1.6, [
    "Every class-level measurement from every experiment, against the model's prediction for the same link, load and queue design.",
], 11)

# 12 hidden bottleneck
s = prs.slides.add_slide(BLANK)
title(s, "A Hidden", "Bottleneck, Found and Removed")
pth, sz = slide_fig("fig5_socket")
yb = picture(s, pth, sz, y=1.55, max_h=4.1)
b, a = sock.get("before", {}), sock.get("after", {})
bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
    ("Before: ", f"{b.get('dropped_before_queue', 0):,.0f} packets dropped before reaching any queue (UPF socket send buffer full, 208 KB), "
     f"{b.get('dropped_by_queue', 0):,.0f} in the queue; the light flow got {f(b.get('light_flow', {}).get('thr_mbps'), 1)} Mbps with "
     f"{f(100 * b.get('light_flow', {}).get('loss_frac', 0), 0)}% loss."),
    ("After (host socket buffer 8 MB, UPF restarted): ", f"{a.get('dropped_before_queue', 0):,.0f} before the queue, "
     f"{a.get('dropped_by_queue', 0):,.0f} in the queue where configured; the light flow got {f(a.get('light_flow', {}).get('thr_mbps'), 1)} Mbps, "
     f"{f(100 * a.get('light_flow', {}).get('loss_frac', 0), 0)}% loss. Every run now records hidden drops and warns above 1%."),
], 12)

# 13 tests
s = prs.slides.add_slide(BLANK)
title(s, "Tests", "")
tb(s, 0.7, 1.55, 12, 0.45, f"{n_pass} of {n_all} automated tests pass, 27 of them new for the round-robin queue model. "
   "Each expected value is derived by hand in the test.", 13, False, GREY)
table(s, 0.7, 2.05, [3.2, 0.9, 7.9], [
    ["Group", "Tests", "What they prove"],
    ["Fair-sharing arithmetic", "4", "equal split, light queue fully served, shares follow the weights, never over the link"],
    ["Round robin across classes", "7", "shares, weights, delay = buffer ÷ service, voice no longer inherits gaming's delay"],
    ["Round robin within a class", "3", "light flow protected, only the heavy flow overflows, n identical flows ≡ one aggregate"],
    ["Live weight change and bursts", "5", "shares follow on the next step, queued traffic kept, burst fills and drains at predicted rates"],
    ["Physical sanity", "5", "conservation per flow, link never exceeded, look-ahead leaves state untouched, deterministic"],
    ["Simulator integration", "3", "rr3 mode runs through the unchanged API, live re-weighting, default still legacy"],
    ["Strict-priority model", "10", "starved-class delay 73.7 ms, borrow order, original simulator bit-for-bit unchanged"],
    ["SLA scoring", "6", "margin definitions match the plan's tables"],
], row_h=0.4, first_col_left=True)
tb(s, 0.7, 5.95, 12, 0.9, "Testbed: 6 experiments, 27 runs, all physically verified (link enforced, tc verified, 0 hidden drops), "
   f"plus the live re-weighting run with {sum(1 for c in LIVE.get('checks', []) if c['passed'])} / {len(LIVE.get('checks', []))} checks passing.",
   13, False, GREY)

# 14–17 stress testing the whole testbed (plan)
s = prs.slides.add_slide(BLANK)
title(s, "Stress", "Testing the Whole Testbed")
card_rows(s, [
    ("Where we stand",
     "Today's ρ sweep (0.8 to 1.4) shrinks the tc rate on the UPF's N3 link. That stresses the UPF queue only: the gNB, SMF, "
     "PCF and NWDAF see the same 64 Mbps of traffic at every point. A reviewer will read that congestion as a tc knob, not load "
     "on the system."),
    ("Prerequisite: measure the system ceiling (done, next slide)",
     "UDP downlink with the shaper opened wide; grow the UE count until aggregate goodput plateaus; record every pod's CPU, "
     "socket errors and interface drops. Result: the UPF's forwarding loop is the ceiling at ≈ 57 k packets/s (≈ 220 Mbps at "
     "512-byte packets); gNB and UE are far below their limits. All N3 rates stay under a quarter of it."),
    ("Campaign: three axes and an optional fourth",
     "Load intensity by offered load at fixed capacity; system scale by UE count at constant ρ; burstiness with on/off and "
     "self-similar sources; and, optionally, control-plane churn. Four policy arms per point, five repetitions, one baseline."),
], [RED, ORANGE, BLUE])

CEIL = S.get("fig7_ceiling")
if CEIL and os.path.exists(os.path.join(FIG, "fig7_ceiling_light.png")):
    s = prs.slides.add_slide(BLANK)
    title(s, "Results:", "The Testbed's Ceiling Is the UPF")
    pth, sz = slide_fig("fig7_ceiling")
    yb = picture(s, pth, sz, y=1.55, max_h=4.3)
    pts = {int(k): v for k, v in CEIL["points"].items()}
    ns = sorted(pts)
    best = max(ns, key=lambda n: pts[n]["delivered_mbps"])
    first, last = pts[ns[0]], pts[ns[-1]]
    up = last.get("upf_packets", {})
    pps = pts[best].get("forwarded_pps", 0) / 1000
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Delivered goodput plateaus: ", " → ".join(f"{pts[n]['delivered_mbps']:.0f}" for n in ns) + f" Mbps for {' / '.join(map(str, ns))} UEs "
         f"against {first['offered_mbps']:.0f} → {last['offered_mbps']:.0f} offered. The ceiling is ≈ {pts[best]['delivered_mbps']:.0f} Mbps of 512-byte payload, "
         f"≈ {pps:.0f} k packets per second; it is a per-packet limit, not a byte limit."),
        ("Which component: the UPF. ", f"At {ns[-1]} UEs {up.get('arrived_n6', 0):,.0f} packets reached the UPF, {up.get('forwarded_n3', 0):,.0f} left on N3 and "
         f"{up.get('dropped_tun', 0):,.0f} were dropped at its TUN device because the forwarding loop could not read them "
         f"(UPF {last['cores']['upf']:.1f} cores). The N3 shaper, the gNB ({last['cores']['gnb']:.1f} cores) and the UE dropped nothing. "
         "The 53.4 Mbit anchor is 13 k packets/s, under a quarter of the ceiling, so the N3 queue stays the bottleneck."),
    ], 12)

SCALE = S.get("fig8_scale")
if SCALE and os.path.exists(os.path.join(FIG, "fig8_scale_light.png")):
    s = prs.slides.add_slide(BLANK)
    title(s, "Results:", "System Scale, 5 to 30 UEs")
    pth, sz = slide_fig("fig8_scale")
    yb = picture(s, pth, sz, y=1.55, max_h=4.3)
    rr = SCALE.get("rr3", {})
    st = SCALE.get("strict2", {})
    nsr = sorted(rr, key=int)
    items = []
    if rr:
        items.append(("Round robin: ", "gaming per UE " + " → ".join(f"{rr[n]['gaming_thr']:.2f}" for n in nsr) +
                      f" Mbps for {' / '.join(nsr)} UEs, exactly 1/N of the same total, loss "
                      + " / ".join(f"{rr[n]['gaming_loss']:.1f}" for n in nsr) + "%: the queue is session-count invariant up to "
                      f"{int(nsr[-1]) * 2 // 5} flows per class, and the model tracks every point within "
                      f"{max(abs(rr[n]['gaming_thr'] - rr[n]['gaming_thr_model']) / rr[n]['gaming_thr_model'] for n in nsr) * 100:.0f}%. "
                      f"Best-effort UEs share their class with Jain's index ≥ {min(rr[n]['jain_be'] for n in nsr):.2f}."))
    if st:
        nss = sorted(st, key=int)
        items.append(("Strict priority at the same load: ", "gaming delivers " + " / ".join(f"{st[n]['delivered_pct']:.0f}" for n in nss) +
                      "% of what it sends with loss " + " / ".join(f"{st[n]['gaming_loss']:.0f}" for n in nss) + "%; best-effort fairness "
                      + " / ".join(f"{st[n]['jain_be']:.2f}" for n in nss) + "."))
    items.append(("What this axis stresses: ", "sessions, tunnels, PDRs/QERs and per-flow sub-queues, which grew 6×; packets per second "
                  "stayed at 13 k because load and packet size are constant. Per-packet stress is the ceiling test on the previous slide."))
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, items, 12)

s = prs.slides.add_slide(BLANK)
title(s, "Stress", "Axes")
table(s, 0.7, 1.7, [1.9, 3.3, 2.3, 4.4], [
    ["Axis", "What varies", "Points", "What it stresses"],
    ["Load intensity ρ", "offered load at fixed capacity (Sweep A2), as in the load-sweep papers and queueing theory",
     "0.7, 0.85, 1.0, 1.1, 1.2, 1.4",
     "the queue and the policy. 0.7 = do-no-harm control (all policies identical, no throttling); 1.0 = knee; 1.1–1.2 = operating region; 1.4 = severe, GBR still feasible"],
    ["System scale", "UE count at ρ 1.2, class proportions fixed; offered load per UE shrinks so ρ stays constant",
     "5, 10, 20, 30 UEs",
     "per-packet cost at the UPF (its 57 k packets/s loop) and the gNB, not bytes. Also more PDRs/QERs in the UPF, more flows at the NWDAF, a wider RL action space. Missing from the plan today"],
    ["Burstiness", "on/off duty cycles (Sweeps E1, E2) plus one point with Pareto-distributed ON periods",
     "E1, E2 + 1 self-similar point",
     "queue transients and the agent's reaction time; the self-similar case is what queueing reviewers expect"],
    ["Control-plane churn (optional)", "bounce a few UEs every 30 s during a data run", "1 point at ρ 1.2",
     "whether the SMF, PCF and NWDAF loop survives session churn"],
], body_size=10.5, row_h=0.75, body_left=True)
tb(s, 0.7, 5.75, 12, 0.5, "Anything harsher than ρ 1.4 belongs to Sweep D, where the guarantee itself becomes infeasible.", 12, False, GREY)

s = prs.slides.add_slide(BLANK)
title(s, "Protocol", "and Metrics")
tb(s, 0.7, 1.6, 5.8, 0.4, "Per point", 14, True, BLACK)
table(s, 0.7, 2.0, [1.8, 4.1], [
    ["Item", "Value"],
    ["Policy arms", "static on strict2 (legacy baseline); static, heuristic ladder and RL on rr3"],
    ["Repetitions", "5 × 60 s, first 10 s trimmed"],
    ["Reporting", "mean and 95% confidence interval"],
    ["Health gates", "tc verified, utilisation ≈ 1, zero hidden socket drops, best-effort delivers its offered rate below ρ 1"],
    ["Bottleneck", "N3 tc rate below the measured gNB ceiling"],
], body_size=11, row_h=0.42, first_col_left=True)
tb(s, 6.9, 1.6, 5.8, 0.4, "Metrics", 14, True, BLACK)
bullets(s, 6.9, 2.0, 5.9, 4.8, [
    ("Per class: ", "throughput; GBR satisfaction ratio (fraction of 1 s windows at or above GBR); PDB violation ratio; 95th and 99th percentile delay; loss."),
    ("Best-effort, the cost side: ", "goodput, plus Jain's fairness index across best-effort flows."),
    ("System: ", "gNB and UPF CPU, hidden socket drops, PCF decision latency and count."),
    ("Already in the harness: ", "per-run tc verification, utilisation, hidden-drop counter, per-flow tc counters."),
], 12)

s = prs.slides.add_slide(BLANK)
title(s, "Figures,", "Budget and Preconditions")
tb(s, 0.7, 1.6, 6.0, 0.4, "Figures", 14, True, BLACK)
bullets(s, 0.7, 2.0, 6.1, 5.0, [
    "Gaming throughput, loss and delay vs ρ, CI bands per policy",
    "Delay CDF at ρ 1.2",
    "Heat map of GBR satisfaction, policy by ρ",
    "Best-effort goodput vs ρ: the throttle's price, visible",
    "UE-scale plot with gNB CPU on its own panel",
    "One annotated time series: RL actions and rr3 weight changes mid-run",
    "Simulator-vs-testbed gap per sweep",
    "gNB ceiling: goodput and CPU vs UE count (testbed characterisation)",
], 12)
tb(s, 7.1, 1.6, 5.6, 0.4, "Budget", 14, True, BLACK)
table(s, 7.1, 2.0, [2.6, 1.7, 1.3], [
    ["Item", "Runs", "Wall time"],
    ["ρ sweep: 6 points × 4 arms × 5 reps", "120", "≈ 3 h"],
    ["UE scale: 4 × 4 × 5", "80", "≈ 2 h"],
    ["Burstiness + churn", "≈ 40", "≈ 1 h"],
    ["System ceiling (done)", "8", "20 min"],
], row_h=0.38)
tb(s, 7.1, 4.25, 5.6, 0.4, "Before any run", 14, True, BLACK)
bullets(s, 7.1, 4.65, 5.7, 2.5, [
    "Disk-pressure taint gone",
    "wmem sysctl re-applied and UPF restarted (lost on reboot)",
    "Best-effort MBR above peak offered rate (25M for 20M sources), or the QER drops traffic before the queue",
    "Clean gNB-then-UE bounce so the throttle binds",
], 12)

# admission stage (two slides), if the grid has run
ADM = os.path.join(ROOT, "sla_compare_rr3", "admission_grid", "grid_analysis.json")
if os.path.exists(ADM) and os.path.exists(os.path.join(FIG, "fig10_adm_value_light.png")):
    A = json.load(open(ADM)); va = A["value_of_adaptation"]
    s = prs.slides.add_slide(BLANK)
    title(s, "Admission", "Stage: What the Bucket Is Worth")
    pth, sz = slide_fig("fig10_adm_value")
    yb = picture(s, pth, sz, y=1.55, max_h=4.1)
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Setup: ", "131 best-effort admission configurations (rate 0.5–1.25 × residual, depth 0.01–1.2 s, 2 colours or a gated "
         "yellow tier, police or shape) × 54 traffic cells (3 mixes × 3 loads × 3 best-effort sources × 2 gaming sources), "
         "8 seeds, pre-registered objective: the plan's GBR SLA score first, best-effort goodput as the cost."),
        ("Value of adapting to the traffic: ", f"the best single fixed policy matches the oracle's SLA ({va['bestfixed_meanG']:.2f} vs "
         f"{va['oracle_meanG']:.2f}) but forfeits {(va['oracle_meanB'] - va['bestfixed_meanB']) * 100:.0f} points of best-effort goodput "
         f"({va['bestfixed_meanB'] * 100:.0f}% vs {va['oracle_meanB'] * 100:.0f}%). The network-calculus point (Silo) is dominated on both axes "
         f"({va['calc_meanG']:.2f}, {va['calc_meanB'] * 100:.0f}%). No admission: {va['none_meanG']:.2f}."),
        ("Robustness: ", "the whole grid repeated at a 1% loss tolerance changes one number (rate 1.25 × → 1.0 × residual) and no rule."),
    ], 12)

    s = prs.slides.add_slide(BLANK)
    title(s, "Admission", "Rules and Hardware Check")
    pth, sz = slide_fig("fig13_adm_testbed")
    yb = picture(s, pth, sz, y=1.5, max_h=2.7)
    table(s, 0.7, yb + 0.1, [3.1, 5.0, 3.8], [
        ["Traffic regime", "Best-effort admission the oracle picks", "Evidence"],
        ["Gaming not under pressure", "none: the scheduler alone protects the SLA", "114 of 131 configs tie; 1:1:4 at every load"],
        ["Gaming pressured, constant best-effort", "rate = residual (0.9 × on hardware); depth, colours, shaping irrelevant", "hardware: gaming 9.8 → 11.7 Mbps, loss 19 → 3%"],
        ["Gaming pressured, bursty best-effort", "SHAPE the excess at the residual; then depth is free", "+20–35 pp best-effort vs policing; ~0.6 s added delay"],
        ["Gaming itself bursty", "rate 0.5 × residual (burst headroom for the protected class)", "near-optimal sets of 4–9, all at 0.5 ×"],
        ["Gaming bursty at a gaming-heavy mix", "unfixable by best-effort admission → queue / scheduler stages", "8 of 54 cells (13 at 1% tolerance)"],
        ["Colours (yellow tier)", "gated on best-effort: never; gated on gaming's queue: decisive against frame-level (10 ms) gaming bursts", "0 of 27 cells vs 20 of 27 with real gaming traces"],
    ], body_size=9.5, row_h=0.33, body_left=True)
    tb(s, 0.7, 6.95, 12, 0.35, "Hardware (figure): tc policer in front of rr3 at ρ 1.4; throughput within 0.35 Mbps, best-effort within 1 pp, "
       "depth effect reproduced. Shaping and the gate rest on the simulator.", 10, False, GREY)

# admission: agent vs feedback, and packets vs bytes (if the runs exist)
EVALJ = os.path.join(ROOT, "sla_compare_rr3", "admission_agent", "eval.json")
if os.path.exists(EVALJ) and os.path.exists(os.path.join(FIG, "fig14_adm_agent_light.png")):
    Ev = json.load(open(EVALJ)); sm = Ev["summary"]
    s = prs.slides.add_slide(BLANK)
    title(s, "Admission", "Agent vs a Feedback Rule")
    pth, sz = slide_fig("fig14_adm_agent")
    yb = picture(s, pth, sz, y=1.55, max_h=4.1)
    sy, tr = sm.get("synthetic", {}), sm.get("traces", {})
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("PPO agent on the action space (rate, police/shape, depth), 400 k decisions in 15 min: ",
         f"keeps the oracle's SLA in {sy.get('_agent_gbr_within_eps_of_oracle', 0)*100:.0f}% (synthetic) / {tr.get('_agent_gbr_within_eps_of_oracle', 0)*100:.0f}% (traces) of cells and "
         f"recovers {sy.get('_value_recovered_frac', 0)*100:.0f}% / {tr.get('_value_recovered_frac', 0)*100:.0f}% of the best-effort gap over the best fixed policy; "
         "generalises to two traffic families never seen in training (Pareto-ON, Amazon traces)."),
        ("A hand-set feedback limiter with shaping (EyeQ-style) matches or beats it: ",
         f"best-effort {sy['feedback_shape']['meanB']*100:.0f}% vs the agent's {sy['agent']['meanB']*100:.0f}% on synthetic cells, "
         f"{tr['feedback_shape']['meanB']*100:.0f}% vs {tr['agent']['meanB']*100:.0f}% on traces, at the same SLA. The value at this stage is the mechanism, not learning."),
    ], 12)
    s = prs.slides.add_slide(BLANK)
    title(s, "Admission", "Packets, Not Bytes")
    pth, sz = slide_fig("fig15_adm_pps")
    yb = picture(s, pth, sz, y=1.5, max_h=3.6)
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("The user plane's ceiling is a packet rate (~50 k pkt/s here); 3GPP MBR is a bit rate. ",
         "Same 60 Mbps of best-effort: 1400 B and 512 B packets are harmless; 128 B packets take gaming to zero with 4–13 s delays "
         "(6 of 7 reps); a bytes bucket at the flood's own rate changes nothing (0 of 4 recover); a packet bucket restores gaming fully (5 of 6)."),
        ("Shaping on the UPF's own data path (ogstun stage): ", "best-effort 21% → 33% at the same rate with gaming protected; a deep bucket "
         "bursts even when shaping (HTB burst credit), so on hardware the rule is shape with a shallow bucket."),
    ], 12)

CLJ = os.path.join(ROOT, "sla_compare_rr3", "closed_loop", "closed_loop.json")
if os.path.exists(CLJ) and os.path.exists(os.path.join(FIG, "fig17_adm_closed_light.png")):
    s = prs.slides.add_slide(BLANK)
    title(s, "Admission", "Closed Loop on the Real UPF")
    pth, sz = slide_fig("fig17_adm_closed")
    yb = picture(s, pth, sz, y=1.55, max_h=4.1)
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Every 5 s a policy reads the N3 and ogstun counters, builds the simulator's observation and re-programs the admission stage live. ",
         "All three controllers restore gaming (11.8–11.9 of 12 Mbps, loss 8–10% → 0.5–2.3%). On in-phase on/off best-effort the feedback rule keeps 27% "
         "of best-effort vs the agent's 11%; on two real Netflix sessions the agent keeps 17% vs the rule's 11%. Each wins one cell, as in the simulator."),
        ("Sim-to-real finding: ", "protected gaming on hardware still shows 1–2% residual loss, which the simulator never produced; the agent reads that "
         "floor as pressure and over-tightens. Fix: randomise a loss floor in training, or subtract it from the observation."),
    ], 12)

# ── scheduling stage (after the professor's pipeline: token bucket -> queues -> scheduler) ──
SGJ = os.path.join(ROOT, "sla_compare_rr3", "scheduler_grid", "grid_analysis.json")
SAJ = os.path.join(ROOT, "sla_compare_rr3", "scheduler_agent", "eval.json")
if os.path.exists(SGJ) and os.path.exists(os.path.join(FIG, "fig23_sched_heat_light.png")):
    SG = json.load(open(SGJ)); gw = SG["global_best_fixed"]
    s = prs.slides.add_slide(BLANK)
    title(s, "Scheduling", "Which Scheduler for Which Traffic")
    pth, sz = slide_fig("fig23_sched_heat")
    yb = picture(s, pth, sz, y=1.5, max_h=4.4)
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Setup: ", "outer policy across class groups x inner policy across the UEs of a group, each FIFO / PQ / WRR (+ weights, order, "
         "a 10% floor) = 27 schedulers, x 2 admission settings; 10 traffic distributions (UE count, Dirichlet class ratio, load, real traces, "
         f"heavy hitters) x 12 draws; worst-UE SLA; {SG['n_runs']:,} runs."),
        ("Answer: ", f"yellow-tier bucket + strict priority across groups (voice > gaming > BE) + FIFO within groups meets the per-draw oracle's SLA in "
         f"{100*gw['within_eps']:.0f}% of draws, {gw['be_gap_pp']:.1f} pp BE below it. Best-effort-heavy or light traffic: one pooled FIFO keeps the most BE "
         "at no SLA cost. Within a group FIFO >= round robin (a pooled buffer absorbs one UE's burst); PQ within a group is never right."),
    ], 12)

    s = prs.slides.add_slide(BLANK)
    title(s, "Scheduling", "The Price of Never Starving Best-Effort")
    pth, sz = slide_fig("fig26_sched_starve")
    yb = picture(s, pth, sz, y=1.5, max_h=3.9)
    ns = SG["global_best_fixed_nostarve"]
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("Strict priority starves best-effort: ", "the winner's worst second delivers 0% of best-effort."),
        ("Require >= 5% in every second and no single pipeline works: ", f"the best safe one reaches the oracle in {100*ns['within_eps']:.0f}% of draws, "
         "and the best safe choice depends on the distribution (PQ + floor, pooled FIFO, WRR). Gaming-heavy bursty traffic cannot have both."),
        ("This is the only place adapting the choice can pay: ", "next slide."),
    ], 12)

if os.path.exists(SAJ) and os.path.exists(os.path.join(FIG, "fig28_sched_agent_light.png")):
    SA = json.load(open(SAJ))["summary"]
    s = prs.slides.add_slide(BLANK)
    title(s, "Scheduling", "Should RL Choose the Scheduler?")
    pth, sz = slide_fig("fig28_sched_agent")
    yb = picture(s, pth, sz, y=1.5, max_h=3.9)
    mains = [k for k in SA["train"] if k.startswith("agent:main_")]
    tr = sum(SA["train"][k]["reward"] for k in mains) / len(mains); ho = sum(SA["heldout"][k]["reward"] for k in mains) / len(mains)
    bullets(s, 0.7, yb + 0.1, 12.0, 7.3 - yb - 0.1, [
        ("SLA only: no. ", "an agent trained without the starvation penalty matches the fixed winner and never beats it; hard-code the pipeline."),
        ("SLA and no starvation: yes. ", f"PPO picking one of 54 pipelines every 5 s (5 seeds) scores {tr:.3f} on training distributions vs "
         f"{SA['train']['lookup_nostarve']['reward']:.3f} for a lookup that is told the distribution and {SA['train']['bestfixed']['reward']:.3f} for the "
         f"best fixed pipeline per episode (oracle); on 2 unseen distributions {ho:.3f} vs lookup {SA['heldout']['lookup_nostarve']['reward']:.3f}, "
         "from observable features alone, 0-1% starvation."),
        ("On the real UPF, closed loop (tc tree rebuilt from live counters every 5 s): ", "the agent is the only controller that never starves "
         "best-effort (worst second >= 18-25%); light load: reward 1.17-1.19 vs 0.17-0.20 for the lookup and the fixed winner."),
    ], 11)

if os.path.exists(os.path.join(FIG, "fig27_sched_hw_light.png")):
    s = prs.slides.add_slide(BLANK)
    title(s, "Scheduling", "The Trees on the Real UPF")
    pth, sz = slide_fig("fig27_sched_hw")
    yb = picture(s, pth, sz, y=1.45, max_h=4.6)
    bullets(s, 0.7, yb + 0.05, 12.0, 7.3 - yb - 0.05, [
        ("Stock tc builds every tree ", "(prio / drr / htb with a parent class, the yellow tier as a fourth class); traffic replays each grid cell per UE. "
         "Model fed the same schedules: gaming throughput within 0.31 Mbps on average over 16 cases, same ranking in every cell."),
        ("Found on the way: ", "voice's own 128 kbps MBR clipped 120 kbps iperf by 9%; PQ over a deep starved BE queue adds a sporadic 25-35 ms to every class."),
    ], 11)

# 18 next steps
s = prs.slides.add_slide(BLANK)
title(s, "Next", "Steps")
card_rows(s, [
    ("Queue into the agent's observation and reward",
     "Wire queue delay and loss into what the agent sees and is scored on, then retrain the rate-ceiling agent on the validated simulator."),
    ("Weights as an RL action (Phase 2)",
     "Expose the per-class weights as actions. The lever is validated live on hardware and the simulator mirrors it."),
    ("Run the stress campaign, then close the simulator–testbed gap",
     "System ceiling measured; next the ρ, UE-scale and burstiness sweeps (about 6 h of unattended runs). Train on the same traffic "
     "definitions as the sweeps; calibrate the 3–5% extra testbed loss; make the socket fix persistent."),
], [RED, ORANGE, BLUE])

# thank you
title_slide("Thank You!")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
prs.save(OUT)
print("wrote", os.path.relpath(OUT, ROOT), f"({len(prs.slides)} slides)")
