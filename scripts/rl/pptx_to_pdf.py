#!/usr/bin/env python3
"""
pptx_to_pdf.py — render a python-pptx deck to PDF with matplotlib, for machines without LibreOffice Impress (PC1 has
libreoffice-core only). Draws every shape at its own position: text frames (with paragraph levels, bold runs and font
sizes), pictures, and tables. Enough for the generated results decks (text, tables, figures); not a general renderer.

    python3 pptx_to_pdf.py deck.pptx [out.pdf]
"""
import io, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import image as mpimg
from pptx import Presentation
from pptx.util import Emu

EMU_IN = 914400


def _box(sh, W, H):
    return sh.left / W, 1 - (sh.top + sh.height) / H, sh.width / W, sh.height / H


def _size(run_or_par, default):
    f = getattr(run_or_par, "font", None)
    return f.size.pt if f is not None and f.size is not None else default


def _text(fig, sh, W, H):
    x, y, w, h = _box(sh, W, H)
    wpx = w * fig.get_figwidth() * 72                     # box width in points, for wrapping
    lines = []
    for p in sh.text_frame.paragraphs:
        t = "".join(r.text for r in p.runs) or p.text
        if not t.strip():
            lines.append(("", 6, False, 0)); continue
        sz = _size(p.runs[0], None) if p.runs else None
        sz = sz or _size(p, 14)
        bold = bool(p.runs and p.runs[0].font.bold)
        lines.append((t, sz, bold, p.level or 0))
    def wrap(t, sz, lvl):
        cpl = max(10, int((wpx - 0.012 * lvl * fig.get_figwidth() * 72) / (0.52 * sz)))   # chars per line at this size
        out = []
        for para in t.split("\n"):
            while len(para) > cpl:
                k = para.rfind(" ", 0, cpl)
                k = k if k > 0 else cpl
                out.append(para[:k]); para = para[k:].lstrip()
            out.append(para)
        return out
    hpt = h * fig.get_figheight() * 72
    for scale in (1.0, 0.9, 0.8, 0.7, 0.6):             # shrink to fit the box, as PowerPoint's autofit would
        need = sum(1.25 * sz * scale * len(wrap(t, sz * scale, lvl)) for t, sz, _, lvl in lines)
        if need <= hpt * 1.05:
            break
    lines = [(t, sz * scale, b, l) for t, sz, b, l in lines]
    cy = y + h
    for t, sz, bold, lvl in lines:
        indent = 0.012 * lvl
        for ln in wrap(t, sz, lvl):
            cy -= 1.25 * sz / 72 / fig.get_figheight()
            if cy < 0:
                return
            fig.text(x + indent, cy, ln, fontsize=sz, fontweight="bold" if bold else "normal", va="bottom", ha="left",
                     family="DejaVu Sans")


def _table(fig, sh, W, H):
    x, y, w, h = _box(sh, W, H)
    tb = sh.table
    cells = [[tb.cell(r, c).text for c in range(len(tb.columns))] for r in range(len(tb.rows))]
    sz = 9
    for r in range(len(tb.rows)):
        for p in tb.cell(r, 0).text_frame.paragraphs:
            if p.runs and p.runs[0].font.size:
                sz = p.runs[0].font.size.pt; break
        break
    ax = fig.add_axes([x, y, w, h]); ax.axis("off")
    cw = [tb.columns[c].width / sum(col.width for col in tb.columns) for c in range(len(tb.columns))]
    t = ax.table(cellText=cells[1:], colLabels=cells[0], colWidths=cw, loc="upper left", cellLoc="left")
    t.auto_set_font_size(False); t.set_fontsize(sz)
    for (r, c), cell in t.get_celld().items():
        cell.set_linewidth(0.4)
        cell.get_text().set_wrap(True)
        if r == 0:
            cell.set_facecolor("#e5e7eb"); cell.get_text().set_fontweight("bold")
    t.scale(1, 1.25)


def render(src, dst):
    prs = Presentation(src)
    W, H = prs.slide_width, prs.slide_height
    with PdfPages(dst) as pdf:
        for s in prs.slides:
            fig = plt.figure(figsize=(W / EMU_IN, H / EMU_IN))
            fig.patch.set_facecolor("white")
            for sh in s.shapes:
                if sh.shape_type == 13 or hasattr(sh, "image") and sh.__class__.__name__ == "Picture":
                    x, y, w, h = _box(sh, W, H)
                    ax = fig.add_axes([x, y, w, h]); ax.axis("off")
                    ax.imshow(mpimg.imread(io.BytesIO(sh.image.blob), format=sh.image.ext))
                elif getattr(sh, "has_table", False) and sh.has_table:
                    _table(fig, sh, W, H)
                elif getattr(sh, "has_text_frame", False) and sh.has_text_frame and sh.text_frame.text.strip():
                    _text(fig, sh, W, H)
            pdf.savefig(fig); plt.close(fig)
    return len(prs.slides)


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src.rsplit(".", 1)[0] + ".pdf"
    print("wrote", dst, render(src, dst), "pages")
