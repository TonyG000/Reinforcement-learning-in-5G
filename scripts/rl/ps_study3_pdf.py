#!/usr/bin/env python3
"""ps_study3_pdf.py — assembles results/pktsched/v3/REPORT_V3.pdf from text_report.md, text_method.md and the generated parts"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import markdown
from pl_explained import CSS
V3 = os.path.join(HERE, "..", "..", "results", "pktsched", "v3")
t = open(os.path.join(V3, "text_report.md")).read()
parts = {"method": open(os.path.join(V3, "text_method.md")).read()}
for f in os.listdir(os.path.join(V3, "parts")):
    if f.endswith(".md"):
        parts[f[:-3]] = open(os.path.join(V3, "parts", f)).read()
t = re.sub(r"\{(\w+)\}", lambda m: parts.get(m.group(1), m.group(0)), t)
out = []
for ln in t.split("\n"):
    item = re.match(r"\s*(- |\d+\. )", ln)
    if item and out and out[-1].strip() and not re.match(r"\s*(- |\d+\. )", out[-1]) and not out[-1].startswith("  "):
        out.append("")
    out.append(ln)
t = "\n".join(out)
open(os.path.join(V3, "REPORT_V3.md"), "w").write(t)
html = markdown.markdown(t, extensions=["tables"])
css = CSS + " table{font-size:6.6pt;border-collapse:collapse} td,th{border:1px solid #d5d9e0;padding:2px 3px;vertical-align:top} img{max-width:100%}"
doc = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>"
from weasyprint import HTML
HTML(string=doc, base_url=V3).write_pdf(os.path.join(V3, "REPORT_V3.pdf"))
print("wrote", os.path.join(V3, "REPORT_V3.pdf"))
