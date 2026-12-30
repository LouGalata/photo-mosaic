"""Render a slow tour video from the full-size mosaic PNG.

    .venv/bin/python scripts/make_zoom_video.py mosaic.png --out tour.mp4
    .venv/bin/python scripts/make_zoom_video.py mosaic.png --clip 16,36 --out test.mp4     (render only 16s..36s)

Timeline: hold on the whole picture -> one slow eased dive to --depth tiles across -> glide at that constant
depth along a gentle curve at a constant, very slow --speed -> rise and drift back out to the whole picture ->
hold. With --cycles N this repeats N times (rises of varying height in between, last one back to the whole picture).
The first and last frames are identical. Needs ffmpeg on the PATH.
"""
import argparse
import math
import subprocess

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("--out", default="mosaic-tour.mp4")
ap.add_argument("--seconds", type=float, default=0, help="total length; 0 = as long as the path needs")
ap.add_argument("--path", choices=["tour", "row"], default="tour", help="tour = serpentine over the whole picture; row = one short pass along the NEW YEAR line")
ap.add_argument("--fps", type=int, default=30)
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--cols", type=int, default=60, help="tiles across the mosaic")
ap.add_argument("--depth", type=float, default=4, help="tiles visible across during the glide")
ap.add_argument("--rise", type=float, default=6, help="tiles visible across at the first lift of the pull-out")
ap.add_argument("--speed", type=float, default=0, help="glide speed in tiles per second (0 = 0.35 for tour, 0.5 for row)")
ap.add_argument("--hold", type=float, default=1.5, help="seconds on the whole picture at start and end")
ap.add_argument("--dive", type=float, default=30, help="seconds for the dive")
ap.add_argument("--pullout", type=float, default=60, help="seconds for the rise and return")
ap.add_argument("--ramp", type=float, default=4, help="seconds to ease the glide speed in")
ap.add_argument("--wave", type=float, default=2.5, help="sideways wobble of the path, in tiles")
ap.add_argument("--wavelength", type=float, default=26, help="tiles per wobble")
ap.add_argument("--row", type=float, default=0.49, help="vertical position of the path as a fraction (0.49 = the NEW YEAR line)")
ap.add_argument("--cycles", type=int, default=1, help="number of dive / glide / rise rounds (1 = a single dive, one long glide, one pull-out)")
ap.add_argument("--peaks", default="30,16,40,22,30,12", help="tiles across at the top of each intermediate rise, in order (cycled); the last rise always returns to the whole picture")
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

rows = IH / tile
a.speed = a.speed or (0.35 if a.path == "tour" else 0.5)

if a.path == "tour":
    # serpentine over the whole picture (tile units), then a tail that leads back to the centre
    c, r = a.cols, rows
    ypass = [r * f for f in (0.18, 0.38, 0.58, 0.78)]
    xl, xr, wob = c * 0.10, c * 0.90, 1.3
    pts = []
    for k, y in enumerate(ypass):
        xsl = np.linspace(xl, xr, 6) if k % 2 == 0 else np.linspace(xr, xl, 6)
        pts += [(x, y + (wob if i % 2 else -wob) * (1 if k % 2 == 0 else -1)) for i, x in enumerate(xsl)]
        if k < len(ypass) - 1:
            tx = xr + 3 if k % 2 == 0 else xl - 3
            pts.append((min(max(tx, 3), c - 3), (y + ypass[k + 1]) / 2))
    main_end = len(pts) - 1
    pts += [(c * 0.62, r * 0.66), (c / 2, r / 2)]
    P = np.array([pts[0]] + pts + [pts[-1]], float)
    segs, N = [], 600
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t = np.linspace(0, 1, N, endpoint=False)[:, None]
        segs.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    curve = np.vstack(segs + [P[-2][None]])
    arc = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(curve, axis=0).T))])
    glide_len = arc[main_end * N]
    def path(s): return np.interp(s, arc, curve[:, 0]), np.interp(s, arc, curve[:, 1])
else:
    xs = np.linspace(0, 200, 40001)
    ys = a.wave * np.sin(2 * np.pi * xs / a.wavelength)
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
    glide_len = a.speed * (40 - a.ramp / 2)
    x0 = a.cols / 2 - (glide_len + a.speed * a.pullout / 2) / 2
    def path(s): return x0 + np.interp(s, arc, xs), a.row * rows + np.interp(s, arc, ys)

def hermite_(u, p0, p1, m0, m1):
    return (2*u**3 - 3*u**2 + 1) * p0 + (u**3 - 2*u**2 + u) * m0 + (-2*u**3 + 3*u**2) * p1 + (u**3 - u**2) * m1

