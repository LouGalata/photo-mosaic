"""Draw a refined "Happy New Year 2027" picture to use as a mosaic target.

    .venv/bin/python scripts/make_target_2027.py
Writes target/happy-2027.png and docs/target/happy-2027.png

Design: near-black ink background with soft aurora colour, a huge clean "2027"
filled with a smooth multi-hue mesh gradient, a few hairline fireworks, small
spaced-out caps below. Colour variety comes from smooth fields, not clutter.
"""
from __future__ import annotations

import colorsys
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
S = 2
W, H = 1600 * S, 1200 * S
rng = random.Random(2027)


def rgb(h, s=1.0, v=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return np.array([r, g, b], np.float32) * 255


def find_font(size, want_bold=True):
    cands = [("/System/Library/Fonts/Supplemental/Futura.ttc", True),
             ("/System/Library/Fonts/HelveticaNeue.ttc", True),
             ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", False)]
    for path, ttc in cands:
        if not Path(path).exists():
            continue
        if not ttc:
            return ImageFont.truetype(path, size)
        for i in range(12):
            try:
                f = ImageFont.truetype(path, size, index=i)
            except Exception:
                break
            name = " ".join(f.getname()).lower()
            if ("bold" in name and "condensed" not in name and "italic" not in name) == want_bold and \
               ("medium" not in name):
                return f
    return ImageFont.load_default()


def mesh(points, w, h, sigma):
    """Smooth colour field: Gaussian-weighted blend of coloured points."""
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    acc = np.zeros((h, w, 3), np.float32); wsum = np.zeros((h, w, 1), np.float32)
    for px, py, col in points:
        d2 = ((xs - px * w) ** 2 + (ys - py * h) ** 2) / (sigma * w) ** 2
        k = np.exp(-d2)[..., None]
        acc += k * col; wsum += k
    return acc / np.maximum(wsum, 1e-6)


# ---- background: ink with a soft aurora of many hues, strongest at the edges
ink = np.array([9, 10, 24], np.float32)
aurora_pts = [(0.05, 0.10, rgb(0.62, .85, 1)), (0.35, 0.00, rgb(0.78, .8, 1)), (0.75, 0.05, rgb(0.92, .8, 1)),
              (1.00, 0.30, rgb(0.05, .85, 1)), (0.95, 0.80, rgb(0.14, .8, 1)), (0.65, 1.00, rgb(0.40, .8, .95)),
              (0.25, 1.00, rgb(0.52, .85, 1)), (0.00, 0.70, rgb(0.70, .8, 1))]
small = mesh([(x, y, c) for x, y, c in aurora_pts], W // 8, H // 8, 0.22)
aur = np.asarray(Image.fromarray(small.astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
edge = np.clip(np.sqrt(((xs / W - 0.5) * 1.15) ** 2 + ((ys / H - 0.5) * 1.3) ** 2) * 1.6 - 0.35, 0, 1)[..., None]
bg = ink * (1 - 0.55 * edge) + aur * 0.55 * edge
img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))

# ---- hairline fireworks (cream/gold, thin, a little blurred glow)
fw = Image.new("RGB", (W, H), (0, 0, 0))
d = ImageDraw.Draw(fw)
for bx, by, R, n in [(0.20, 0.20, 190, 36), (0.82, 0.17, 230, 40), (0.88, 0.78, 150, 30), (0.11, 0.80, 160, 30)]:
    cx, cy = bx * W, by * H
    for k in range(n):
        a = k / n * math.tau + rng.uniform(-.02, .02)
        r0, r1 = R * S * rng.uniform(.22, .35), R * S * rng.uniform(.75, 1.0)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=(250, 232, 190), width=2 * S)
        x, y = cx + math.cos(a) * r1, cy + math.sin(a) * r1
        d.ellipse([x - 4 * S, y - 4 * S, x + 4 * S, y + 4 * S], fill=(255, 244, 214))
img = ImageChops.add(img, fw.point(lambda v: int(v * 0.8)))
img = ImageChops.screen(img, fw.filter(ImageFilter.GaussianBlur(10 * S)).point(lambda v: int(v * 0.5)))

# ---- huge clean "2027" with a smooth mesh gradient
text, f_big = "2027", find_font(int(560 * S))
tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
l, t, r, b = tmp.textbbox((0, 0), text, font=f_big)
tw, th = r - l, b - t
px, py = (W - tw) // 2 - l, int(H * 0.50) - th // 2 - t
mask = Image.new("L", (W, H), 0)
ImageDraw.Draw(mask).text((px, py), text, font=f_big, fill=255)

x0, x1, y0, y1 = (W - tw) / 2 / W, (W + tw) / 2 / W, (H * 0.50 - th / 2) / H, (H * 0.50 + th / 2) / H
fill_pts = [(x0, y0, rgb(0.60, .75, 1)), (x0 + .25 * (x1 - x0), y1, rgb(0.50, .8, 1)),
            (x0 + .5 * (x1 - x0), y0, rgb(0.78, .75, 1)), (x0 + .55 * (x1 - x0), y1, rgb(0.92, .75, 1)),
            (x1, y0, rgb(0.08, .85, 1)), (x1, y1, rgb(0.14, .85, 1)), (x0, y1, rgb(0.40, .75, .95)),
            (x0 + .5 * (x1 - x0), (y0 + y1) / 2, rgb(0.0, .0, 1))]
fsmall = mesh(fill_pts, W // 8, H // 8, 0.20)
fill = Image.fromarray(fsmall.astype(np.uint8)).resize((W, H), Image.BICUBIC)

# soft shadow under the numerals, then the gradient-filled numerals
shadow = mask.filter(ImageFilter.GaussianBlur(26 * S)).point(lambda v: int(v * 0.55))
img = Image.composite(Image.new("RGB", (W, H), (0, 0, 8)), img, shadow)
img = Image.composite(fill, img, mask)

# ---- small spaced caps below
line, f_small = "HAPPY  NEW  YEAR", find_font(int(54 * S), want_bold=False)
tracked = " ".join(line)  # letter-spacing via spaces
d = ImageDraw.Draw(img)
l, t, r, b = d.textbbox((0, 0), tracked, font=f_small)
d.text(((W - (r - l)) // 2 - l, int(H * 0.80)), tracked, font=f_small, fill=(238, 236, 228))
d.line([(W // 2 - 70 * S, int(H * 0.77)), (W // 2 + 70 * S, int(H * 0.77))], fill=(214, 184, 120), width=2 * S)

out = img.resize((W // S, H // S), Image.LANCZOS)
for p in [ROOT / "target" / "happy-2027.png", ROOT / "docs" / "target" / "happy-2027.png"]:
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p)
    print("wrote", p)
