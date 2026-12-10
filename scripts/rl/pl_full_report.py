#!/usr/bin/env python3
"""pl_full_report.py — renders results/FULL_REPORT.md to .html and .pdf (same style as EXPLAINED.pdf).

    python3 pl_full_report.py
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import markdown
from pl_config import ROOT
from pl_explained import CSS

R = os.path.join(ROOT, "results")


def main():
    md = open(os.path.join(R, "FULL_REPORT.md")).read()
    html = markdown.markdown(md, extensions=["tables", "fenced_code"])
    css = CSS + "img { max-width: 100%; } pre { font-size: 7.8pt; background: #f6f8fb; padding: 6pt; }"
    doc = (f"<!doctype html><html><head><meta charset='utf-8'><title>Downlink pipeline: full report</title>"
           f"<style>{css}</style></head><body>{html}</body></html>")
    open(os.path.join(R, "FULL_REPORT.html"), "w").write(doc)
    from weasyprint import HTML
    HTML(string=doc, base_url=R).write_pdf(os.path.join(R, "FULL_REPORT.pdf"))
    print("wrote results/FULL_REPORT.html, .pdf")


if __name__ == "__main__":
    main()
