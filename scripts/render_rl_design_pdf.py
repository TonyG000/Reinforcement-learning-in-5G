#!/usr/bin/env python3
"""Render RL_DESIGN.md to PDF using fpdf2."""

import re
from pathlib import Path
from fpdf import FPDF

MD_PATH  = Path("/home/g6/Aly/open5gs-k8s-pcf/RL_DESIGN.md")
PDF_PATH = Path("/home/g6/Aly/open5gs-k8s-pcf/RL_DESIGN.pdf")

C_H1, C_H2, C_H3 = (15, 76, 129), (23, 107, 135), (42, 130, 160)
C_BODY, C_CODE, C_CODEBG = (30, 30, 30), (40, 40, 40), (240, 240, 245)
C_RULE, C_BULLET, C_TBL_HDR = (180, 180, 190), (23, 107, 135), (220, 230, 240)

UNI_MAP = {
    '\u2014': '--', '\u2013': '-', '\u2018': "'", '\u2019': "'",
    '\u201c': '"', '\u201d': '"', '\u2022': '*', '\u25e6': 'o',
    '\u2192': '->', '\u2190': '<-', '\u2260': '!=', '\u2265': '>=',
    '\u2264': '<=', '\u00b0': 'deg', '\u00b1': '+/-', '\u00b7': '*',
    '\u2026': '...', '\u00b5': 'u', '\u0394': 'D', '\u03b3': 'gamma',
    '\u03b5': 'eps', '\u2208': 'in', '\u2705': '[x]', '\u2713': '[x]',
    '\u2717': '[ ]', '\u00d7': 'x', '\u00f7': '/', '\u2248': '~=',
    '\u00b2': '^2', '\u00b3': '^3', '\u00bd': '1/2', '\u2192': '->',
}

def sanitize(s: str) -> str:
    for k, v in UNI_MAP.items():
        s = s.replace(k, v)
    return s.encode('latin-1', 'replace').decode('latin-1')


class PDF(FPDF):
    def header(self):
        if self.page_no() == 1:
            return
        self.set_font('Helvetica', 'I', 8)
        self.set_text_color(140, 140, 140)
        self.cell(0, 6, 'RL Design for 5G PCF as a Preemptive QoS Agent',
                  align='R', new_x='LMARGIN', new_y='NEXT')
        self.ln(2)

    def footer(self):
        self.set_y(-12)
        self.set_font('Helvetica', 'I', 8)
        self.set_text_color(140, 140, 140)
        self.cell(0, 6, f'Page {self.page_no()}', align='C')


def render_inline(pdf: PDF, text: str, size: int = 11, line_h: float = 5.5):
    """Render a paragraph supporting **bold**, *italic*, `code`, and [text](url) links."""
    text = sanitize(text)
    # tokenize
    pattern = re.compile(r'(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\([^)]+\))')
    tokens = pattern.split(text)
    pdf.set_text_color(*C_BODY)
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith('**') and tok.endswith('**'):
            pdf.set_font('Helvetica', 'B', size)
            pdf.write(line_h, tok[2:-2])
        elif tok.startswith('*') and tok.endswith('*') and len(tok) > 2:
            pdf.set_font('Helvetica', 'I', size)
            pdf.write(line_h, tok[1:-1])
        elif tok.startswith('`') and tok.endswith('`'):
            pdf.set_font('Courier', '', size - 1)
            pdf.set_text_color(*C_CODE)
            pdf.write(line_h, tok[1:-1])
            pdf.set_text_color(*C_BODY)
        elif tok.startswith('[') and '](' in tok:
            label = tok[1:tok.index(']')]
            pdf.set_font('Helvetica', 'U', size)
            pdf.set_text_color(15, 76, 129)
            pdf.write(line_h, label)
            pdf.set_text_color(*C_BODY)
        else:
            pdf.set_font('Helvetica', '', size)
            pdf.write(line_h, tok)
    pdf.ln(line_h)


def render_table(pdf: PDF, header: list[str], rows: list[list[str]]):
    pdf.ln(2)
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    n = len(header)
    col_w = page_w / n
    pdf.set_font('Helvetica', 'B', 9)
    pdf.set_fill_color(*C_TBL_HDR)
    pdf.set_text_color(*C_BODY)
    line_h = 5
    for cell in header:
        pdf.cell(col_w, 7, sanitize(cell.strip()), border=1, align='L', fill=True)
    pdf.ln(7)
    pdf.set_font('Helvetica', '', 8.5)
    for row in rows:
        # measure max wrapped lines per cell
        cells = [sanitize(c.strip()) for c in row]
        line_counts = []
        for c, w in zip(cells, [col_w] * n):
            txt = c if c else ' '
            n_lines = max(1, len(pdf.multi_cell(w, line_h, txt, border=0,
                                                align='L', dry_run=True,
                                                output='LINES')))
            line_counts.append(n_lines)
        h = max(line_counts) * line_h + 1
        # check page break
        if pdf.get_y() + h > pdf.h - 15:
            pdf.add_page()
        x0, y0 = pdf.get_x(), pdf.get_y()
        for i, c in enumerate(cells):
            x = x0 + i * col_w
            pdf.set_xy(x, y0)
            pdf.multi_cell(col_w, line_h, c if c else ' ',
                           border=1, align='L')
        pdf.set_xy(x0, y0 + h)
    pdf.ln(2)


