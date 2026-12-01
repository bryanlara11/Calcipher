"""Figure 1: offline catalog construction and online request handling in CalCipher."""
import pymupdf as fitz

W, H = 415, 405
doc = fitz.open()
page = doc.new_page(width=W, height=H)
page.insert_font(fontname="TR", fontfile="C:/Windows/Fonts/times.ttf")
page.insert_font(fontname="TB", fontfile="C:/Windows/Fonts/timesbd.ttf")
page.insert_font(fontname="TI", fontfile="C:/Windows/Fonts/timesi.ttf")
BLACK, GREY = (0, 0, 0), (0.93, 0.93, 0.93)


def box(x, y, w, h, title, sub=None, fill=None):
    r = fitz.Rect(x, y, x + w, y + h)
    page.draw_rect(r, color=BLACK, fill=fill, width=0.7)
    text = title if sub is None else title + "\n" + sub
    rc = page.insert_textbox(fitz.Rect(r.x0 + 3, r.y0 + 3, r.x1 - 3, r.y1 - 2), title, fontname="TB", fontsize=8.6, align=1)
    if sub:
        lines = title.count("\n") + 1
        page.insert_textbox(fitz.Rect(r.x0 + 3, r.y0 + 3 + 10.5 * lines, r.x1 - 3, r.y1 - 2), sub, fontname="TR", fontsize=7.8, align=1)
    return r


def arrow(p, q):
    p, q = fitz.Point(p), fitz.Point(q)
    page.draw_line(p, q, color=BLACK, width=0.7)
    v = (q - p) / abs(q - p)
    n = fitz.Point(-v.y, v.x)
    a, b = q - v * 5 + n * 2.6, q - v * 5 - n * 2.6
    page.draw_polyline([a, q, b], color=BLACK, fill=BLACK, width=0.5, closePath=True)


# Column headings
page.insert_textbox(fitz.Rect(0, 2, 190, 16), "Offline: building the catalog", fontname="TI", fontsize=9.5, align=1)
page.insert_textbox(fitz.Rect(212, 2, W, 16), "Online: answering a request", fontname="TI", fontsize=9.5, align=1)

LX, LW, RX, RW, BH, GAP = 10, 170, 220, 190, 40, 14
left = [
    ("Brand selection", "brands observed on @anongcaloriesnito"),
    ("Source collection", "official tables, community pages,\nmanual intake; OCR pilot on images"),
    ("Normalization and provenance", "nulls kept, ranges as bounds,\nsource URLs per field"),
    ("Human review gate", "pending by default; approval needs a\nreceipt bound to the dataset hash"),
    ("Load", "context string, 768-dim embedding,\nidempotent upsert, branch rematch"),
]
y = 22
lrects = []
for t, s in left:
    lrects.append(box(LX, y, LW, BH, t, s))
    y += BH + GAP
db = box(LX, y, LW, 46, "PostgreSQL + pgvector", "nutrition_catalog, osm_branch_cache,\noverpass_fetch_log, meal_ratings", fill=GREY)
for a, b in zip(lrects, lrects[1:] + [db]):
    arrow((a.x0 + LW / 2, a.y1), (b.x0 + LW / 2, b.y0))

right = [
    ("Message, filters, map pin", None),
    ("Sanitize", "NFKC, strip controls, 500 chars, flags"),
    ("Parse to SearchConstraints", "regex always; Gemini optional, merged"),
    ("Feasibility check", "min above max or 4P + 4C + 9F > cap → 422"),
    ("Route", "greeting · unstored nutrient · fact\nquestion · catalog-wide · “near me”"),
]
y = 22
rrects = []
for t, s in right:
    h = 26 if s is None else (BH if "\n" in s else 32)
    rrects.append(box(RX, y, RW, h, t, s))
    y += h + 11
for a, b in zip(rrects, rrects[1:]):
    arrow((a.x0 + RW / 2, a.y1), (b.x0 + RW / 2, b.y0))
route = rrects[-1]
y += 4
cw = (RW - 8) / 2
cat = box(RX, y, cw, 62, "Catalog-wide SQL", "keyword patterns, exact\nfilters, ORDER BY stored\nnutrient")
loc = box(RX + cw + 8, y, cw, 62, "Location path", "Overpass discovery,\nHaversine join, approved\nonly, cosine order")
arrow((route.x0 + RW * 0.25, route.y1), (cat.x0 + cw / 2, cat.y0))
arrow((route.x0 + RW * 0.75, route.y1), (loc.x0 + cw / 2, loc.y0))
y = cat.y1 + 13
ans = box(RX, y, RW, 40, "Answer composer", "text written from retrieved rows;\nLLM may only select one record ID")
arrow((cat.x0 + cw / 2, cat.y1), (ans.x0 + RW * 0.25, ans.y0))
arrow((loc.x0 + cw / 2, loc.y1), (ans.x0 + RW * 0.75, ans.y0))
y = ans.y1 + 11
out = box(RX, y, RW, 30, "Response", "answer, menu cards, inspector trace")
arrow((ans.x0 + RW / 2, ans.y1), (out.x0 + RW / 2, out.y0))

# Database feeds retrieval (dashed)
page.draw_line(fitz.Point(db.x1, db.y0 + 23), fitz.Point(RX - 12, db.y0 + 23), color=BLACK, width=0.6, dashes="[3 2] 0")
page.draw_line(fitz.Point(RX - 12, db.y0 + 23), fitz.Point(RX - 12, cat.y0 + 31), color=BLACK, width=0.6, dashes="[3 2] 0")
arrow((RX - 12, cat.y0 + 31), (cat.x0, cat.y0 + 31))
page.insert_textbox(fitz.Rect(db.x1 + 1, db.y0 + 8, RX - 13, db.y0 + 22), "queried", fontname="TI", fontsize=7.5, align=1)

pix = page.get_pixmap(dpi=300)
pix.save(__file__.replace("figure1.py", "figure1.png"))
print(H, db.y1, out.y1)
