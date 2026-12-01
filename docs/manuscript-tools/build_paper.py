"""Typeset paper.html into an A4 PDF that follows Lara_Manuscript.pdf's layout.

paper.html holds <div class="unit" data-number="roman|arabic|none"> blocks; each unit starts a new
page. Headings with id="..." are collected for the table of contents (two-pass layout).
"""
import re
import sys
import pymupdf as fitz

SRC, OUT = sys.argv[1], sys.argv[2]
A4 = fitz.paper_rect("a4")
LEFT, RIGHT, TOP, BOTTOM = 108, 72, 71, 72
WHERE = fitz.Rect(LEFT, TOP, A4.width - RIGHT, A4.height - BOTTOM)
FONTS = fitz.Archive("C:/Windows/Fonts")
import os
FONTS.add(os.path.dirname(os.path.abspath(__file__)))

CSS = """
@font-face {font-family: TNR; src: url(times.ttf);}
@font-face {font-family: TNR; src: url(timesbd.ttf); font-weight: bold;}
@font-face {font-family: TNR; src: url(timesi.ttf); font-style: italic;}
@font-face {font-family: TNR; src: url(timesbi.ttf); font-weight: bold; font-style: italic;}
* {font-family: TNR; font-size: 12pt;}
body {margin: 0;}
p {text-align: justify; line-height: 24pt; margin: 0; text-indent: 15pt;}
p.first, h1 + p, h2 + p, h3 + p, p.noindent {text-indent: 0;}
h1 {font-size: 17.2pt; font-weight: bold; margin: 0 0 22pt 0; line-height: 21pt;}
h2 {font-size: 14.3pt; font-weight: bold; margin: 16pt 0 10pt 0; line-height: 18pt;}
h3 {font-size: 12pt; font-weight: bold; margin: 12pt 0 6pt 0; line-height: 16pt;}
h2.top {margin-top: 0;}
ol, ul {margin: 0 0 0 0; padding-left: 22pt;}
li {text-align: justify; line-height: 24pt; margin: 0;}
.caption-label {font-weight: bold; margin: 14pt 0 0 0; line-height: 15pt; text-indent: 0;}
.caption-title {font-style: italic; margin: 0 0 8pt 0; line-height: 15pt; text-indent: 0; text-align: left;}
table {border-collapse: collapse; width: 100%; margin: 0 0 6pt 0;}
th {font-size: 11pt; font-weight: bold; text-align: left; border-top: 1pt solid black; border-bottom: 0.6pt solid black; padding: 3pt 4pt;}
td {font-size: 11pt; text-align: left; padding: 2.5pt 4pt; line-height: 13.5pt;}
td.r, th.r {text-align: right;}
tr.last td {border-bottom: 1pt solid black;}
.note {font-size: 11pt; line-height: 14pt; text-align: justify; margin: 2pt 0 14pt 0; text-indent: 0;}
.note i {font-size: 11pt;}
pre, .mono {font-family: monospace; font-size: 10pt; line-height: 13pt; margin: 4pt 0 12pt 18pt; text-indent: 0; text-align: left;}
.ref {text-indent: -36pt; margin-left: 36pt; text-align: left; line-height: 24pt;}
.center {text-align: center; text-indent: 0;}
.title {text-align: center; font-size: 15.9pt; line-height: 40pt; text-indent: 0;}
.byline {text-align: center; line-height: 17pt; text-indent: 0;}
.toc {text-indent: 0; text-align: left; line-height: 24pt;}
.toc1 {font-weight: bold;}
.toc2 {padding-left: 22pt;}
.toc3 {padding-left: 44pt;}
.fig {text-align: center; margin: 4pt 0 10pt 0; text-indent: 0;}
"""

src = open(SRC, encoding="utf-8").read()
units = re.findall(r'<div class="unit" data-number="(\w+)"(?: data-vcenter="(\w+)")?>(.*?)</div><!--/unit-->', src, re.S)
TOC_TOKEN = "<!--TOC-->"
BOTTOMS = {}


