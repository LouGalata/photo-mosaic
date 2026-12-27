#!/usr/bin/env python3
"""Prepare a local photo folder for the mosaic: HEIC photos and videos -> JPEG.

    python3 scripts/convert_heic.py ~/Pictures/my-photos
    python3 scripts/convert_heic.py ~/Pictures/my-photos --max-size 1200

Creates a "converted" subfolder inside the folder you give it and writes:
  * one .jpg for every HEIC/HEIF photo           IMG_0001.HEIC -> IMG_0001.jpg
  * one .jpg with the FIRST FRAME of every video  IMG_0002.mp4  -> IMG_0002_video.jpg
Originals are never changed or deleted. Files that were already converted are
skipped, so it is safe to run again.

Uses macOS built-in tools (`sips`, and AVFoundation through the `swift` command
that comes with the Xcode command line tools), so nothing needs to be installed.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

HEIC = {".heic", ".heif"}
VIDEO = {".mp4", ".m4v", ".mov"}
HERE = Path(__file__).resolve().parent


def convert_heic(files, out, max_size, quality):
    done = skipped = failed = 0
    for i, p in enumerate(files, 1):
        dest = out / (p.stem + ".jpg")
        if dest.exists():
            skipped += 1
            continue
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality)]
        if max_size > 0:
            cmd += ["-Z", str(max_size)]
        r = subprocess.run(cmd + [str(p), "--out", str(dest)], capture_output=True, text=True)
        if r.returncode == 0 and dest.exists():
            done += 1
        else:
            failed += 1
            print(f"  failed: {p.name}: {(r.stderr or r.stdout).strip()[:120]}", file=sys.stderr)
        if i % 25 == 0 or i == len(files):
            print(f"  photos {i}/{len(files)}")
    return done, skipped, failed


def convert_videos(files, out, max_size, quality):
    pairs, skipped = [], 0
    for p in files:
        dest = out / (p.stem + "_video.jpg")      # _video: a Live Photo has IMG_1.HEIC and IMG_1.MOV
        if dest.exists():
            skipped += 1
        else:
            pairs.append((p, dest))
    if not pairs:
        return 0, skipped, 0
    if shutil.which("swift"):
        args = ["swift", str(HERE / "video_first_frame.swift"), str(max_size), str(quality / 100)]
        for src, dest in pairs:
            args += [str(src), str(dest)]
        r = subprocess.run(args, capture_output=True, text=True)
        for line in r.stdout.splitlines():
            if line.startswith("FAIL"):
                print("  failed:", line[5:], file=sys.stderr)
    elif shutil.which("ffmpeg"):
        for src, dest in pairs:
            vf = ["-vf", f"scale='min({max_size},iw)':-2"] if max_size > 0 else []
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-frames:v", "1", *vf,
                            "-q:v", "3", str(dest)])
    else:
        print("  Videos need the 'swift' command (install Xcode command line tools: xcode-select --install) "
              "or ffmpeg.", file=sys.stderr)
    done = sum(1 for _, d in pairs if d.exists())
    return done, skipped, len(pairs) - done


def main() -> int:
    ap = argparse.ArgumentParser(description="Convert HEIC photos and video first frames to JPEG copies.")
    ap.add_argument("folder", help="folder that contains your photos and videos")
    ap.add_argument("--max-size", type=int, default=1600,
                    help="longest side in pixels (default 1600; the mosaic only needs small pictures). 0 = keep full size")
    ap.add_argument("--quality", type=int, default=88, help="JPEG quality 1-100 (default 88)")
    ap.add_argument("--no-videos", action="store_true", help="skip videos, convert only HEIC photos")
    args = ap.parse_args()

    if not shutil.which("sips"):
        print("This script needs macOS (the 'sips' tool was not found).", file=sys.stderr)
        return 2
    src = Path(args.folder).expanduser().resolve()
    if not src.is_dir():
        print(f"Not a folder: {src}", file=sys.stderr)
        return 2

    entries = [p for p in sorted(src.iterdir()) if p.is_file() and not p.name.startswith(".")]
    photos = [p for p in entries if p.suffix.lower() in HEIC]
    videos = [] if args.no_videos else [p for p in entries if p.suffix.lower() in VIDEO]
    if not photos and not videos:
        print(f"No HEIC photos or videos found in {src}")
        return 0
    out = src / "converted"
    out.mkdir(exist_ok=True)

    p_done, p_skip, p_fail = convert_heic(photos, out, args.max_size, args.quality) if photos else (0, 0, 0)
    v_done, v_skip, v_fail = convert_videos(videos, out, args.max_size, args.quality) if videos else (0, 0, 0)

    print(f"\nHEIC photos: converted {p_done}, already done {p_skip}, failed {p_fail}")
    if videos:
        print(f"Videos:      first frame saved {v_done}, already done {v_skip}, failed {v_fail}")
    print(f"JPEG copies are in: {out}")
    print("Next: upload the 'converted' folder into your ChristmassMosaic folder in Google Drive.")
    return 1 if (p_fail or v_fail) else 0


if __name__ == "__main__":
    sys.exit(main())
