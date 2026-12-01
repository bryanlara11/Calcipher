"""Draw CalCipher's home-screen and browser icons from one set of shapes.

The mark is the logo without its wordmark: a plate ring with sparkle dashes, the light inner arc,
a fork and a knife, in the logo's greens on the app's warm off-white. Home-screen icons must be
opaque squares; the mark stays inside the central 80 % circle, so the same art also works as an
Android "maskable" icon.

    python frontend/scripts/make-app-icons.py      (needs Pillow)

Writes PNGs and app-icon.svg to frontend/public/ and frontend/public/brand/.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

PUBLIC = Path(__file__).resolve().parents[1] / "public"
BACKGROUND = "#FAF8F4"   # the app's light page colour
DARK = "#5F7C2B"         # logo dark green
LIGHT = "#9EBB66"        # logo light green
VIEW = 512               # shape coordinates are on a 512 x 512 canvas
SUPERSAMPLE = 8

C = 256
RING_R, RING_W = 178, 22
RING_GAP = (-72, -46)            # degrees, clockwise from 3 o'clock; the sparkle sits in the gap
SPARKS = (-66, -59, -52)
SPARK_R, SPARK_W = (168, 188), 12
ARC_R, ARC_W, ARC_SPAN = 132, 22, (135, 265)
FORK_TINES, FORK_TOP, FORK_BASE, FORK_W = (250, 270, 290), 168, 232, 12
FORK_HANDLE = (270, 262, 372, 18)  # x, top, bottom, width
KNIFE_HANDLE = (345, 286, 372, 18)
KNIFE_BLADE = [("M", 336, 292), ("L", 336, 182), ("Q", 336, 158, 354, 166), ("Q", 374, 178, 371, 230),
               ("Q", 368, 274, 352, 292), ("Z",)]


def polar(r: float, degrees: float) -> tuple[float, float]:
    a = math.radians(degrees)
    return C + r * math.cos(a), C + r * math.sin(a)


def blade_points(steps: int = 24) -> list[tuple[float, float]]:
    points, here = [], None
    for cmd, *xy in KNIFE_BLADE:
        if cmd in ("M", "L"):
            here = (xy[0], xy[1]); points.append(here)
        elif cmd == "Q":
            (cx, cy), (x, y) = xy[:2], xy[2:]
            x0, y0 = here
            for i in range(1, steps + 1):
                t = i / steps
                points.append(((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x,
                               (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y))
            here = (x, y)
    return points


def draw_png(size: int) -> Image.Image:
    s = size * SUPERSAMPLE / VIEW
    img = Image.new("RGB", (size * SUPERSAMPLE,) * 2, BACKGROUND)
    d = ImageDraw.Draw(img)
    P = lambda x, y: (x * s, y * s)

    def stroke_line(a, b, width, color):
        d.line([P(*a), P(*b)], fill=color, width=round(width * s))
        for x, y in (a, b):  # round caps
            r = width / 2
            d.ellipse([P(x - r, y - r), P(x + r, y + r)], fill=color)

    def stroke_arc(outer_r, start, end, width, color):
        box = [P(C - outer_r, C - outer_r), P(C + outer_r, C + outer_r)]
        d.arc(box, start, end, fill=color, width=round(width * s))
        h = width / 2
        for angle in (start, end):  # round caps on the stroke's centre line
            cx, cy = polar(outer_r - h, angle)
            d.ellipse([P(cx - h, cy - h), P(cx + h, cy + h)], fill=color)

    # PIL draws an arc's stroke inward from the box edge, so the box is the stroke's outer edge.
    stroke_arc(RING_R + RING_W / 2, RING_GAP[1], RING_GAP[0] + 360, RING_W, DARK)
    stroke_arc(ARC_R + ARC_W / 2, *ARC_SPAN, ARC_W, LIGHT)
    for angle in SPARKS:
        stroke_line(polar(SPARK_R[0], angle), polar(SPARK_R[1], angle), SPARK_W, DARK)
    for x in FORK_TINES:
        stroke_line((x, FORK_TOP), (x, FORK_BASE), FORK_W, DARK)
    bowl = [(FORK_TINES[0] + (FORK_TINES[-1] - FORK_TINES[0]) * t,
             FORK_BASE + 30 * math.sin(math.pi * t)) for t in (i / 32 for i in range(33))]
    for a, b in zip(bowl, bowl[1:]):
        stroke_line(a, b, FORK_W, DARK)
    x, top, bottom, w = FORK_HANDLE
    stroke_line((x, top), (x, bottom), w, DARK)
    x, top, bottom, w = KNIFE_HANDLE
    stroke_line((x, top), (x, bottom), w, DARK)
    d.polygon([P(*p) for p in blade_points()], fill=DARK)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def svg() -> str:
    def arc(r, start, end):
        (x0, y0), (x1, y1) = polar(r, start), polar(r, end)
        large = 1 if (end - start) % 360 > 180 else 0
        return f"M{x0:.1f} {y0:.1f}A{r} {r} 0 {large} 1 {x1:.1f} {y1:.1f}"
    sparks = "".join(f"M{polar(SPARK_R[0], a)[0]:.1f} {polar(SPARK_R[0], a)[1]:.1f}L{polar(SPARK_R[1], a)[0]:.1f} {polar(SPARK_R[1], a)[1]:.1f}" for a in SPARKS)
    tines = "".join(f"M{x} {FORK_TOP}V{FORK_BASE}" for x in FORK_TINES)
    blade = "".join(f"{cmd}{' '.join(str(v) for v in xy)}" for cmd, *xy in KNIFE_BLADE)
    fx, ft, fb, fw = FORK_HANDLE
    kx, kt, kb, kw = KNIFE_HANDLE
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW} {VIEW}">
<rect width="{VIEW}" height="{VIEW}" rx="112" fill="{BACKGROUND}"/>
<g fill="none" stroke-linecap="round" stroke-linejoin="round">
<path d="{arc(RING_R, RING_GAP[1], RING_GAP[0] + 360)}" stroke="{DARK}" stroke-width="{RING_W}"/>
<path d="{arc(ARC_R, *ARC_SPAN)}" stroke="{LIGHT}" stroke-width="{ARC_W}"/>
<path d="{sparks}" stroke="{DARK}" stroke-width="{SPARK_W}"/>
<path d="{tines}M{FORK_TINES[0]} {FORK_BASE}Q{FORK_TINES[0]} {FORK_BASE + 30} {FORK_TINES[1]} {FORK_BASE + 30}Q{FORK_TINES[-1]} {FORK_BASE + 30} {FORK_TINES[-1]} {FORK_BASE}" stroke="{DARK}" stroke-width="{FORK_W}"/>
<path d="M{fx} {ft}V{fb}" stroke="{DARK}" stroke-width="{fw}"/>
<path d="M{kx} {kt}V{kb}" stroke="{DARK}" stroke-width="{kw}"/>
</g>
<path d="{blade}" fill="{DARK}"/>
</svg>
"""


if __name__ == "__main__":
    outputs = {
        PUBLIC / "apple-touch-icon.png": 180,           # iOS asks for this path even without a link tag
        PUBLIC / "apple-touch-icon-precomposed.png": 180,
        PUBLIC / "brand" / "apple-touch-icon.png": 180,
        PUBLIC / "brand" / "icon-192.png": 192,
        PUBLIC / "brand" / "icon-512.png": 512,
        PUBLIC / "brand" / "icon-32.png": 32,
    }
    for path, size in outputs.items():
        draw_png(size).save(path, optimize=True)
        print(f"wrote {path.relative_to(PUBLIC.parent)} ({size}px)")
    ico = draw_png(48)
    ico.save(PUBLIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (PUBLIC / "brand" / "app-icon.svg").write_text(svg(), encoding="utf-8", newline="\n")
    print("wrote favicon.ico and brand/app-icon.svg")
