// Mosaic engine (browser port of mosaic/engine.py).
import { designFixed } from './fixed.js?v=10';
const NB = [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]];

export function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// 2x2 quadrant mean colours (12 floats in [0,1]) + overall mean (3 floats, 0..255)
function featuresOf(d, stride, x0, y0, n) {
  const h = n >> 1, f = new Float32Array(12);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const q = (y >= h ? 2 : 0) + (x >= h ? 1 : 0);
      const i = ((y0 + y) * stride + x0 + x) * 4;
      f[q * 3] += d[i]; f[q * 3 + 1] += d[i + 1]; f[q * 3 + 2] += d[i + 2];
    }
  }
  const area = h * h * 255;
  for (let k = 0; k < 12; k++) f[k] /= area;
  const m = new Float32Array(3);
  for (let c = 0; c < 3; c++) m[c] = ((f[c] + f[3 + c] + f[6 + c] + f[9 + c]) / 4) * 255;
  return { f, m };
}

export class MosaicEngine {
  constructor({ cols = 80, tilePx = 32, tint = 0.35, detail = 0.12, reusePenalty = 0.003, seed = 7 } = {}) {
    this.cols = cols; this.tilePx = tilePx; this.tint = tint; this.detail = detail;
    this.reusePenalty = reusePenalty; this.seed = seed;
    this.tiles = []; this.tileNames = []; this.tileFeat = []; this.tileMean = []; this.usage = [];
    this.built = false;
    this.letterMode = 'photos';   // 'photos' = lettering made of tinted photos, 'solid' = flat tiles
    this.letterTint = 0.8;
    this._tc = document.createElement('canvas');
    this._tc.width = this._tc.height = tilePx;
    this._tctx = this._tc.getContext('2d', { willReadFrequently: true });
    this._tctx.imageSmoothingQuality = 'high';
    this._cellImg = new ImageData(tilePx, tilePx);
  }

  get nCells() { return this.rows * this.cols; }
  get width() { return this.cols * this.tilePx; }
  get height() { return this.rows * this.tilePx; }

  /** Set (or change) the picture the mosaic reproduces. Call build() afterwards. */
  setTarget(img) {
    const w = img.naturalWidth || img.width, h = img.naturalHeight || img.height;
    this.rows = Math.max(1, Math.round((this.cols * h) / w));
    // The target only needs ~48 px per cell: it drives matching and a faint overlay.
    const tp = this.tp = Math.min(this.tilePx, 48) & ~1, tw = this.targetW = this.cols * tp, th = this.rows * tp;
    const c = document.createElement('canvas');
    c.width = tw; c.height = th;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(img, 0, 0, tw, th);
    this.targetData = ctx.getImageData(0, 0, tw, th).data;
    this.letters = designFixed(this.cols, this.rows);
    this.isLetter = new Uint8Array(this.nCells);
    if (this.letterMode === 'photos') {           // paint the lettering colours into the target so photos are matched and tinted to them
      this.letters.forEach((f, ci) => {
        if (!f) return;
        this.isLetter[ci] = 1;
        const x0 = (ci % this.cols) * tp, y0 = Math.floor(ci / this.cols) * tp;
        for (let y = 0; y < tp; y++) for (let x = 0; x < tp; x++) {
          const i = ((y0 + y) * tw + x0 + x) * 4;
          this.targetData[i] = f.c[0]; this.targetData[i + 1] = f.c[1]; this.targetData[i + 2] = f.c[2];
        }
      });
    }
    this.cellFeat = new Float32Array(this.nCells * 12);
    this.cellMean = new Float32Array(this.nCells * 3);
    for (let y = 0; y < this.rows; y++) {
      for (let x = 0; x < this.cols; x++) {
        const { f, m } = featuresOf(this.targetData, tw, x * tp, y * tp, tp);
        const ci = y * this.cols + x;
        this.cellFeat.set(f, ci * 12); this.cellMean.set(m, ci * 3);
      }
    }
    this.fixed = this.letterMode === 'photos' ? new Array(this.nCells).fill(null) : this.letters;
    this.assign = new Int32Array(this.nCells).fill(-1);
    this.built = false;
    this.usage = this.tiles.map(() => 0);
  }

  reset() {
    this.tiles = []; this.tileNames = []; this.tileFeat = []; this.tileMean = []; this.usage = [];
    if (this.assign) this.assign.fill(-1);
    this.built = false;
  }

