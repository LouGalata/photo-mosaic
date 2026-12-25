"""Generate the mock Drive photos and the Christmas target picture.

    python scripts/generate_mock_data.py            # 1000 photos + target
    python scripts/generate_mock_data.py --count 50 # fewer photos

Also importable: make_photo(rng, i) is used by the "Simulate upload" button.
"""
from __future__ import annotations

import argparse
import colorsys
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------- photos
def _hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, min(max(s, 0), 1), min(max(v, 0), 1))
    return int(r * 255), int(g * 255), int(b * 255)


def make_photo(rng: random.Random, i: int = 0, size: int = 192) -> Image.Image:
    """A synthetic 'holiday snapshot': colored gradient + bokeh/shapes + grain."""
    # Cover the full color range (dark to bright, saturated to pale), with a
    # lean toward Christmas colors (reds, greens, golds, deep blues, whites).
    if rng.random() < 0.55:
        h = rng.choice([0.0, 0.02, 0.33, 0.38, 0.12, 0.6, 0.65, 0.97])
        h += rng.uniform(-0.04, 0.04)
    else:
        h = rng.random()
    s = rng.choice([rng.uniform(0.0, 0.25), rng.uniform(0.4, 1.0), rng.uniform(0.6, 1.0)])
    v = rng.choice([rng.uniform(0.08, 0.35), rng.uniform(0.3, 0.8), rng.uniform(0.7, 1.0)])
    c1 = _hsv(h, s, v)
    c2 = _hsv(h + rng.uniform(-0.12, 0.12), s * rng.uniform(0.6, 1.1), v * rng.uniform(0.5, 1.3))

    ang = rng.uniform(0, math.tau)
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32) / size
    t = (xs - 0.5) * math.cos(ang) + (ys - 0.5) * math.sin(ang) + 0.5
    t = np.clip(t, 0, 1)[..., None]
    arr = (np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t).astype(np.uint8)
    im = Image.fromarray(arr)
    d = ImageDraw.Draw(im, "RGBA")

    kind = rng.choice(["bokeh", "bokeh", "stripes", "snow", "tree", "rings", "gift"])
    if kind == "bokeh":
        for _ in range(rng.randint(6, 22)):
            r = rng.randint(4, 26)
            x, y = rng.randint(0, size), rng.randint(0, size)
            col = _hsv(rng.choice([0.0, 0.12, 0.15, 0.33, 0.6, 0.9]), rng.uniform(0.3, 1), 1.0)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col + (rng.randint(60, 170),))
    elif kind == "stripes":
        w = rng.randint(6, 20)
        col = _hsv(rng.choice([0.0, 0.33, 0.0]), 0.9, rng.uniform(0.5, 1))
        for k in range(-size, size * 2, w * 2):
            d.polygon([(k, 0), (k + w, 0), (k + w - size, size), (k - size, size)], fill=col + (130,))
    elif kind == "snow":
        for _ in range(rng.randint(30, 90)):
            r = rng.randint(1, 5)
            x, y = rng.randint(0, size), rng.randint(0, size)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rng.randint(120, 255)))
    elif kind == "tree":
        cx = rng.randint(size // 3, 2 * size // 3)
        g = _hsv(rng.uniform(0.28, 0.4), rng.uniform(0.6, 1), rng.uniform(0.25, 0.6))
        for k in range(3):
            top = 20 + k * 40
            d.polygon([(cx, top), (cx - 40 - k * 8, top + 60), (cx + 40 + k * 8, top + 60)], fill=g + (255,))
        d.rectangle([cx - 6, 140, cx + 6, 170], fill=(90, 55, 30, 255))
        for _ in range(8):
            x, y = cx + rng.randint(-35, 35), rng.randint(50, 130)
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=_hsv(rng.choice([0, 0.12, 0.6]), 0.9, 1) + (255,))
    elif kind == "rings":
        cx, cy = rng.randint(0, size), rng.randint(0, size)
        for r in range(10, 200, rng.randint(12, 24)):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=_hsv(h + 0.5, 0.8, 1) + (150,), width=4)
    else:  # gift
        bw = rng.randint(60, 110)
        x0, y0 = rng.randint(10, size - bw - 10), rng.randint(40, size - bw - 5)
        body = _hsv(rng.choice([0.0, 0.33, 0.6, 0.0]), 0.85, rng.uniform(0.5, 0.95))
        d.rectangle([x0, y0, x0 + bw, y0 + bw], fill=body + (255,))
        d.rectangle([x0 + bw // 2 - 5, y0, x0 + bw // 2 + 5, y0 + bw], fill=(250, 210, 80, 255))
        d.rectangle([x0, y0 + bw // 2 - 5, x0 + bw, y0 + bw // 2 + 5], fill=(250, 210, 80, 255))

    im = im.filter(ImageFilter.GaussianBlur(rng.choice([0, 0, 0.6, 1.2])))
    grain = np.random.default_rng(rng.randint(0, 10**9)).normal(0, 6, (size, size, 1))
    out = np.clip(np.asarray(im, np.float32) + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


# --------------------------------------------------------------------- target
def _font(size: int):
    for p in [
        "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ]:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_target(w: int = 1600, h: int = 1200) -> Image.Image:
    rng = random.Random(25)
    ys = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, bot = np.array([8, 14, 50], np.float32), np.array([60, 40, 110], np.float32)
    sky = (top * (1 - ys) + bot * ys) * np.ones((1, w, 1), np.float32)
    im = Image.fromarray(sky.astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")

    for _ in range(140):  # stars
        x, y, r = rng.randint(0, w), rng.randint(0, int(h * 0.55)), rng.choice([1, 1, 2, 3])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 220, rng.randint(120, 255)))
    d.ellipse([w * 0.78, h * 0.08, w * 0.78 + 150, h * 0.08 + 150], fill=(255, 244, 205, 255))  # moon
    d.ellipse([w * 0.78 + 28, h * 0.08 - 8, w * 0.78 + 178, h * 0.08 + 142], fill=(40, 40, 100, 255))

    # snowy hills
    for base, col in [(0.70, (200, 215, 245)), (0.78, (235, 242, 255))]:
        pts = [(0, h)] + [(x, h * base + 40 * math.sin(x / 170 + base * 9)) for x in range(0, w + 20, 20)] + [(w, h)]
        d.polygon(pts, fill=col + (255,))

    # tree
    cx = w // 2
    d.rectangle([cx - 28, h * 0.70, cx + 28, h * 0.80], fill=(95, 58, 30, 255))
    layers = [(0.18, 300), (0.31, 250), (0.43, 200), (0.54, 150)]
    for top_y, half in layers:
        d.polygon([(cx, h * top_y - 90), (cx - half, h * top_y + 130), (cx + half, h * top_y + 130)],
                  fill=(16, 110, 55, 255))
        d.polygon([(cx, h * top_y - 90), (cx - half * 0.55, h * top_y + 130), (cx + half * 0.15, h * top_y + 130)],
                  fill=(30, 140, 70, 255))
    # star
    sx, sy = cx, h * 0.18 - 100
    pts = [(sx + (46 if k % 2 == 0 else 20) * math.sin(k * math.pi / 5),
            sy - (46 if k % 2 == 0 else 20) * math.cos(k * math.pi / 5)) for k in range(10)]
    d.polygon(pts, fill=(255, 215, 60, 255))
    # ornaments
    for _ in range(46):
        y = rng.uniform(0.22, 0.65) * h
        row = (y / h - 0.18) / 0.5
        half = 40 + 330 * row * 0.85
        x = cx + rng.uniform(-half, half) * 0.7
        r = rng.randint(10, 17)
        col = rng.choice([(220, 30, 40), (250, 200, 50), (60, 130, 255), (250, 250, 250)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,))
        d.ellipse([x - r / 2, y - r / 2, x - r / 6, y - r / 6], fill=(255, 255, 255, 170))
    # gifts
    for gx, gw, col in [(cx - 360, 130, (200, 25, 40)), (cx - 215, 100, (40, 110, 220)),
                        (cx + 130, 150, (240, 190, 40)), (cx + 300, 110, (200, 25, 40))]:
        gy = h * 0.88 - gw
        d.rectangle([gx, gy, gx + gw, gy + gw], fill=col + (255,))
        ribbon = (255, 255, 255) if col[0] > 230 else (250, 215, 80)
        d.rectangle([gx + gw / 2 - 9, gy, gx + gw / 2 + 9, gy + gw], fill=ribbon + (255,))
        d.rectangle([gx, gy + gw / 2 - 9, gx + gw, gy + gw / 2 + 9], fill=ribbon + (255,))

    # text
    f = _font(150)
    text = "Merry Christmas"
    tw = d.textlength(text, font=f)
    d.text(((w - tw) / 2 + 5, h * 0.015 + 5), text, font=f, fill=(0, 0, 0, 140))
    d.text(((w - tw) / 2, h * 0.015), text, font=f, fill=(255, 70, 70, 255))

    for _ in range(220):  # falling snow
        x, y, r = rng.randint(0, w), rng.randint(0, h), rng.choice([2, 3, 4, 6])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 215))
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    drive = ROOT / "mock_drive" / "mosaic"
    drive.mkdir(parents=True, exist_ok=True)
    (ROOT / "target").mkdir(exist_ok=True)

    target_path = ROOT / "target" / "christmas.png"
    if not target_path.exists():
        make_target().save(target_path)
        print("wrote", target_path)

    rng = random.Random(args.seed)
    for i in range(args.count):
        make_photo(rng, i).save(drive / f"photo_{i:04d}.jpg", quality=88)
    print(f"wrote {args.count} photos to {drive}")


if __name__ == "__main__":
    main()
