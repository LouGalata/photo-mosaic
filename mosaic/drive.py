"""Photo sources.

The mosaic only talks to the `DriveSource` interface. Today the app uses
`MockDrive` (a local folder that behaves like the Drive "mosaic" folder).
When a Google Drive connector is available, implement `GoogleDriveSource`
and switch it on in `server.py` (env var MOSAIC_SOURCE=google).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}


@dataclass(frozen=True)
class DriveFile:
    id: str
    name: str
    modified: float


class DriveSource:
    def list_images(self) -> List[DriveFile]:
        raise NotImplementedError

    def download(self, file_id: str) -> bytes:
        raise NotImplementedError


class MockDrive(DriveSource):
    """A local folder standing in for the Drive folder named "mosaic".

    Drop a picture in the folder (or press "Simulate upload" in the viewer)
    and the watcher treats it exactly like a new Drive upload.
    """

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def list_images(self) -> List[DriveFile]:
        files = []
        for p in self.folder.iterdir():
            if p.suffix.lower() in IMAGE_EXTS and not p.name.startswith("."):
                files.append(DriveFile(id=p.name, name=p.name, modified=p.stat().st_mtime))
        return sorted(files, key=lambda f: (f.modified, f.name))

    def download(self, file_id: str) -> bytes:
        return (self.folder / file_id).read_bytes()


class GoogleDriveSource(DriveSource):
    """Placeholder for the real thing.

    Plan: authenticate (OAuth or the MCP connector), find the folder named
    "mosaic", then
      list_images -> files.list(q="'<folderId>' in parents and mimeType contains 'image/'")
      download    -> files.get_media(fileId=...)  (or the thumbnailLink for speed)
    """

    def __init__(self, folder_name: str = "mosaic"):
        self.folder_name = folder_name

    def list_images(self) -> List[DriveFile]:
        raise NotImplementedError("Google Drive connector not set up yet")

    def download(self, file_id: str) -> bytes:
        raise NotImplementedError("Google Drive connector not set up yet")
