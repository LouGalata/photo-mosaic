"""Live mosaic server.

    .venv/bin/uvicorn mosaic.server:app --port 8000
"""
from __future__ import annotations

import asyncio
import base64
import importlib.util
import io
import os
import random
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image

from .drive import DriveSource, GoogleDriveSource, MockDrive
from .engine import MosaicEngine

ROOT = Path(__file__).resolve().parent.parent
POLL_SECONDS = float(os.environ.get("MOSAIC_POLL", "2"))
COLS = int(os.environ.get("MOSAIC_COLS", "80"))
TILE_PX = int(os.environ.get("MOSAIC_TILE", "40"))
TARGET = Path(os.environ.get("MOSAIC_TARGET", ROOT / "target" / "happy-2027.png"))

_spec = importlib.util.spec_from_file_location("gen", ROOT / "scripts" / "generate_mock_data.py")
_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gen)


def make_source() -> DriveSource:
    if os.environ.get("MOSAIC_SOURCE") == "google":
        return GoogleDriveSource("mosaic")
    return MockDrive(ROOT / "mock_drive" / "mosaic")


class State:
    engine: MosaicEngine
    source: DriveSource
    seen: Set[str]
    clients: Set[WebSocket]
    sim_counter: int = 0
    recent: list


S = State()


async def broadcast(msg: dict) -> None:
    dead = []
    for ws in list(S.clients):
        try:
            await ws.send_json(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        S.clients.discard(ws)


async def watcher() -> None:
    """Poll the source; every new image becomes a live mosaic update."""
    while True:
        try:
            files = await asyncio.to_thread(S.source.list_images)
            for f in files:
                if f.id in S.seen:
                    continue
                S.seen.add(f.id)
                data = await asyncio.to_thread(S.source.download, f.id)
                try:
                    tid, cells = S.engine.add_photo(f.name, data)
                except Exception as e:  # unreadable file: skip it
                    print("skip", f.name, e)
                    continue
                S.recent = ([f.name] + S.recent)[:8]
                await broadcast({
                    "type": "photo",
                    "name": f.name,
                    "stats": S.engine.stats(),
                    "cells": [
                        {"x": x, "y": y,
                         "img": base64.b64encode(S.engine.render_cell_jpeg(x, y)).decode()}
                        for x, y in cells
                    ],
                })
        except Exception as e:
            print("watcher error:", e)
        await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    S.source = make_source()
    S.clients = set()
    S.recent = []
    target = Image.open(TARGET)
    S.engine = MosaicEngine(target, cols=COLS, tile_px=TILE_PX)
    t0 = time.time()
    # initial load: everything already in the folder, then one global build
    files = await asyncio.to_thread(S.source.list_images)
    S.seen = set()
    for f in files:
        data = await asyncio.to_thread(S.source.download, f.id)
        try:
            S.engine.add_tile(f.name, __import__("mosaic.engine", fromlist=["x"]).prepare_tile(data, TILE_PX))
            S.seen.add(f.id)
        except Exception as e:
            print("skip", f.name, e)
    if S.engine.tiles:
        S.engine.build()
    print(f"built mosaic from {len(S.engine.tiles)} photos in {time.time() - t0:.1f}s")
    task = asyncio.create_task(watcher())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/state")
def state():
    e = S.engine
    return JSONResponse({
        "cols": e.cols, "rows": e.rows, "tile_px": e.tile_px,
        "width": e.width, "height": e.height,
        "stats": e.stats(), "recent": S.recent,
        "source": type(S.source).__name__,
    })


@app.get("/mosaic.jpg")
def mosaic_jpg():
    buf = io.BytesIO()
    S.engine.render_full().save(buf, "JPEG", quality=88)
    return Response(buf.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/original.jpg")
def original_jpg():
    e = S.engine
    buf = io.BytesIO()
    Image.fromarray(e.target.astype("uint8")).save(buf, "JPEG", quality=90)
    return Response(buf.getvalue(), media_type="image/jpeg")


@app.post("/simulate-upload")
async def simulate_upload():
    """Mock only: drop a freshly generated photo into the fake Drive folder."""
    if not isinstance(S.source, MockDrive):
        return JSONResponse({"error": "only available with the mock drive"}, status_code=400)
    S.sim_counter += 1
    name = f"upload_{int(time.time())}_{S.sim_counter}.jpg"
    rng = random.Random(time.time_ns())
    _gen.make_photo(rng).save(S.source.folder / name, quality=88)
    return {"name": name}


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    S.clients.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        S.clients.discard(websocket)
