# Live Christmas Photo Mosaic

A target picture (Christmas scene) rebuilt from ~1000 small photos. New photos
dropped in the Drive folder `mosaic` appear in the mosaic live.

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/generate_mock_data.py      # 1000 fake photos + target
.venv/bin/uvicorn mosaic.server:app --port 8000     # open http://127.0.0.1:8000
```
Press "Simulate upload" in the viewer, or copy any image into `mock_drive/mosaic/`.

## Layout
- `mosaic/drive.py`   photo source interface; `MockDrive` (local folder) now, `GoogleDriveSource` stub for later
- `mosaic/engine.py`  matching (2x2 color features), tint/brightness adjust, reuse penalty, incremental add
- `mosaic/server.py`  FastAPI: watcher + WebSocket live updates
- `static/index.html` zoomable/pannable canvas viewer
- `scripts/`          mock data generator, offline engine test

Swap the target with `MOSAIC_TARGET=/path/to/image.png`.
