#!/usr/bin/env python3
"""
preview_pptx.py — render a python-pptx deck to PNGs with PIL (no LibreOffice needed).

Handles what our decks use: text boxes, rounded rectangles, ovals, straight connectors,
pictures and tables (rows grow to fit wrapped text, as PowerPoint does). Fonts are
Liberation (metric-compatible with Arial / Courier New), so wrapping and overflow are
representative.  usage: preview_pptx.py deck.pptx out_dir [dpi]
"""
import os, sys, io
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_FILL

FONTS = {("sans", False): "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         ("sans", True): "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
         ("mono", False): "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
         ("mono", True): "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"}
EMU = 914400
_cache = {}


def font(name, bold, pt, dpi):
    fam = "mono" if name and "courier" in name.lower() else "sans"
    key = (fam, bool(bold), round(pt * dpi / 72))
    if key not in _cache:
        _cache[key] = ImageFont.truetype(FONTS[(fam, bool(bold))], max(1, key[2]))
    return _cache[key]


def rgb(color):
    try:
        return tuple(color.rgb)
    except Exception:
        return (0, 0, 0)


def paragraphs(tf, dpi):
    """-> list of (align, space_after_px, [(word, font, colour, size_px)])"""
    out = []
    for p in tf.paragraphs:
        toks = []
        for r in p.runs:
            f = r.font
            size = f.size.pt if f.size else 18.0
            fnt = font(f.name, f.bold, size, dpi)
            col = rgb(f.color) if f.color and f.color.type is not None else (0, 0, 0)
            for w in r.text.replace("\n", " ").split(" "):
                toks.append((w, fnt, col, size * dpi / 72))
        sa = p.space_after.pt * dpi / 72 if p.space_after else 0
        out.append((p.alignment, sa, toks))
    return out


def layout(paras, width):
    """Wrap tokens into lines; -> (lines, total_height). line = (align, [(x_off, word, fnt, col)], h, sa)"""
    lines, total = [], 0
    for align, sa, toks in paras:
        cur, cur_w, cur_h = [], 0, 0
        def flush(last=False):
            nonlocal cur, cur_w, cur_h, total
            h = cur_h * 1.2 if cur else 0
            lines.append((align, cur, cur_w, h, sa if last else 0))
            total += h + (sa if last else 0)
            cur, cur_w, cur_h = [], 0, 0
        for i, (w, fnt, col, size) in enumerate(toks):
            ww = fnt.getlength(w + " ")
            if cur and cur_w + fnt.getlength(w) > width:
                flush()
            cur.append((w, fnt, col))
            cur_w += ww
            cur_h = max(cur_h, size)
        flush(last=True)
    return lines, total


def draw_text(d, tf, box, dpi):
    x0, y0, x1, y1 = box
    ml = (tf.margin_left if tf.margin_left is not None else 91440) / EMU * dpi
    mr = (tf.margin_right if tf.margin_right is not None else 91440) / EMU * dpi
    mt = (tf.margin_top if tf.margin_top is not None else 45720) / EMU * dpi
    mb = (tf.margin_bottom if tf.margin_bottom is not None else 45720) / EMU * dpi
    width = (x1 - x0) - ml - mr
    lines, total = layout(paragraphs(tf, dpi), width)
    anchor = tf.vertical_anchor
    if anchor == MSO_ANCHOR.MIDDLE:
        y = y0 + mt + ((y1 - y0) - mt - mb - total) / 2
    elif anchor == MSO_ANCHOR.BOTTOM:
        y = y1 - mb - total
    else:
        y = y0 + mt
    overflow = total > (y1 - y0) - mt - mb + 1
    for align, words, lw, h, sa in lines:
        if align == PP_ALIGN.CENTER:
            x = x0 + ml + (width - lw) / 2
        elif align == PP_ALIGN.RIGHT:
            x = x1 - mr - lw
        else:
            x = x0 + ml
        for w, fnt, col in words:
            d.text((x, y), w, font=fnt, fill=col)
            x += fnt.getlength(w + " ")
        y += h + sa
    return overflow, total


