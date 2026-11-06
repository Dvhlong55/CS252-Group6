"""Render submission Markdown to A4 PDF with local images and page numbers."""

import json
import re
from html import escape, unescape
from pathlib import Path

import fitz
import markdown
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "lab04/25125051_Lab04"
TEMP = ROOT / ".cache/lab04/pdf"
CSS = """
@page {size:A4; margin:18mm 16mm 18mm;}
body {font-family:Arial,sans-serif; font-size:10.2pt; line-height:1.5; color:#20334a;}
h1 {font-size:27pt; line-height:1.15; color:#12344c; margin:15mm 0 8mm;}
h2 {font-size:19pt; line-height:1.2; color:#075a50; margin:0 0 5mm; break-before:page;}
h1+h2 {break-before:auto;}
h3 {font-size:12pt; break-after:avoid;}
p {orphans:3; widows:3; margin:0 0 3.3mm;}
a {color:#14668a; text-decoration:none; overflow-wrap:anywhere;}
code {font-family:monospace; font-size:8pt; overflow-wrap:anywhere;}
pre {white-space:pre-wrap; overflow-wrap:anywhere; background:#f1f5f8; padding:3mm; font-size:8pt; line-height:1.35;}
table {border-collapse:collapse; table-layout:fixed; width:100%; font-size:8pt; line-height:1.35; margin:4mm 0;}
th {background:#e8f2f0; text-align:left; color:#164a43;}
th,td {border:0.25mm solid #ccd9df; padding:2mm; vertical-align:top; overflow-wrap:anywhere;}
tr {break-inside:avoid;} thead {display:table-header-group;}
img {display:block; max-width:100%; width:auto; height:auto; max-height:170mm; margin:4mm auto 6mm; object-fit:contain;}
figure {margin:4mm 0 6mm; break-inside:avoid;}
figure img {margin:0 auto 2mm;}
figcaption {font-size:8.5pt; color:#485e6e; line-height:1.35;}
body.declaration h2 {break-before:auto; margin-top:8mm;}
blockquote {border-left:1mm solid #6ba399; padding-left:4mm; color:#485e6e;}
ul {padding-left:5mm;} li {margin-bottom:2mm;}
"""


def render():
    TEMP.mkdir(parents=True, exist_ok=True)
    files = [
        PACKAGE / "03_development_report/Lab04_Report_25125051.md",
        PACKAGE / "05_ai_declaration/AI_Usage_Declaration_Lab04_25125051.md",
    ]
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for source in files:
            html = markdown.markdown(
                source.read_text(), extensions=["tables", "fenced_code", "sane_lists"]
            )

            def local_image(match):
                return 'src="' + (source.parent / match[1]).resolve().as_uri() + '"'

            html = re.sub(r'src="([^":]+)"', local_image, html)

            def captioned_image(match):
                tag = match[1]
                caption = re.search(r'alt="([^"]*)"', tag)
                label = escape(unescape(caption[1])) if caption else ""
                return f"<figure>{tag}<figcaption>{label}</figcaption></figure>"

            html = re.sub(r"<p>(<img\b[^>]+>)</p>", captioned_image, html)
            target = TEMP / (source.stem + ".html")
            body_class = "declaration" if "Declaration" in source.stem else "report"
            target.write_text(
                '<!doctype html><html lang="en"><head><meta charset="utf-8"><style>'
                + CSS
                + f'</style></head><body class="{body_class}">'
                + html
                + "</body></html>"
            )
            page.goto(target.as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            assert page.locator("img").evaluate_all(
                "(imgs)=>imgs.every(i=>i.complete && i.naturalWidth>0)"
            )
            output = source.with_suffix(".pdf")
            page.pdf(
                path=str(output),
                format="A4",
                print_background=True,
                display_header_footer=True,
                header_template="<span></span>",
                footer_template='<div style="width:100%;font-size:8px;color:#65758b;text-align:center">Nguyễn Thái Bảo · 25125051 · Lab04 &nbsp; | &nbsp; <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
                margin={
                    "top": "18mm",
                    "bottom": "18mm",
                    "left": "16mm",
                    "right": "16mm",
                },
            )
            doc = fitz.open(output)
            images = sum(len(pg.get_images()) for pg in doc)
            expected = len(re.findall(r"!\[[^\]]*\]\(", source.read_text()))
            assert images >= expected, (images, expected)
            for index, pg in enumerate(doc):
                pg.get_pixmap(matrix=fitz.Matrix(0.85, 0.85)).save(
                    TEMP / f"{source.stem}-{index + 1:02}.png"
                )
            results.append(
                {
                    "file": str(output.relative_to(ROOT)),
                    "pages": len(doc),
                    "images": images,
                    "referenced_images": expected,
                }
            )
            print(results[-1])
        browser.close()
    (PACKAGE / "03_development_report/evidence/pdf_validation.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )


if __name__ == "__main__":
    render()
