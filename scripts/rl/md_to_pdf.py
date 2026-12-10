#!/usr/bin/env python3
"""md_to_pdf.py <file.md> — render a report Markdown file (tables, code, images relative to it) to an A4 PDF next to it."""
import os, sys
import markdown, weasyprint
src = os.path.abspath(sys.argv[1]); base = os.path.dirname(src)
body = markdown.markdown(open(src, encoding="utf-8").read(), extensions=["tables", "fenced_code", "toc", "sane_lists"])
css = """
@page { size: A4; margin: 18mm 16mm; @bottom-center { content: counter(page) " / " counter(pages); font: 9pt sans-serif; color: #777; } }
body { font-family: "DejaVu Serif", Georgia, serif; font-size: 10.5pt; line-height: 1.5; color: #1a1e22; }
h1 { font-family: "DejaVu Sans", sans-serif; font-size: 22pt; line-height: 1.15; margin: 0 0 6pt; }
h2 { font-family: "DejaVu Sans", sans-serif; font-size: 15pt; margin: 20pt 0 6pt; color: #1c6a86; page-break-after: avoid; }
h3 { font-family: "DejaVu Sans", sans-serif; font-size: 12pt; margin: 14pt 0 4pt; page-break-after: avoid; }
p, li { margin: 4pt 0; } a { color: #1c6a86; text-decoration: none; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 8.8pt; background: #eef0ee; padding: 0 2pt; }
pre { background: #f3f4f2; border: 1px solid #dde1e0; padding: 8pt; font-size: 7.4pt; line-height: 1.3; white-space: pre; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: inherit; }
blockquote { border-left: 3pt solid #1c6a86; background: #e2eff3; margin: 8pt 0; padding: 4pt 10pt; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; font-family: "DejaVu Sans", sans-serif; font-size: 8.6pt; margin: 8pt 0; page-break-inside: avoid; }
th, td { border-bottom: 1px solid #dde1e0; padding: 4pt 5pt; text-align: left; vertical-align: top; } th { border-bottom: 1.5pt solid #4a5058; }
img { max-width: 100%; display: block; margin: 8pt auto 2pt; page-break-inside: avoid; }
hr { border: 0; border-top: 1px solid #dde1e0; margin: 14pt 0; }
"""
out = os.path.splitext(src)[0] + ".pdf"
weasyprint.HTML(string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{body}</body></html>", base_url=base).write_pdf(out)
print("wrote", out)