def render_code_block(pdf: PDF, lines: list[str]):
    pdf.ln(1)
    pdf.set_font('Courier', '', 9)
    pdf.set_fill_color(*C_CODEBG)
    pdf.set_text_color(*C_CODE)
    line_h = 4.5
    for ln in lines:
        pdf.cell(0, line_h, sanitize(ln), border=0, fill=True,
                 new_x='LMARGIN', new_y='NEXT')
    pdf.set_text_color(*C_BODY)
    pdf.ln(2)


def render_bullet(pdf: PDF, text: str, indent: float = 4):
    pdf.set_x(pdf.l_margin + indent)
    pdf.set_text_color(*C_BULLET)
    pdf.set_font('Helvetica', 'B', 11)
    pdf.write(5.5, '* ')
    render_inline(pdf, text, size=10.5)


def render_numbered(pdf: PDF, n: int, text: str):
    pdf.set_x(pdf.l_margin + 4)
    pdf.set_text_color(*C_BULLET)
    pdf.set_font('Helvetica', 'B', 11)
    pdf.write(5.5, f'{n}. ')
    render_inline(pdf, text, size=10.5)


def render_heading(pdf: PDF, level: int, text: str):
    pdf.ln(3)
    sizes = {1: 18, 2: 14, 3: 12}
    colors = {1: C_H1, 2: C_H2, 3: C_H3}
    pdf.set_font('Helvetica', 'B', sizes.get(level, 11))
    pdf.set_text_color(*colors.get(level, C_BODY))
    pdf.multi_cell(0, sizes.get(level, 11) * 0.55, sanitize(text))
    if level == 1:
        pdf.set_draw_color(*C_RULE)
        pdf.set_line_width(0.3)
        y = pdf.get_y() + 1
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(2)


def parse_table_block(block_lines: list[str]):
    """Parse a markdown table block. Returns (header_cells, rows) or None."""
    if len(block_lines) < 2:
        return None
    if not re.match(r'^\s*\|?[\s:|-]+\|?\s*$', block_lines[1]):
        return None
    def split_row(line):
        line = line.strip()
        if line.startswith('|'):
            line = line[1:]
        if line.endswith('|'):
            line = line[:-1]
        return [c.strip() for c in line.split('|')]
    header = split_row(block_lines[0])
    rows = [split_row(l) for l in block_lines[2:]]
    return header, rows


def main():
    md = MD_PATH.read_text(encoding='utf-8')
    lines = md.split('\n')

    pdf = PDF(orientation='P', unit='mm', format='A4')
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(left=18, top=18, right=18)
    pdf.add_page()

    # Title page header
    pdf.set_font('Helvetica', 'B', 20)
    pdf.set_text_color(*C_H1)
    pdf.multi_cell(0, 9, 'RL Design for 5G PCF as a\nPreemptive QoS Agent')
    pdf.ln(2)
    pdf.set_draw_color(*C_RULE)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(4)

    i = 0
    in_code = False
    code_buf: list[str] = []
    skipped_first_h1 = False

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()

        # code fence
        if line.strip().startswith('```'):
            if in_code:
                render_code_block(pdf, code_buf)
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_buf.append(raw)
            i += 1
            continue

        # blank
        if not line.strip():
            pdf.ln(2)
            i += 1
            continue

        # horizontal rule
        if re.match(r'^\s*-{3,}\s*$', line) or re.match(r'^\s*\*{3,}\s*$', line):
            pdf.ln(2)
            pdf.set_draw_color(*C_RULE)
            y = pdf.get_y()
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(3)
            i += 1
            continue

        # table detection: line starts with | and next line is separator
        if line.lstrip().startswith('|') and i + 1 < len(lines) and \
           re.match(r'^\s*\|?[\s:|-]+\|?\s*$', lines[i + 1]):
            block = [line]
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith('|'):
                block.append(lines[j])
                j += 1
            parsed = parse_table_block(block)
            if parsed:
                header, rows = parsed
                render_table(pdf, header, rows)
                i = j
                continue

        # headings
        m = re.match(r'^(#{1,6})\s+(.*)$', line)
        if m:
            level = len(m.group(1))
            text = m.group(2)
            # skip the very first H1 since we put it on the cover
            if level == 1 and not skipped_first_h1:
                skipped_first_h1 = True
                i += 1
                continue
            render_heading(pdf, level, text)
            i += 1
            continue

        # bullet
        mb = re.match(r'^(\s*)[-*]\s+(.*)$', line)
        if mb:
            indent = len(mb.group(1))
            render_bullet(pdf, mb.group(2), indent=4 + indent * 2)
            i += 1
            continue

        # numbered
        mn = re.match(r'^(\s*)(\d+)\.\s+(.*)$', line)
        if mn:
            render_numbered(pdf, int(mn.group(2)), mn.group(3))
            i += 1
            continue

        # paragraph
        render_inline(pdf, line)
        i += 1

    pdf.output(str(PDF_PATH))
    print(f'Wrote {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