  /** Add a photo (any CanvasImageSource) to the library. Returns its tile id. */
  addTile(name, src) {
    const n = this.tilePx;
    const sw = src.naturalWidth || src.width, sh = src.naturalHeight || src.height;
    const s = Math.min(sw, sh);
    this._tctx.clearRect(0, 0, n, n);
    this._tctx.drawImage(src, (sw - s) / 2, (sh - s) / 2, s, s, 0, 0, n, n);
    const d = this._tctx.getImageData(0, 0, n, n).data;
    const { f, m } = featuresOf(d, n, 0, 0, n);
    this.tiles.push(d); this.tileNames.push(name); this.tileFeat.push(f); this.tileMean.push(m); this.usage.push(0);
    return this.tiles.length - 1;
  }

  _dist(f, ci) {
    const cf = this.cellFeat, o = ci * 12;
    let d = 0;
    for (let k = 0; k < 12; k++) { const e = f[k] - cf[o + k]; d += e * e; }
    return d / 12;
  }

  _neighbors(x, y) {
    const out = [];
    for (const [dx, dy] of NB) {
      const nx = x + dx, ny = y + dy;
      if (nx >= 0 && nx < this.cols && ny >= 0 && ny < this.rows) {
        const a = this.assign[ny * this.cols + nx];
        if (a >= 0) out.push(a);
      }
    }
    return out;
  }

