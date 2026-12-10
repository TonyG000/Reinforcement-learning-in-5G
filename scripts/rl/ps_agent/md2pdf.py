#!/usr/bin/env python3
"""Markdown note -> PDF (figures embedded, relative to the note's folder).
usage: md2pdf.py <note.md> [out.pdf]   (default: next to the note)"""
import os
import sys

import markdown
from weasyprint import HTML

CSS = """
@page { size: A4; margin: 16mm 14mm; @bottom-center { content: counter(page); font-size: 8pt; color: #52514e; } }
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.2pt; line-height: 1.38; color: #0b0b0b; }
h1 { font-size: 17pt; margin-bottom: 4pt; } h2 { font-size: 12.5pt; margin-top: 16pt; border-bottom: 1px solid #ccc; }
h3 { font-size: 10.5pt; } table { border-collapse: collapse; margin: 6pt 0; font-size: 7.6pt; width: 100%; }
th, td { border: 1px solid #c9c8c2; padding: 2.5pt 4pt; vertical-align: top; } th { background: #f1f0ec; }
code { font-size: 7.8pt; background: #f4f3ef; padding: 0 2pt; } img { width: 100%; margin-top: 8pt; }
em { color: #52514e; }
"""


def main(md_path, pdf=None):
    text = open(md_path).read()
    title = next((ln[2:].strip() for ln in text.splitlines() if ln.startswith("# ")), os.path.basename(md_path))
    html = markdown.markdown(text, extensions=["tables", "fenced_code"])
    pdf = pdf or os.path.splitext(md_path)[0] + ".pdf"
    HTML(string=f"<html><head><meta charset='utf-8'><title>{title}</title><style>{CSS}</style></head><body>{html}</body></html>",
         base_url=os.path.dirname(os.path.abspath(md_path))).write_pdf(pdf)
    print("wrote", pdf)


if __name__ == "__main__":
    main(*sys.argv[1:])
