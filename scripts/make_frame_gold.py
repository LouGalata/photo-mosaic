"""Thin gold double-line frame with round corner studs, transparent centre.

    .venv/bin/python scripts/make_frame_gold.py
Writes docs/frame/gold.png
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
S = 2
W, H = 1600 * S, 1200 * S
GOLD, DARK = (222, 178, 86, 255), (40, 30, 20, 255)
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
i = 22 * S
d.rectangle([i - 2 * S, i - 2 * S, W - i + 2 * S, H - i + 2 * S], outline=DARK, width=12 * S)
d.rectangle([i, i, W - i, H - i], outline=GOLD, width=8 * S)
d.rectangle([i + 20 * S, i + 20 * S, W - i - 20 * S, H - i - 20 * S], outline=GOLD, width=2 * S)
for cx, cy in [(i, i), (W - i, i), (i, H - i), (W - i, H - i)]:
    d.ellipse([cx - 16 * S, cy - 16 * S, cx + 16 * S, cy + 16 * S], fill=GOLD, outline=DARK, width=2 * S)
    d.ellipse([cx - 7 * S, cy - 7 * S, cx + 7 * S, cy + 7 * S], fill=DARK)
p = ROOT / "docs" / "frame" / "gold.png"
img.resize((W // S, H // S), Image.LANCZOS).save(p, optimize=True)
print("wrote", p)
