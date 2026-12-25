"""Mosaic engine: assigns photos to grid cells and renders the result."""
from __future__ import annotations

import io
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

NEIGHBORS8 = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]


def prepare_tile(data: bytes, tile_px: int) -> np.ndarray:
    """Center-crop to a square and shrink to tile_px. Returns uint8 (n, n, 3)."""
    im = Image.open(io.BytesIO(data))
    im = im.convert("RGB")
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    im = im.resize((tile_px, tile_px), Image.LANCZOS)
    return np.asarray(im, dtype=np.uint8)


def features(arr: np.ndarray) -> np.ndarray:
    """2x2 quadrant mean colors -> 12 floats in [0, 1]."""
    a = arr.astype(np.float32) / 255.0
    n = a.shape[0] // 2
    q = [a[:n, :n], a[:n, n:2 * n], a[n:2 * n, :n], a[n:2 * n, n:2 * n]]
    return np.concatenate([x.reshape(-1, 3).mean(axis=0) for x in q])


class MosaicEngine:
    def __init__(
        self,
        target: Image.Image,
        cols: int = 80,
        tile_px: int = 40,
        tint: float = 0.35,
        detail: float = 0.12,
        reuse_penalty: float = 0.003,
        seed: int = 7,
    ):
        self.cols = cols
        self.tile_px = tile_px
        self.tint = tint          # how far a tile is shifted toward the cell's color
        self.detail = detail      # how much of the real target shows through each tile
        self.reuse_penalty = reuse_penalty
        self.rng = np.random.default_rng(seed)

        target = target.convert("RGB")
        w, h = target.size
        self.rows = max(1, round(cols * h / w))
        self.width = cols * tile_px
        self.height = self.rows * tile_px
        self.target = np.asarray(target.resize((self.width, self.height), Image.LANCZOS), dtype=np.float32)

        # cell features (rows, cols, 12) and cell mean color (rows, cols, 3)
        small = np.asarray(target.resize((cols * 2, self.rows * 2), Image.BOX), dtype=np.float32) / 255.0
        f = np.zeros((self.rows, cols, 12), dtype=np.float32)
        for qy in range(2):
            for qx in range(2):
                f[:, :, (qy * 2 + qx) * 3:(qy * 2 + qx) * 3 + 3] = small[qy::2, qx::2]
        self.cell_feat = f.reshape(-1, 12)
        self.cell_mean = (
            self.cell_feat.reshape(-1, 4, 3).mean(axis=1).reshape(self.rows, cols, 3) * 255.0
        )

        # tile library
        self.tiles: List[np.ndarray] = []
        self.tile_names: List[str] = []
        self.tile_feat = np.zeros((0, 12), dtype=np.float32)
        self.tile_mean = np.zeros((0, 3), dtype=np.float32)

        # assignment
        self.assign = np.full((self.rows, cols), -1, dtype=np.int32)
        self.usage: List[int] = []

    # ------------------------------------------------------------------ library
    @property
    def n_cells(self) -> int:
        return self.rows * self.cols

    def add_tile(self, name: str, arr: np.ndarray) -> int:
        tid = len(self.tiles)
        self.tiles.append(arr)
        self.tile_names.append(name)
        f = features(arr)
        self.tile_feat = np.vstack([self.tile_feat, f[None, :]])
        self.tile_mean = np.vstack([self.tile_mean, arr.reshape(-1, 3).mean(axis=0)[None, :]])
        self.usage.append(0)
        return tid

    # ------------------------------------------------------------------ helpers
    def _dist_to_cell(self, cell_idx: int) -> np.ndarray:
        d = self.tile_feat - self.cell_feat[cell_idx]
        return (d * d).mean(axis=1)

    def _neighbor_ids(self, x: int, y: int) -> List[int]:
        out = []
        for dx, dy in NEIGHBORS8:
            nx, ny = x + dx, y + dy
            if 0 <= nx < self.cols and 0 <= ny < self.rows and self.assign[ny, nx] >= 0:
                out.append(int(self.assign[ny, nx]))
        return out

    # ------------------------------------------------------------------ building
    def build(self) -> None:
        """Full (re)assignment using every tile currently in the library."""
        self.assign[:] = -1
        self.usage = [0] * len(self.tiles)
        order = self.rng.permutation(self.n_cells)
        for ci in order:
            y, x = divmod(int(ci), self.cols)
            cost = self._dist_to_cell(ci) + self.reuse_penalty * np.asarray(self.usage, dtype=np.float32)
            nb = self._neighbor_ids(x, y)
            if nb:
                cost[nb] += 1.0  # never put the same photo next to itself
            t = int(np.argmin(cost))
            self.assign[y, x] = t
            self.usage[t] += 1

    def add_photo(self, name: str, data: bytes) -> Tuple[int, List[Tuple[int, int]]]:
        """Add one new photo and swap it into the cells where it fits best.

        Returns (tile_id, [(x, y), ...]) of the cells that changed.
        """
        tid = self.add_tile(name, prepare_tile(data, self.tile_px))
        if self.assign.max() < 0:  # mosaic not built yet
            return tid, []

        d_new = self._dist_to_cell_all(tid)
        cur = self.assign.reshape(-1)
        d_cur = ((self.tile_feat[cur] - self.cell_feat) ** 2).mean(axis=1)
        usage = np.asarray(self.usage, dtype=np.float32)
        cost_cur = d_cur + self.reuse_penalty * (usage[cur] - 1)
        gain = cost_cur - d_new  # new tile has usage 0
        # a fair share of the grid, so one upload doesn't take over the picture
        budget = max(1, int(round(1.5 * self.n_cells / len(self.tiles))))
        chosen: List[Tuple[int, int]] = []
        blocked = set()
        min_cells = 4      # every upload shows up, even if only slightly worse than the old tile
        tolerance = 0.03
        for ci in np.argsort(-gain):
            if len(chosen) >= budget:
                break
            if gain[ci] <= 0 and (len(chosen) >= min_cells or gain[ci] < -tolerance):
                break
            y, x = divmod(int(ci), self.cols)
            if (x, y) in blocked:
                continue
            chosen.append((x, y))
            for dx, dy in NEIGHBORS8:
                blocked.add((x + dx, y + dy))
        for x, y in chosen:
            old = int(self.assign[y, x])
            self.usage[old] -= 1
            self.assign[y, x] = tid
            self.usage[tid] += 1
        return tid, chosen

    def _dist_to_cell_all(self, tid: int) -> np.ndarray:
        d = self.cell_feat - self.tile_feat[tid]
        return (d * d).mean(axis=1)

    # ------------------------------------------------------------------ rendering
    def render_cell(self, x: int, y: int) -> np.ndarray:
        tid = int(self.assign[y, x])
        p = self.tile_px
        if tid < 0:
            return np.full((p, p, 3), 20, dtype=np.uint8)
        tile = self.tiles[tid].astype(np.float32)
        shift = self.cell_mean[y, x] - self.tile_mean[tid]
        adj = tile + self.tint * shift  # brightness / color adjustment
        block = self.target[y * p:(y + 1) * p, x * p:(x + 1) * p]
        adj = (1 - self.detail) * adj + self.detail * block
        return np.clip(adj, 0, 255).astype(np.uint8)

    def render_cell_jpeg(self, x: int, y: int) -> bytes:
        buf = io.BytesIO()
        Image.fromarray(self.render_cell(x, y)).save(buf, "JPEG", quality=90)
        return buf.getvalue()

    def render_full(self) -> Image.Image:
        p = self.tile_px
        canvas = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        for y in range(self.rows):
            for x in range(self.cols):
                canvas[y * p:(y + 1) * p, x * p:(x + 1) * p] = self.render_cell(x, y)
        return Image.fromarray(canvas)

    def stats(self) -> Dict[str, Optional[float]]:
        used = [u for u in self.usage if u > 0]
        return {
            "photos": len(self.tiles),
            "cells": self.n_cells,
            "photos_used": len(used),
            "max_reuse": max(self.usage) if self.usage else 0,
        }
