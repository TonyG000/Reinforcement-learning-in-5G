#!/usr/bin/env python3
"""results.md -> results.pdf (figures embedded), and copies of both into the thesis vault.

usage: python3 make_pdf.py
"""
import os
import re
import shutil

import markdown
from weasyprint import HTML

import common as Q

TITLE = "Queueing theory vs simulator — experiments E1–E7"
VAULT = os.path.join(Q.ROOT, "waterloo 5g thesis", "Packet scheduler study")
CSS = """
@page { size: A4; margin: 16mm 14mm; @bottom-center { content: counter(page); font-size: 8pt; color: #52514e; } }
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.2pt; line-height: 1.38; color: #0b0b0b; }
h1 { font-size: 17pt; margin-bottom: 4pt; } h2 { font-size: 12.5pt; margin-top: 16pt; border-bottom: 1px solid #ccc; }
h3 { font-size: 10.5pt; } table { border-collapse: collapse; margin: 6pt 0; font-size: 8pt; width: 100%; }
th, td { border: 1px solid #c9c8c2; padding: 2.5pt 4pt; vertical-align: top; } th { background: #f1f0ec; }
code { font-size: 8pt; background: #f4f3ef; padding: 0 2pt; } img { width: 100%; margin-top: 8pt; }
em { color: #52514e; } hr { border: 0; border-top: 1px solid #ddd; }
"""


def main():
    md_path = os.path.join(Q.OUT, "results.md")
    text = open(md_path).read()
    html = markdown.markdown(text, extensions=["tables", "fenced_code"])
    doc = f"<html><head><meta charset='utf-8'><title>{TITLE}</title><style>{CSS}</style></head><body>{html}</body></html>"
    pdf = os.path.join(Q.OUT, "results.pdf")
    HTML(string=doc, base_url=Q.OUT).write_pdf(pdf)
    print("wrote", pdf)
    # vault copies: the .md with its figures in a sub-folder, and the PDF
    fig_dir = os.path.join(VAULT, "Queueing theory vs simulator — figures")
    os.makedirs(fig_dir, exist_ok=True)
    for f in os.listdir(Q.OUT):
        if f.endswith(".png"):
            shutil.copy2(os.path.join(Q.OUT, f), fig_dir)
    vtext = re.sub(r"\]\((fig_[a-z_]+\.png)\)", lambda m: f"](<Queueing theory vs simulator — figures/{m.group(1)}>)", text)
    vtext += ("\n\n---\nSource: `results/pktsched/qtheory/` (CSVs, predictions.json, run_log.txt) and scripts "
              "`scripts/rl/qtheory/` on branch pipeline-freeze-2026-09.\n")
    open(os.path.join(VAULT, TITLE + ".md"), "w").write(vtext)
    shutil.copy2(pdf, os.path.join(VAULT, TITLE + ".pdf"))
    print("copied to", VAULT)


if __name__ == "__main__":
    main()
