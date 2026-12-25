"""Offline check: build the mosaic from the mock Drive and save a preview."""
import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image
from mosaic.drive import MockDrive
from mosaic.engine import MosaicEngine, prepare_tile

src = MockDrive(ROOT / "mock_drive" / "mosaic")
e = MosaicEngine(Image.open(ROOT / "target" / "christmas.png"))
t = time.time()
for f in src.list_images():
    e.add_tile(f.name, prepare_tile(src.download(f.id), e.tile_px))
e.build()
print("build", round(time.time() - t, 2), "s", e.stats())
out = ROOT / "preview"; out.mkdir(exist_ok=True)
e.render_full().save(out / "mosaic.jpg", quality=88)
e.render_full().resize((e.width // 4, e.height // 4)).save(out / "mosaic_small.jpg")
t = time.time()
from scripts.generate_mock_data import make_photo
import random, io
im = make_photo(random.Random(99)); b = io.BytesIO(); im.save(b, "JPEG")
tid, cells = e.add_photo("new.jpg", b.getvalue())
print("add_photo", round(time.time() - t, 3), "s ->", len(cells), "cells")
