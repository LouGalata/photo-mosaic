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

## Browser-only version (GitHub Pages)
`docs/` is a static site: the same engine in JavaScript, no server needed.
- Try locally: `python3 -m http.server 8001 --directory docs` then open http://127.0.0.1:8001
- Publish: repo Settings -> Pages -> Source "Deploy from a branch" -> `main` / `/docs`.
  URL will be https://lougalata.github.io/photo-mosaic/
- Mock Drive: 1000 generated photos; "Simulate upload", drag-and-drop or "Add your own photos" add more live.
- Real Google Drive: in Google Cloud Console create a project, enable the Google Drive API, create an
  OAuth client ID of type "Web application" with `https://lougalata.github.io` (and `http://127.0.0.1:8001`
  for testing) as Authorized JavaScript origins. Paste the client ID in the "Connect Google Drive" panel.
  Read-only scope; the page picks up new photos in the `mosaic` folder every few seconds while it is open.

## Converting iPhone (HEIC) photos and videos
Most browsers cannot open HEIC, so convert a local folder first (macOS, nothing to install):
```bash
python3 scripts/convert_heic.py ~/Pictures/my-photos     # writes JPEG copies to my-photos/converted/
```
Originals are untouched; re-running skips files already converted. Upload the `converted` folder into the Drive
folder (the page scans sub-folders and ignores a HEIC when a JPEG with the same name exists).
Videos (`.mp4`, `.mov`) get their first frame saved as `<name>_video.jpg` in the same folder; use `--no-videos` to skip them.
The video step uses macOS's built-in AVFoundation through `swift` (Xcode command line tools: `xcode-select --install`), or `ffmpeg` if present.