def layout(units_html, toc_pages, breaks=frozenset()):
    """Lay out every unit; return (pdf bytes, page_kinds, heading_pages)."""
    buf = fitz.open()
    kinds, heads, seen = [], {}, {}
    BOTTOMS.clear()
    import io
    out = io.BytesIO()
    writer = fitz.DocumentWriter(out)
    for kind, vcenter, body in units_html:
        if TOC_TOKEN in body:
            body = body.replace(TOC_TOKEN, toc_html(toc_pages))
        body = re.sub(r"\{\{(\w+)\}\}", lambda m: str(toc_pages.get(m.group(1), "00")), body)
        if breaks:
            fixed = [p for p in re.split(r'(?=<(?:p|h2|h3)\b[^>]*\bid="(?:%s)")' % "|".join(sorted(breaks)), body) if p.strip()]
        else:
            fixed = [body]
        for part in fixed:
          story = fitz.Story(html=part, user_css=CSS, archive=FONTS)
          more = 1
          while more:
            start_page = len(kinds)
            where = WHERE
            if vcenter:
                # measure height and center vertically (title page)
                pass
            dev = writer.begin_page(A4)
            more, filled = story.place(where)
            def rec(pos):
                if pos.id:
                    seen.setdefault(pos.id, set()).add(pos.page_no)
                    if pos.rect[3] > WHERE.y1 + 0.5:
                        seen[pos.id].add(pos.page_no + 1)  # runs past the page bottom
                if pos.id and pos.open_close & 1:
                    heads.setdefault(pos.id, (pos.page_no, pos.text))
                if pos.id and pos.open_close & 2:
                    BOTTOMS[pos.id] = pos.rect[3]
            story.element_positions(rec, {"page_no": start_page})
            if vcenter:
                filled = fitz.Rect(filled); shift = (where.height - (filled.y1 - where.y0)) / 2 - 40
                story.draw(dev, fitz.Matrix(1, 0, 0, 1, 0, max(shift, 0)))
            else:
                story.draw(dev)
            writer.end_page()
            kinds.append(kind)
    writer.close()
    return out.getvalue(), kinds, heads, seen


def page_labels(kinds):
    labels, r, a = [], 0, 0
    for k in kinds:
        if k == "arabic":
            a += 1; labels.append(str(a))
        else:
            r += 1; labels.append(roman(r) if k == "roman" else "")
    return labels


def roman(n):
    vals = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
    s = ""
    for v, sym in vals:
        while n >= v:
            s += sym; n -= v
    return s


TOC_ENTRIES = []  # (level, id, text) filled from source headings


def toc_html(pages):
    rows = []
    for level, hid, text in TOC_ENTRIES:
        page = pages.get(hid, "")
        cls = f"toc toc{level}"
        bold = "font-weight:bold;" if level == 1 else ""
        top = "padding-top:6pt;" if level == 1 and rows else ""
        rows.append(f'<tr><td style="font-size:12pt;line-height:16pt;{top}padding-left:{[0,0,22,44][level]}pt;padding-right:6pt;{bold}">{text}</td>'
                    f'<td style="font-size:12pt;line-height:16pt;{top}text-align:right;padding-right:0;{bold}">{page}</td></tr>')
    return '<table style="width:100%;">' + "".join(rows) + "</table>"


for m in re.finditer(r'<h([123]) id="([^"]+)"[^>]*>(.*?)</h\1>', src, re.S):
    level, hid, text = int(m.group(1)), m.group(2), re.sub(r"<[^>]+>", "", m.group(3)).strip()
    if m.group(0).find('data-notoc') == -1:
        TOC_ENTRIES.append((level, hid, text))
# TOC cells use 12pt with 24pt rows
CAPTIONS = re.findall(r'<p class="caption-label" id="(\w+)">', src)
HEADS = re.findall(r'<h[23] id="(\w+)"', src)


def owner_of(hid):
    """Break before a directly preceding h2 so it stays with its first h3."""
    m = re.search(r'<h2 id="(\w+)"[^>]*>(?:(?!</h2>).)*</h2>\s*<h3 id="%s"' % hid, src, re.S)
    return m.group(1) if m else hid


breaks = set()
while True:
    _pdf, kinds, heads, seen = layout(units, {}, breaks)
    todo = []
    for c in CAPTIONS:
        end = c + "_end" if c + "_end" in seen else c + "_t"
        if c not in breaks and seen.get(c) and max(seen.get(end, {0})) != min(seen[c]):
            todo.append(c)
    for h in HEADS:
        y1 = BOTTOMS.get(h)
        if y1 is not None and y1 > WHERE.y1 - 52 and owner_of(h) not in breaks:
            todo.append(owner_of(h))
    if not todo:
        break
    print("break before:", todo[0]); breaks.add(todo[0])
labels = page_labels(kinds)
pages = {hid: labels[p] for hid, (p, _) in heads.items()}
pdf_bytes, kinds2, heads2, _ = layout(units, pages, breaks)
assert kinds2 == kinds, "TOC changed pagination; rerun"
labels = page_labels(kinds2)

doc = fitz.open("pdf", pdf_bytes)
for i, page in enumerate(doc):
    if labels[i]:
        w = fitz.get_text_length(labels[i], fontname="tiro", fontsize=12)
        page.insert_font(fontname="TNR", fontfile="C:/Windows/Fonts/times.ttf")
        w = fitz.Font(fontfile="C:/Windows/Fonts/times.ttf").text_length(labels[i], 12)
        page.insert_text(((A4.width - w) / 2 + (LEFT - RIGHT) / 2, 802), labels[i], fontname="TNR", fontsize=12)
doc.set_page_labels([])
doc.set_metadata({"title": "CalCipher", "author": "Bryan Melvin A. Lara; Deshny Anielle P. Sahagon"})
doc.save(OUT, garbage=3, deflate=True)
print("pages", len(doc), "labels", labels)