ZA = WA = None
if a.cycles > 1:
    N = a.cycles
    peaks = [float(x) for x in a.peaks.split(",")]
    clampf = lambda x: min(max(x, 0.35), 1.0)
    pz = [max(0.0, math.log(vw1 / (peaks[c % len(peaks)] * tile))) for c in range(N - 1)] + [0.0]
    rise_d = [a.pullout * clampf((Ld - z) / Ld) for z in pz]
    dive_d = [a.dive * clampf((Ld - z) / Ld) for z in [0.0] + pz[:-1]]
    mid_drift = sum(a.speed * rise_d[c] / 2 for c in range(N - 1))
    seg = (glide_len - mid_drift) / N
    glide_d = seg / a.speed + a.ramp / 2
    ph, t = [], a.hold                                    # (t0, t1, kind, z0, z1, cycle)
    z = 0.0
    for c in range(N):
        ph.append((t, t + dive_d[c], "dive", z, Ld, c)); t += dive_d[c]
        ph.append((t, t + glide_d, "glide", Ld, Ld, c)); t += glide_d
        ph.append((t, t + rise_d[c], "rise", Ld, pz[c], c)); t += rise_d[c]
        z = pz[c]
    a.seconds = t + a.hold
    n = round(a.seconds * a.fps)
    T = np.arange(n) / a.fps
    v, ZA, WA = np.zeros(n), np.zeros(n), np.zeros(n)
    for i, t in enumerate(T):
        for (t0, t1, kind, z0, z1, c) in ph:
            if not t0 <= t < t1: continue
            u = (t - t0) / (t1 - t0)
            if kind == "dive":
                ZA[i] = z0 + (z1 - z0) * u * u * (3 - 2 * u); WA[i] = ss(u) if c == 0 else 1
            elif kind == "glide":
                ZA[i] = Ld; WA[i] = 1; v[i] = a.speed * min(ss((t - t0) / a.ramp), 1)
            else:
                v[i] = a.speed * (1 - ss(u)); WA[i] = (1 - ss(u)) if c == N - 1 else 1
                if c < N - 1: ZA[i] = z0 + (z1 - z0) * u * u * (3 - 2 * u)
                else:
                    k = 0.25
                    ZA[i] = hermite_(u / k, Ld, L6, 0, (0 - Ld) * k * 0.8) if u < k else hermite_((u - k) / (1 - k), L6, 0.0, (0 - Ld) * 0.8 * (1 - k), 0)
    print("phases:", " ".join(f"{k}{c + 1}@{t0:.0f}-{t1:.0f}s" for (t0, t1, k, _, _, c) in ph))
    t_g0, t_g1, t_end = ph[1][0], ph[-1][0], ph[-1][1]
    S = np.cumsum(v) / a.fps
else:
    glide_time = glide_len / a.speed + a.ramp / 2
    if not a.seconds: a.seconds = a.hold * 2 + a.dive + glide_time + a.pullout
    t_dive0 = a.hold; t_g0 = t_dive0 + a.dive; t_g1 = a.seconds - a.hold - a.pullout; t_end = a.seconds - a.hold
    assert t_g1 - t_g0 > a.ramp * 2, "not enough time for the glide: lower --pullout/--dive or raise --seconds"

    n = round(a.seconds * a.fps)
    T = np.arange(n) / a.fps
    v = np.zeros(n)                                       # speed (tiles/s)
    for i, t in enumerate(T):
        if t < t_g0: continue
        if t <= t_g1: v[i] = a.speed * min(ss((t - t_g0) / a.ramp), 1)
        elif t < t_end: v[i] = a.speed * (1 - ss((t - t_g1) / a.pullout))      # drift fades while pulling out
    S = np.cumsum(v) / a.fps


def hermite(u, p0, p1, m0, m1):
    return (2*u**3 - 3*u**2 + 1) * p0 + (u**3 - 2*u**2 + u) * m0 + (-2*u**3 + 3*u**2) * p1 + (u**3 - u**2) * m1

def log_zoom(t):
    if t < t_dive0: return 0.0
    if t < t_g0: u = min(max((t - t_dive0) / a.dive, 0), 1); return Ld * u * u * (3 - 2 * u)   # smoothstep: starts moving right away
    if t < t_g1: return Ld
    if t < t_end:
        u = (t - t_g1) / a.pullout; k = 0.25                      # first quarter: the lift; the rest: the slow return
        if u < k:
            return hermite(u / k, Ld, L6, 0, (0 - Ld) / (1 - 0) * k * 0.8)
        return hermite((u - k) / (1 - k), L6, 0.0, (0 - Ld) * 0.8 * (1 - k), 0)
    return 0.0

def focus(i, t):
    px, py = path(S[i])
    if t < t_g0:  w = ss((t - t_dive0) / a.dive)            # glide towards the path's start while diving
    elif t < t_g1: w = 1.0
    elif t < t_end: w = 1 - ss((t - t_g1) / a.pullout)       # and back to the centre while rising
    else: w = 0.0
    return (0.5 * a.cols * (1 - w) + px * w) * tile, (0.5 * rows * (1 - w) + py * w) * tile

if ZA is not None:
    log_zoom = lambda t: ZA[min(int(round(t * a.fps)), n - 1)]
    def focus(i, t):
        px, py = path(S[i]); w = WA[i]
        return (0.5 * a.cols * (1 - w) + px * w) * tile, (0.5 * rows * (1 - w) + py * w) * tile

lo, hi = (0, n) if not a.clip else (int(float(a.clip.split(",")[0]) * a.fps), min(n, int(float(a.clip.split(",")[1]) * a.fps)))
print(f"{a.path} path, {a.depth} tiles across, {a.speed} tiles/s, total {a.seconds:.0f} s, path ~{S[-1]:.0f} tiles | glide {t_g0:.0f}-{t_g1:.0f}s, pull-out {t_g1:.0f}-{t_end:.0f}s | frames {lo}-{hi}")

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
