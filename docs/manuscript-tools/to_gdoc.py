"""Convert paper2.html into Google Docs batchUpdate requests (text + styles; tables done later)."""
import html
import json
import re
import sys

SRC, OUT, TABLES_OUT = sys.argv[1], sys.argv[2], sys.argv[3]
src = open(SRC, encoding="utf-8").read()

blocks = []  # (kind, segments[(text, bold, italic)]) ; kind in TITLE BYLINE H1 H2 BODY LI CAPLABEL CAPTITLE NOTE PRE REF
tables = []  # rows lists, attached to the preceding CAPTITLE block index


def segments(fragment):
    """Split inline HTML into (text, bold, italic) runs."""
    fragment = fragment.replace("<br/>", " ").replace("\n", " ")
    out, bold, italic = [], False, False
    for tok in re.split(r"(</?[bi]>|<[^>]+>)", fragment):
        if tok in ("<b>", "</b>", "<i>", "</i>"):
            if tok == "<b>": bold = True
            elif tok == "</b>": bold = False
            elif tok == "<i>": italic = True
            else: italic = False
        elif tok.startswith("<"):
            continue
        elif tok:
            text = html.unescape(tok).replace(" ", " ")
            out.append([text, bold, italic])
    # collapse whitespace across runs
    joined = []
    for t, b, i in out:
        t = re.sub(r"\s+", " ", t)
        joined.append([t, b, i])
    if joined:
        joined[0][0] = joined[0][0].lstrip()
        joined[-1][0] = joined[-1][0].rstrip()
    return [tuple(s) for s in joined if s[0]]


