"""Draw the "Midnight & Gold" target picture for the mosaic.

    .venv/bin/python scripts/make_target_2027.py
Writes target/happy-2027.png and docs/target/happy-2027.png

Design: deep navy in the centre (where the fixed gold "HAPPY NEW YEAR 2027" tiles sit), rising to bright
champagne at the corners, with a few deep-navy pockets and soft gold glows. The brightness spread is wide
so both dark and bright photos have somewhere to go.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
W, H = 1600, 1200
ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
u, v = xs / W, ys / H

r = np.clip(np.sqrt((u - .5) ** 2 + ((v - .5) * 1.25) ** 2) / 0.62, 0, 1)[..., None] ** 1.6
centre, mid, edge = (np.array(c, np.float32) for c in [(20, 30, 72), (70, 70, 110), (238, 206, 146)])
im = np.where(r < .5, centre * (1 - r * 2) + mid * (r * 2), mid * (1 - (r - .5) * 2) + edge * ((r - .5) * 2))

for gx, gy, rad, col, k in [(.06, .5, .12, (10, 16, 44), .9), (.94, .5, .12, (10, 16, 44), .9), (.5, .04, .14, (14, 22, 60), .8),
                            (.3, .97, .10, (255, 244, 210), .8), (.75, .03, .08, (255, 236, 180), .7),
                            (.12, .12, .07, (255, 222, 150), .5), (.88, .88, .08, (255, 232, 170), .5)]:
    d = np.exp(-(((u - gx) ** 2 * 1.3 + (v - gy) ** 2) / rad ** 2))[..., None]
    im = im * (1 - d * k) + np.array(col, np.float32) * d * k

out = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
for p in [ROOT / "target" / "happy-2027.png", ROOT / "docs" / "target" / "happy-2027.png"]:
    p.parent.mkdir(parents=True, exist_ok=True)
    out.save(p)
    print("wrote", p)
