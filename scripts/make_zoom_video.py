"""Render a slow tour video from the full-size mosaic PNG.

    .venv/bin/python scripts/make_zoom_video.py mosaic.png --out tour.mp4
    .venv/bin/python scripts/make_zoom_video.py mosaic.png --clip 16,36 --out test.mp4     (render only 16s..36s)

Timeline: hold on the whole picture -> one slow eased dive to --depth tiles across -> glide at that constant
depth along a gentle curve at a constant, very slow --speed -> rise and drift back out to the whole picture ->
hold. The first and last frames are identical. Needs ffmpeg on the PATH.
"""
import argparse
import math
import subprocess

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("--out", default="mosaic-tour.mp4")
ap.add_argument("--seconds", type=float, default=90)
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--cols", type=int, default=60, help="tiles across the mosaic")
ap.add_argument("--depth", type=float, default=3, help="tiles visible across during the glide")
ap.add_argument("--rise", type=float, default=6, help="tiles visible across at the first lift of the pull-out")
ap.add_argument("--speed", type=float, default=0.5, help="glide speed in tiles per second")
ap.add_argument("--hold", type=float, default=4, help="seconds on the whole picture at start and end")
ap.add_argument("--dive", type=float, default=12, help="seconds for the dive")
ap.add_argument("--pullout", type=float, default=30, help="seconds for the rise and return")
ap.add_argument("--ramp", type=float, default=4, help="seconds to ease the glide speed in")
ap.add_argument("--wave", type=float, default=2.5, help="sideways wobble of the path, in tiles")
ap.add_argument("--wavelength", type=float, default=26, help="tiles per wobble")
ap.add_argument("--row", type=float, default=0.49, help="vertical position of the path as a fraction (0.49 = the NEW YEAR line)")
ap.add_argument("--clip", default="", help="render only start,end seconds")
ap.add_argument("--bg", default="0b0f1a")
a = ap.parse_args()

OW, OH = map(int, a.size.lower().split("x"))
src = Image.open(a.image).convert("RGB")
IW, IH = src.size
vw1 = max(IW, IH * OW / OH)                          # view width that shows the whole picture
base = Image.new("RGB", (math.ceil(vw1), IH), tuple(int(a.bg[i:i + 2], 16) for i in (0, 2, 4)))
base.paste(src, ((base.width - IW) // 2, 0)); src.close()
ox = (base.width - IW) / 2
tile = IW / a.cols

ss = lambda x: (lambda u: u * u * u * (u * (u * 6 - 15) + 10))(min(max(x, 0.0), 1.0))   # smootherstep
Ld, L6 = math.log(vw1 / (a.depth * tile)), math.log(vw1 / (a.rise * tile))

t_dive0 = a.hold; t_g0 = t_dive0 + a.dive; t_g1 = a.seconds - a.hold - a.pullout; t_end = a.seconds - a.hold
assert t_g1 - t_g0 > a.ramp * 2, "not enough time for the glide: lower --pullout/--dive or raise --seconds"

# path in tile units: x runs along the row, y wobbles; arclength table so the speed is exact
xs = np.linspace(0, 200, 40001)
ys = a.wave * np.sin(2 * np.pi * xs / a.wavelength)
arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
def path(s): return np.interp(s, arc, xs), np.interp(s, arc, ys)

n = round(a.seconds * a.fps)
T = np.arange(n) / a.fps
v = np.zeros(n)                                       # speed (tiles/s)
for i, t in enumerate(T):
    if t < t_g0: continue
    if t <= t_g1: v[i] = a.speed * min(ss((t - t_g0) / a.ramp), 1)
    elif t < t_end: v[i] = a.speed * (1 - ss((t - t_g1) / a.pullout))      # drift fades while pulling out
S = np.cumsum(v) / a.fps
x0 = a.cols / 2 - np.interp(S[-1], arc, xs) / 2      # centre the whole path on the picture
rows = IH / tile

def hermite(u, p0, p1, m0, m1):
    return (2*u**3 - 3*u**2 + 1) * p0 + (u**3 - 2*u**2 + u) * m0 + (-2*u**3 + 3*u**2) * p1 + (u**3 - u**2) * m1

def log_zoom(t):
    if t < t_dive0: return 0.0
    if t < t_g0: return Ld * ss((t - t_dive0) / a.dive)
    if t < t_g1: return Ld
    if t < t_end:
        u = (t - t_g1) / a.pullout; k = 0.25                      # first quarter: the lift; the rest: the slow return
        if u < k:
            return hermite(u / k, Ld, L6, 0, (0 - Ld) / (1 - 0) * k * 0.8)
        return hermite((u - k) / (1 - k), L6, 0.0, (0 - Ld) * 0.8 * (1 - k), 0)
    return 0.0

def focus(i, t):
    px, py = path(S[i]); px += x0; py += a.row * rows - 0.0
    if t < t_g0:  w = ss((t - t_dive0) / a.dive)            # glide towards the path's start while diving
    elif t < t_g1: w = 1.0
    elif t < t_end: w = 1 - ss((t - t_g1) / a.pullout)       # and back to the centre while rising
    else: w = 0.0
    return (0.5 * a.cols * (1 - w) + px * w) * tile, (0.5 * rows * (1 - w) + py * w) * tile

lo, hi = (0, n) if not a.clip else (int(float(a.clip.split(",")[0]) * a.fps), min(n, int(float(a.clip.split(",")[1]) * a.fps)))
print(f"glide at {a.depth} tiles across, {a.speed} tiles/s, path ~{S[-1]:.0f} tiles | glide {t_g0:.0f}-{t_g1:.0f}s, pull-out {t_g1:.0f}-{t_end:.0f}s | frames {lo}-{hi}")

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(a.fps),
                       "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out],
                      stdin=subprocess.PIPE)
for k in range(lo, hi):
    t = T[k]
    vw = vw1 / math.exp(log_zoom(t)); vh = vw * OH / OW
    fx, fy = focus(k, t)
    cx, cy = ox + fx, fy
    cx = base.width / 2 if vw >= base.width else min(max(cx, vw / 2), base.width - vw / 2)
    cy = IH / 2 if vh >= IH else min(max(cy, vh / 2), IH - vh / 2)
    box = (cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2)
    ff.stdin.write(base.resize((OW, OH), Image.BICUBIC, box=box, reducing_gap=2.0).tobytes())
    if k % a.fps == 0: print(f"\r{k // a.fps}/{int(a.seconds)} s", end="", flush=True)
ff.stdin.close(); ff.wait()
print("\nwrote", a.out)