units = re.findall(r'<div class="unit"[^>]*>(.*?)</div><!--/unit-->', src, re.S)
for unit in units:
    if "<!--TOC-->" in unit:
        continue  # Google Docs builds its own table of contents
    pos = 0
    pattern = re.compile(r'<(p|h1|h2|ol|table|pre)\b([^>]*)>(.*?)</\1>', re.S)
    for m in pattern.finditer(unit):
        tag, attrs, inner = m.group(1), m.group(2), m.group(3)
        cls = re.search(r'class="([^"]+)"', attrs)
        cls = cls.group(1) if cls else ""
        if tag == "h1":
            text = re.sub(r"^(\d+\.)\s+", r"\1 ", html.unescape(re.sub(r"<[^>]+>", "", inner)).replace(" ", " "))
            blocks.append(("H1", [(re.sub(r"\s+", " ", text).strip(), True, False)]))
        elif tag == "h2":
            text = html.unescape(re.sub(r"<[^>]+>", "", inner)).replace(" ", " ")
            blocks.append(("H2", [(re.sub(r"\s+", " ", text).strip(), True, False)]))
        elif tag == "ol":
            for li in re.findall(r"<li>(.*?)</li>", inner, re.S):
                blocks.append(("LI", segments(li)))
            blocks.append(("ENDLIST", []))
        elif tag == "table":
            rows = []
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", inner, re.S):
                cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)
                rows.append([re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", c)).replace(" ", " ")).strip() for c in cells])
            tables.append({"after_block": len(blocks) - 1, "rows": rows})
        elif tag == "pre":
            for line in html.unescape(inner).split("\n"):
                blocks.append(("PRE", [(line, False, False)]))
        else:
            kind = {"title": "TITLE", "byline": "BYLINE", "caption-label": "CAPLABEL", "caption-title": "CAPTITLE",
                    "note": "NOTE", "ref": "REF"}.get(cls, "BODY")
            blocks.append((kind, segments(inner)))

blocks = [b for b in blocks if b[0] != "ENDLIST" or True]

# Build the text and requests.
text_parts, paras = [], []  # paras: (kind, start, end_including_newline, segments)
idx = 1
list_runs, current = [], None
for n, (kind, segs) in enumerate(blocks):
    if kind == "ENDLIST":
        if current: list_runs.append(current); current = None
        continue
    t = "".join(s[0] for s in segs)
    start = idx
    end = start + len(t) + 1  # newline
    paras.append((kind, start, end, segs, n))
    text_parts.append(t)
    idx = end
    if kind == "LI":
        current = (current[0], end) if current else (start, end)
full_text = "\n".join(text_parts)
body_end = idx  # one past the final newline

reqs = [{"insertText": {"location": {"index": 1}, "text": full_text}}]


reqs.append({"updateParagraphStyle": {"range": {"startIndex": 1, "endIndex": body_end},
             "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "fields": "namedStyleType"}})
reqs.append({"updateParagraphStyle": {"range": {"startIndex": 1, "endIndex": body_end},
             "paragraphStyle": {"alignment": "JUSTIFIED", "lineSpacing": 200, "indentFirstLine": {"magnitude": 18, "unit": "PT"},
                                "indentStart": {"magnitude": 0, "unit": "PT"}, "keepWithNext": False, "pageBreakBefore": False,
                                "spaceAbove": {"magnitude": 0, "unit": "PT"}, "spaceBelow": {"magnitude": 0, "unit": "PT"}},
             "fields": "alignment,lineSpacing,indentFirstLine,indentStart,keepWithNext,pageBreakBefore,spaceAbove,spaceBelow"}})
# The font goes AFTER the named-style reset above: applying NORMAL_TEXT clears earlier text styles.
reqs.append({"updateTextStyle": {"range": {"startIndex": 1, "endIndex": body_end - 1},
             "textStyle": {"weightedFontFamily": {"fontFamily": "Times New Roman"}, "fontSize": {"magnitude": 12, "unit": "PT"},
                           "bold": False, "italic": False},
             "fields": "weightedFontFamily,fontSize,bold,italic"}})


def pstyle(start, end, style, fields):
    reqs.append({"updateParagraphStyle": {"range": {"startIndex": start, "endIndex": end}, "paragraphStyle": style, "fields": fields}})


def tstyle(start, end, style, fields):
    if end > start:
        reqs.append({"updateTextStyle": {"range": {"startIndex": start, "endIndex": end}, "textStyle": style, "fields": fields}})


PT = lambda v: {"magnitude": v, "unit": "PT"}
prev_kind = None
first_h1_done = False
for kind, start, end, segs, n in paras:
    if kind in ("H1", "H2"):
        pstyle(start, end, {"namedStyleType": "HEADING_1" if kind == "H1" else "HEADING_2"}, "namedStyleType")
        props = {"keepWithNext": True, "alignment": "START", "lineSpacing": 115,
                 "spaceAbove": PT(0 if kind == "H1" else 16), "spaceBelow": PT(18 if kind == "H1" else 10)}
        fields = "keepWithNext,alignment,lineSpacing,spaceAbove,spaceBelow"
        if kind == "H1":
            props["pageBreakBefore"] = True; fields += ",pageBreakBefore"
        pstyle(start, end, props, fields)
        tstyle(start, end - 1, {"bold": True, "fontSize": PT(17 if kind == "H1" else 14),
                                "weightedFontFamily": {"fontFamily": "Times New Roman"},
                                "foregroundColor": {"color": {"rgbColor": {"red": 0, "green": 0, "blue": 0}}}},
               "bold,fontSize,weightedFontFamily,foregroundColor")
    elif kind == "TITLE":
        pstyle(start, end, {"alignment": "CENTER", "lineSpacing": 200, "spaceAbove": PT(220), "spaceBelow": PT(24)},
               "alignment,lineSpacing,spaceAbove,spaceBelow")
        tstyle(start, end - 1, {"fontSize": PT(16)}, "fontSize")
    elif kind == "BYLINE":
        pstyle(start, end, {"alignment": "CENTER", "lineSpacing": 115, "spaceBelow": PT(4)}, "alignment,lineSpacing,spaceBelow")
    elif kind in ("BODY",):
        if prev_kind in ("H1", "H2", "PRE", "NOTE", "CAPTITLE"):
            pstyle(start, end, {"indentFirstLine": PT(0)}, "indentFirstLine")
    elif kind == "LI":
        pass
    elif kind == "CAPLABEL":
        pstyle(start, end, {"alignment": "START", "lineSpacing": 115, "spaceAbove": PT(14), "spaceBelow": PT(0), "keepWithNext": True},
               "alignment,lineSpacing,spaceAbove,spaceBelow,keepWithNext")
        tstyle(start, end - 1, {"bold": True}, "bold")
    elif kind == "CAPTITLE":
        pstyle(start, end, {"alignment": "START", "lineSpacing": 115, "spaceBelow": PT(6), "keepWithNext": True},
               "alignment,lineSpacing,spaceBelow,keepWithNext")
        tstyle(start, end - 1, {"italic": True}, "italic")
    elif kind == "NOTE":
        pstyle(start, end, {"alignment": "JUSTIFIED", "lineSpacing": 115, "spaceAbove": PT(4), "spaceBelow": PT(14)},
               "alignment,lineSpacing,spaceAbove,spaceBelow")
        tstyle(start, end - 1, {"fontSize": PT(11)}, "fontSize")
    elif kind == "PRE":
        pstyle(start, end, {"alignment": "START", "lineSpacing": 100, "indentStart": PT(18), "indentFirstLine": PT(18),
                            "spaceAbove": PT(0), "spaceBelow": PT(0)},
               "alignment,lineSpacing,indentStart,indentFirstLine,spaceAbove,spaceBelow")
        tstyle(start, end - 1, {"weightedFontFamily": {"fontFamily": "Courier New"}, "fontSize": PT(10)}, "weightedFontFamily,fontSize")
    elif kind == "REF":
        pstyle(start, end, {"alignment": "START", "lineSpacing": 200, "indentStart": PT(36), "indentFirstLine": PT(0)},
               "alignment,lineSpacing,indentStart,indentFirstLine")
    # inline bold / italic runs
    if kind not in ("H1", "H2", "CAPLABEL", "CAPTITLE"):
        pos = start
        for t, b, i in segs:
            if b: tstyle(pos, pos + len(t), {"bold": True}, "bold")
            if i: tstyle(pos, pos + len(t), {"italic": True}, "italic")
            pos += len(t)
    prev_kind = kind

# space after the last PRE line, before following body text
pre_ends = [p for p in paras if p[0] == "PRE"]
if pre_ends:
    last = pre_ends[-1]
    pstyle(last[1], last[2], {"spaceBelow": PT(12)}, "spaceBelow")
# abstract heading: page break is already set (H1). Numbered lists, each its own list.
for s, e in list_runs:
    reqs.append({"createParagraphBullets": {"range": {"startIndex": s, "endIndex": e}, "bulletPreset": "NUMBERED_DECIMAL_ALPHA_ROMAN"}})

# merge identical consecutive paragraph-style requests on adjacent ranges
merged = []
for r in reqs:
    if merged and "updateParagraphStyle" in r and "updateParagraphStyle" in merged[-1]:
        a, b = merged[-1]["updateParagraphStyle"], r["updateParagraphStyle"]
        if a["paragraphStyle"] == b["paragraphStyle"] and a["fields"] == b["fields"] and a["range"]["endIndex"] == b["range"]["startIndex"]:
            a["range"]["endIndex"] = b["range"]["endIndex"]; continue
    merged.append(r)
reqs = merged
json.dump({"requests": reqs}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
# where tables go: after the CAPTITLE paragraph that precedes each table
table_specs = []
para_by_block = {p[4]: p for p in paras}
for t in tables:
    cap = para_by_block[t["after_block"]]
    table_specs.append({"caption_text": "".join(s[0] for s in cap[3]), "rows": t["rows"]})
json.dump(table_specs, open(TABLES_OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("paragraphs", len(paras), "requests", len(reqs), "chars", len(full_text), "tables", [len(t["rows"]) for t in tables], "lists", len(list_runs))
