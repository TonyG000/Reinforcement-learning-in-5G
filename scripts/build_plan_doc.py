#!/usr/bin/env python3
"""build_plan_doc.py — render a Markdown plan to DOCX + PDF (LibreOffice headless).

    python3 scripts/build_plan_doc.py report/next_phase_plan_v2.md [outdir]

Markdown -> HTML (python-markdown, tables) -> soffice --convert-to docx / pdf.
Raw <p class="title|subtitle|meta|cap"> blocks in the markdown are styled here."""
import os, pathlib, subprocess, sys, tempfile
import markdown

CSS = """
body { font-family: 'Liberation Serif', 'Times New Roman', serif; font-size: 11pt; line-height: 1.32; }
p.title { text-align: center; font-size: 20pt; font-weight: bold; margin: 28pt 0 4pt 0; }
p.subtitle { text-align: center; font-size: 15pt; margin: 0 0 6pt 0; }
p.meta { text-align: center; font-size: 10.5pt; margin: 0; }
h2 { font-size: 14pt; margin: 18pt 0 6pt 0; }
h3 { font-size: 12pt; margin: 14pt 0 4pt 0; }
p { margin: 0 0 7pt 0; text-align: justify; }
li { margin-bottom: 4pt; text-align: justify; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 2pt 0; font-size: 9.5pt; }
th, td { border: 1px solid #777; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #e8e8e8; }
p.cap { text-align: center; font-size: 9.5pt; font-style: italic; margin: 2pt 0 12pt 0; }
"""


def main():
    src = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else src.parent
    body = markdown.markdown(src.read_text(encoding="utf-8"), extensions=["tables", "sane_lists"])
    html = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{src.stem}</title>'
            f'<style>{CSS}</style></head><body>{body}</body></html>')
    with tempfile.TemporaryDirectory() as td:
        h = pathlib.Path(td) / (src.stem + ".html")
        h.write_text(html, encoding="utf-8")
        (out / (src.stem + ".html")).write_text(html, encoding="utf-8")
        prof = pathlib.Path(td) / "lo_profile"
        for fmt in ("docx:MS Word 2007 XML", "pdf:writer_pdf_Export"):
            cmd = ["soffice", f"-env:UserInstallation=file://{prof}", "--headless",
                   "--infilter=HTML (StarWriter)", "--convert-to", fmt, "--outdir", str(out), str(h)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
            if r.returncode != 0:
                print(r.stdout, r.stderr, file=sys.stderr); sys.exit(r.returncode)
    for ext in (".docx", ".pdf", ".html"):
        f = out / (src.stem + ext)
        print(f"{f}  {f.stat().st_size/1024:.0f} KB" if f.exists() else f"MISSING {f}")


if __name__ == "__main__":
    main()
