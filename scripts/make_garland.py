"""Draw a classic green Christmas garland frame (transparent centre) to lay over the mosaic.

    .venv/bin/python scripts/make_garland.py
Writes docs/frame/garland.png
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = 2
W, H = 1600 * S, 1200 * S
rnd = random.Random(2027)
M = int(0.032 * W)                       # garland centre line inset
GREENS = [(10, 54, 32), (16, 80, 44), (24, 104, 56), (36, 128, 70), (62, 152, 88)]


def perimeter(t):
    """Point and unit tangent/normal (pointing inward) at t in [0,1) along the inset rectangle."""
    w, h = W - 2 * M, H - 2 * M
    p = t * 2 * (w + h)
    if p < w: return M + p, M, 1, 0, 0, 1
    p -= w
    if p < h: return M + w, M + p, 0, 1, -1, 0
    p -= h
    if p < w: return M + w - p, M + h, -1, 0, 0, -1
    p -= w
    return M, M + h - p, 0, -1, 1, 0


def needles(d, n, spread, reach, shades):
    for _ in range(n):
        t = rnd.random()
        x, y, tx, ty, nx, ny = perimeter(t)
        off = rnd.gauss(0, spread)
        x, y = x + nx * off, y + ny * off
        a = math.atan2(ty, tx) + rnd.choice([-1, 1]) * rnd.uniform(0.25, 1.15)
        L = rnd.uniform(0.5, 1.0) * reach
        col = rnd.choice(shades)
        for k in range(rnd.randint(3, 6)):                      # a small spray
            aa = a + rnd.uniform(-0.35, 0.35)
            ll = L * rnd.uniform(0.6, 1.0)
            d.line([(x, y), (x + math.cos(aa) * ll, y + math.sin(aa) * ll)], fill=col, width=int(3.2 * S))


def bauble(img, x, y, r, base):
    d = ImageDraw.Draw(img)
    d.rectangle([x - r * .22, y - r * 1.18, x + r * .22, y - r * .85], fill=(214, 170, 64))   # cap
    d.ellipse([x - r, y - r, x + r, y + r], fill=base)
    shade = Image.new("RGBA", img.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shade)
    sd.ellipse([x - r * .9, y - r * .5, x + r * 1.1, y + r * 1.15], fill=(0, 0, 0, 70))
    mask = Image.new("L", img.size, 0); ImageDraw.Draw(mask).ellipse([x - r, y - r, x + r, y + r], fill=255)
    shade.putalpha(ImageChops.multiply(shade.getchannel("A"), mask)); img.alpha_composite(shade)
    d.ellipse([x - r * .55, y - r * .6, x - r * .15, y - r * .2], fill=(255, 255, 255, 215))
    d.arc([x - r, y - r, x + r, y + r], 200, 340, fill=(255, 235, 170, 200), width=int(2 * S))


def star(d, x, y, r, col):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    d.polygon(pts, fill=col)


def bow(img, cx, cy, s, flip=1):
    d = ImageDraw.Draw(img)
    red, dark = (190, 28, 44), (120, 14, 28)
    for sx in (-1, 1):
        d.polygon([(cx, cy), (cx + sx * s * 1.7, cy - s * 0.95), (cx + sx * s * 1.9, cy + s * 0.35)], fill=red)
        d.polygon([(cx, cy), (cx + sx * s * 1.7, cy - s * 0.95), (cx + sx * s * 0.9, cy - s * 0.05)], fill=dark)
        d.polygon([(cx, cy), (cx + sx * s * 0.5, cy + s * 1.9), (cx + sx * s * 0.05, cy + s * 2.1), (cx - sx * s * 0.15, cy + s * 0.3)], fill=red if sx < 0 else dark)
    d.ellipse([cx - s * .45, cy - s * .45, cx + s * .45, cy + s * .45], fill=(214, 40, 56))
    d.arc([cx - s * .4, cy - s * .4, cx + s * .4, cy + s * .4], 200, 330, fill=(255, 170, 170), width=int(2 * S))


def main():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # dense dark base, then lighter sprays on top
    needles(d, 5200, 14 * S, 62 * S, GREENS[:2])
    needles(d, 5200, 15 * S, 66 * S, GREENS[1:4])
    needles(d, 3200, 16 * S, 58 * S, GREENS[2:])

    # holly berries
    for _ in range(46):
        x, y, tx, ty, nx, ny = perimeter(rnd.random()); o = rnd.uniform(-14, 18) * S
        bx, by = x + nx * o, y + ny * o
        for k in range(3):
            r = rnd.uniform(5, 7) * S; px, py = bx + rnd.uniform(-8, 8) * S, by + rnd.uniform(-8, 8) * S
            d.ellipse([px - r, py - r, px + r, py + r], fill=(196, 30, 44)); d.ellipse([px - r * .5, py - r * .6, px - r * .1, py - r * .2], fill=(255, 190, 190))

    # baubles, evenly spaced, alternating gold / red / champagne
    cols = [(224, 168, 46), (198, 32, 48), (238, 214, 150), (224, 168, 46), (160, 24, 42)]
    N = 34
    for i in range(N):
        t = (i + 0.5) / N + rnd.uniform(-0.004, 0.004)
        x, y, tx, ty, nx, ny = perimeter(t)
        o = (8 if i % 2 else -6) * S
        r = (24 if i % 3 else 30) * S
        bauble(img, x + nx * o, y + ny * o, r, cols[i % len(cols)])
    d = ImageDraw.Draw(img)
    for i in range(18):                                              # stars
        x, y, tx, ty, nx, ny = perimeter((i + 0.2) / 18 + rnd.uniform(-.01, .01))
        star(d, x + nx * 4 * S, y + ny * 4 * S, 17 * S, (246, 205, 90))

    # warm fairy lights with a glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    lights = []
    for i in range(110):
        x, y, tx, ty, nx, ny = perimeter(i / 110 + rnd.uniform(-.002, .002)); o = rnd.uniform(-10, 14) * S
        lights.append((x + nx * o, y + ny * o))
    for x, y in lights:
        gd.ellipse([x - 16 * S, y - 16 * S, x + 16 * S, y + 16 * S], fill=(255, 205, 110, 120))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(9 * S)))
    d = ImageDraw.Draw(img)
    for x, y in lights:
        d.ellipse([x - 5 * S, y - 5 * S, x + 5 * S, y + 5 * S], fill=(255, 238, 180))

    # ribbon bows in the corners
    for cx, cy in [(M + 58 * S, M + 40 * S), (W - M - 58 * S, M + 40 * S), (M + 58 * S, H - M - 60 * S), (W - M - 58 * S, H - M - 60 * S)]:
        bow(img, cx, cy, 30 * S)

    # soft drop shadow so the garland lifts off the photos
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(img.getchannel("A").filter(ImageFilter.GaussianBlur(10 * S)).point(lambda v: int(v * 0.55)))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0)); out.alpha_composite(shadow, (4 * S, 6 * S)); out.alpha_composite(img)
    out = out.resize((W // S, H // S), Image.LANCZOS)
    p = ROOT / "docs" / "frame" / "garland.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p, optimize=True)
    print("wrote", p, p.stat().st_size // 1024, "KB")


main()
