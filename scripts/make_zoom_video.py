"""Render a zoom video from the full-size mosaic PNG.

    .venv/bin/python scripts/make_zoom_video.py mosaic.png --seconds 60 --out zoom.mp4

The zoom breathes like a sine wave: out to the whole picture, in a little, out, in further, ...
Each peak is a different height (sometimes repeated), the focus point wanders between peaks, and the
the deepest peak comes last, then it settles back on the whole picture (the same frame it started on). Needs ffmpeg on the PATH.
"""
import argparse
import math
import random
import subprocess
from pathlib import Path

from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("--out", default="mosaic-zoom.mp4")
ap.add_argument("--seconds", type=float, default=60)
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--cols", type=int, default=60, help="tiles across the mosaic")
ap.add_argument("--end-tiles", type=float, default=5, help="tiles visible across at the deepest zoom")
ap.add_argument("--peaks", type=int, default=6, help="how many times it zooms in")
ap.add_argument("--focus", default="0.5,0.5", help="where the final zoom lands, as fractions x,y")
ap.add_argument("--seed", type=int, default=2027)
ap.add_argument("--bg", default="0b0f1a")
a = ap.parse_args()

rnd = random.Random(a.seed)
OW, OH = map(int, a.size.lower().split("x"))
src = Image.open(a.image).convert("RGB")
IW, IH = src.size
vw1 = max(IW, IH * OW / OH)                 # view width that shows the whole picture
base = Image.new("RGB", (math.ceil(vw1), IH), tuple(int(a.bg[i:i + 2], 16) for i in (0, 2, 4)))
base.paste(src, ((base.width - IW) // 2, 0)); src.close()
ox = (base.width - IW) / 2                  # picture's left edge in the padded canvas

tile = IW / a.cols
zmax = vw1 / (a.end_tiles * tile)
L = math.log(zmax)

# extrema of log-zoom: trough, peak, trough, peak ... last peak is the deepest, then back to the whole picture
fr = sorted(rnd.uniform(0.3, 0.9) for _ in range(a.peaks - 1))
for i in range(1, len(fr)):
    if rnd.random() < 0.3: fr[i] = fr[i - 1]            # sometimes the same height again
fr.append(1.0)
fx, fy = map(float, a.focus.split(","))
ext = [(0.0, (0.5, 0.5), 3.0)]                           # (log zoom, focus, hold seconds) start on the whole picture
for i, f in enumerate(fr):
    last = i == len(fr) - 1
    ext.append((f * L, (fx, fy) if last else (rnd.uniform(.25, .75), rnd.uniform(.25, .75)), 0.0))
    ext.append((0.0 if last else rnd.uniform(0, 0.12) * L, (0.5, 0.5), 3.0 if last else 0.0))   # the very last move returns to the whole picture

# time for each move, proportional to a random weight; holds at the start and the end
holds = ext[0][2] + ext[-1][2]
weights = [rnd.uniform(0.7, 1.3) * (1 + abs(ext[i + 1][0] - ext[i][0]) / L) for i in range(len(ext) - 1)]
scale = (a.seconds - holds) / sum(weights)
segs = [w * scale for w in weights]
print("zoom plan (x):", [round(math.exp(e[0]), 1) for e in ext], "| segments (s):", [round(s, 1) for s in segs])

def state(t):
    t -= ext[0][2]
    if t <= 0: return ext[0][0], ext[0][1]
    for i, d in enumerate(segs):
        if t < d:
            s = (1 - math.cos(math.pi * t / d)) / 2     # sine-shaped easing between extrema
            (l0, f0, _), (l1, f1, _) = ext[i], ext[i + 1]
            return l0 + (l1 - l0) * s, (f0[0] + (f1[0] - f0[0]) * s, f0[1] + (f1[1] - f0[1]) * s)
        t -= d
    return ext[-1][0], ext[-1][1]

n = round(a.seconds * a.fps)
ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(a.fps),
                       "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out],
                      stdin=subprocess.PIPE)
for k in range(n):
    lz, (px, py) = state(k / a.fps)
    vw = vw1 / math.exp(lz); vh = vw * OH / OW
    cx, cy = ox + px * IW, py * IH
    cx = base.width / 2 if vw >= base.width else min(max(cx, vw / 2), base.width - vw / 2)
    cy = IH / 2 if vh >= IH else min(max(cy, vh / 2), IH - vh / 2)
    box = (cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2)
    ff.stdin.write(base.resize((OW, OH), Image.BICUBIC, box=box, reducing_gap=2.0).tobytes())
    if k % a.fps == 0: print(f"\r{k // a.fps}/{int(a.seconds)} s", end="", flush=True)
ff.stdin.close(); ff.wait()
print("\nwrote", a.out)