def render_slide(slide, W, H, dpi):
    im = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(im)
    px = lambda emu: emu / EMU * dpi
    warnings = []
    for sh in slide.shapes:
        x0, y0 = px(sh.left), px(sh.top)
        x1, y1 = x0 + px(sh.width), y0 + px(sh.height)
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            pic = Image.open(io.BytesIO(sh.image.blob)).convert("RGB").resize((max(1, int(x1 - x0)), max(1, int(y1 - y0))))
            im.paste(pic, (int(x0), int(y0)))
            continue
        if sh.has_table if hasattr(sh, "has_table") else False:
            t = sh.table
            col_w = [px(c.width) for c in t.columns]
            y = y0
            for i, row in enumerate(t.rows):
                # row height grows to fit wrapped text, as PowerPoint does
                need = px(row.height)
                cells = []
                x = x0
                for j, cell in enumerate(row.cells):
                    tf = cell.text_frame
                    ml = (cell.margin_left or 91440) / EMU * dpi
                    mr = (cell.margin_right or 91440) / EMU * dpi
                    mt = (cell.margin_top or 45720) / EMU * dpi
                    mb = (cell.margin_bottom or 45720) / EMU * dpi
                    _, tot = layout(paragraphs(tf, dpi), col_w[j] - ml - mr)
                    need = max(need, tot + mt + mb)
                    cells.append((x, cell, ml, mr, mt, mb))
                    x += col_w[j]
                for j, (x, cell, ml, mr, mt, mb) in enumerate(cells):
                    fill = rgb(cell.fill.fore_color) if cell.fill.type == MSO_FILL.SOLID else (255, 255, 255)
                    d.rectangle([x, y, x + col_w[j], y + need], fill=fill, outline=(191, 191, 191))
                    tf = cell.text_frame
                    tfm = type("M", (), {})()
                    lines, tot = layout(paragraphs(tf, dpi), col_w[j] - ml - mr)
                    va = cell.vertical_anchor
                    yy = y + mt + ((need - mt - mb - tot) / 2 if va == MSO_ANCHOR.MIDDLE else 0)
                    for align, words, lw, h, sa in lines:
                        if align == PP_ALIGN.CENTER:
                            xx = x + ml + ((col_w[j] - ml - mr) - lw) / 2
                        else:
                            xx = x + ml
                        for w, fnt, col in words:
                            d.text((xx, yy), w, font=fnt, fill=col)
                            xx += fnt.getlength(w + " ")
                        yy += h + sa
                y += need
            if y > H:
                warnings.append(f"table runs off the slide bottom by {(y - H) / dpi:.2f} in")
            continue
        if sh.shape_type == MSO_SHAPE_TYPE.LINE or (sh.shape_type is None and hasattr(sh, "begin_x")):
            col = rgb(sh.line.color) if sh.line.fill.type == MSO_FILL.SOLID else (0, 0, 0)
            d.line([x0, y0, x1, y1], fill=col, width=max(1, int(px(sh.line.width or 9525))))
            continue
        if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
            fill = rgb(sh.fill.fore_color) if sh.fill.type == MSO_FILL.SOLID else None
            outline = rgb(sh.line.color) if sh.line.fill.type == MSO_FILL.SOLID else None
            lw = max(1, int(px(sh.line.width or 9525))) if outline else 0
            ast = sh.auto_shape_type
            if ast == MSO_SHAPE.OVAL:
                d.ellipse([x0, y0, x1, y1], fill=fill, outline=outline, width=lw)
            elif ast == MSO_SHAPE.ROUNDED_RECTANGLE:
                r = sh.adjustments[0] * min(x1 - x0, y1 - y0)
                d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=outline, width=lw)
            else:
                d.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=lw)
        if sh.has_text_frame and sh.text_frame.text.strip():
            over, tot = draw_text(d, sh.text_frame, (x0, y0, x1, y1), dpi)
            if over:
                warnings.append(f"text overflows its box by {(tot - (y1 - y0)) / dpi:.2f} in: '{sh.text_frame.text[:50]}'")
            if y1 > H + 1 or x1 > W + 1:
                warnings.append(f"box runs off the slide: '{sh.text_frame.text[:50]}'")
    return im, warnings


def main():
    src, out = sys.argv[1], sys.argv[2]
    dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 96
    prs = Presentation(src)
    W, H = int(prs.slide_width / EMU * dpi), int(prs.slide_height / EMU * dpi)
    os.makedirs(out, exist_ok=True)
    ims = []
    for i, slide in enumerate(prs.slides, 1):
        im, warns = render_slide(slide, W, H, dpi)
        im.save(os.path.join(out, f"slide{i:02d}.png"))
        ims.append(im)
        for w in warns:
            print(f"slide {i}: {w}")
    cols = 3
    rows = (len(ims) + cols - 1) // cols
    tw, th = W // 2, H // 2
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 6, rows * th + (rows + 1) * 6), (110, 110, 110))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((tw, th)), (6 + (i % cols) * (tw + 6), 6 + (i // cols) * (th + 6)))
    sheet.save(os.path.join(out, "sheet.png"))
    print(f"{len(ims)} slides -> {out}/slideNN.png and sheet.png")


if __name__ == "__main__":
    main()