  /** Full assignment from every photo in the library. */
  build() {
    const rng = mulberry32(this.seed), N = this.nCells, T = this.tiles.length;
    this.assign.fill(-1); this.usage = new Array(T).fill(0);
    if (!T) { this.built = false; return; }
    const order = Array.from({ length: N }, (_, i) => i);
    for (let i = N - 1; i > 0; i--) { const j = Math.floor(rng() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; }
    const cost = new Float32Array(T);
    for (const ci of order) {
      if (this.fixed[ci]) continue;
      const y = Math.floor(ci / this.cols), x = ci % this.cols;
      for (let t = 0; t < T; t++) cost[t] = this._dist(this.tileFeat[t], ci) + this.reusePenalty * this.usage[t];
      for (const id of this._neighbors(x, y)) cost[id] += 1;
      let best = 0;
      for (let t = 1; t < T; t++) if (cost[t] < cost[best]) best = t;
      this.assign[ci] = best; this.usage[best]++;
    }
    this.built = true;
  }

  /** Add one photo and swap it into the cells where it fits best. Returns changed cells [{x,y}]. */
  addPhoto(name, src) {
    const tid = this.addTile(name, src);
    if (!this.built) return { tid, cells: [] };
    const N = this.nCells, gain = new Float32Array(N), f = this.tileFeat[tid];
    for (let ci = 0; ci < N; ci++) {
      const cur = this.assign[ci];
      if (cur < 0) { gain[ci] = -1; continue; }
      const costCur = this._dist(this.tileFeat[cur], ci) + this.reusePenalty * (this.usage[cur] - 1);
      gain[ci] = costCur - this._dist(f, ci);
    }
    const idx = Array.from({ length: N }, (_, i) => i).sort((a, b) => gain[b] - gain[a]);
    const budget = Math.max(1, Math.round((1.5 * N) / this.tiles.length));
    const minCells = 4, tolerance = 0.03;
    const chosen = [], blocked = new Set();
    for (const ci of idx) {
      if (chosen.length >= budget) break;
      if (gain[ci] <= 0 && (chosen.length >= minCells || gain[ci] < -tolerance)) break;
      const y = Math.floor(ci / this.cols), x = ci % this.cols;
      if (blocked.has(ci) || this.assign[ci] < 0) continue;
      chosen.push({ x, y });
      for (const [dx, dy] of NB) blocked.add((y + dy) * this.cols + x + dx);
    }
    for (const { x, y } of chosen) {
      const ci = y * this.cols + x;
      this.usage[this.assign[ci]]--; this.assign[ci] = tid; this.usage[tid]++;
    }
    return { tid, cells: chosen };
  }

  /** Render one cell into the shared ImageData (tinted + a touch of the real target). */
  _renderCell(x, y) {
    const n = this.tilePx, ci = y * this.cols + x, tid = this.assign[ci], out = this._cellImg.data;
    if (this.fixed[ci]) return this._renderFixed(this.fixed[ci]);
    if (tid < 0) { for (let i = 0; i < out.length; i += 4) { out[i] = out[i + 1] = out[i + 2] = 20; out[i + 3] = 255; } return this._cellImg; }
    const tile = this.tiles[tid], tm = this.tileMean[tid], W = this.targetW, td = this.targetData, tp = this.tp, k = tp / n;
    const L = this.isLetter[ci], tn = L ? Math.max(this.tint, this.letterTint) : this.tint, dt = L ? Math.max(this.detail, 0.2) : this.detail;
    const sr = tn * (this.cellMean[ci * 3] - tm[0]);
    const sg = tn * (this.cellMean[ci * 3 + 1] - tm[1]);
    const sb = tn * (this.cellMean[ci * 3 + 2] - tm[2]);
    const a = 1 - dt, b = dt;
    for (let py = 0; py < n; py++) {
      for (let px = 0; px < n; px++) {
        const i = (py * n + px) * 4, j = ((y * tp + ((py * k) | 0)) * W + x * tp + ((px * k) | 0)) * 4;
        out[i] = a * (tile[i] + sr) + b * td[j];
        out[i + 1] = a * (tile[i + 1] + sg) + b * td[j + 1];
        out[i + 2] = a * (tile[i + 2] + sb) + b * td[j + 2];
        out[i + 3] = 255;
      }
    }
    return this._cellImg;
  }

  /** Fixed tile: solid colour with a bevel; leaves get texture, orbs get a shiny ball. */
  _renderFixed(fx) {
    const n = this.tilePx, out = this._cellImg.data, [r, g, b] = fx.c, bev = Math.max(2, n * 0.05);
    for (let py = 0; py < n; py++) {
      for (let px = 0; px < n; px++) {
        const i = (py * n + px) * 4;
        let k = 1;
        if (fx.kind === 'orb') {
          const u = (px + 0.5) / n * 2 - 1, v = (py + 0.5) / n * 2 - 1, d2 = u * u + v * v;
          const hl = Math.max(0, 1 - ((u + 0.35) ** 2 + (v + 0.4) ** 2) * 9);
          if (d2 > 0.62) { out[i] = 14; out[i + 1] = 60; out[i + 2] = 34; out[i + 3] = 255; continue; }
          k = 1.1 - 0.45 * d2;
          out[i] = Math.min(255, r * k + 200 * hl); out[i + 1] = Math.min(255, g * k + 200 * hl); out[i + 2] = Math.min(255, b * k + 200 * hl); out[i + 3] = 255;
          continue;
        }
        if (fx.kind === 'framed') {
          const fw = Math.max(3, n * 0.1), e = Math.min(px, py, n - 1 - px, n - 1 - py);
          if (e < fw) { const c = e < fw * 0.4 ? 0.55 : 1; out[i] = 26 * c + 8; out[i + 1] = 24 * c + 8; out[i + 2] = 48 * c + 8; out[i + 3] = 255; continue; }
          k = 1.12 - 0.3 * ((px + py) / (2 * n));
        }
        if (fx.kind === 'solid') {
          const ed = Math.max(1, Math.round(n * 0.07));
          if (px >= n - ed || py >= n - ed) k = 0.88;
          out[i] = r * k; out[i + 1] = g * k; out[i + 2] = b * k; out[i + 3] = 255;
          continue;
        }
        if (fx.kind === 'leaf') k = 0.85 + 0.3 * Math.abs(Math.sin((px + py) * 0.35 + (px - py) * 0.05));
        if (px < bev || py < bev) k *= 1.18; else if (px >= n - bev || py >= n - bev) k *= 0.75;
        out[i] = Math.min(255, r * k); out[i + 1] = Math.min(255, g * k); out[i + 2] = Math.min(255, b * k); out[i + 3] = 255;
      }
    }
    return this._cellImg;
  }

  drawCell(ctx, x, y) { ctx.putImageData(this._renderCell(x, y), x * this.tilePx, y * this.tilePx); }

  /** A standalone canvas of one cell (for the "pop" animation). */
  cellCanvas(x, y) {
    const c = document.createElement('canvas');
    c.width = c.height = this.tilePx;
    c.getContext('2d').putImageData(this._renderCell(x, y), 0, 0);
    return c;
  }

  renderAll(ctx) {
    for (let y = 0; y < this.rows; y++) for (let x = 0; x < this.cols; x++) this.drawCell(ctx, x, y);
  }

  stats() {
    const used = this.usage.filter(u => u > 0).length;
    return { photos: this.tiles.length, cells: this.nCells || 0, used, maxReuse: this.usage.length ? Math.max(...this.usage) : 0 };
  }
}
