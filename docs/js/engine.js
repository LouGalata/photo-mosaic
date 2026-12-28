// Mosaic engine (browser port of mosaic/engine.py).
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
    this.cellFeat = new Float32Array(this.nCells * 12);
    this.cellMean = new Float32Array(this.nCells * 3);
    for (let y = 0; y < this.rows; y++) {
      for (let x = 0; x < this.cols; x++) {
        const { f, m } = featuresOf(this.targetData, tw, x * tp, y * tp, tp);
        const ci = y * this.cols + x;
        this.cellFeat.set(f, ci * 12); this.cellMean.set(m, ci * 3);
      }
    }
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
      if (blocked.has(ci)) continue;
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
    if (tid < 0) { for (let i = 0; i < out.length; i += 4) { out[i] = out[i + 1] = out[i + 2] = 20; out[i + 3] = 255; } return this._cellImg; }
    const tile = this.tiles[tid], tm = this.tileMean[tid], W = this.targetW, td = this.targetData, tp = this.tp, k = tp / n;
    const sr = this.tint * (this.cellMean[ci * 3] - tm[0]);
    const sg = this.tint * (this.cellMean[ci * 3 + 1] - tm[1]);
    const sb = this.tint * (this.cellMean[ci * 3 + 2] - tm[2]);
    const a = 1 - this.detail, b = this.detail;
    for (let py = 0; py < n; py++) {
      for (let px = 0; px < n; px++) {
        const i = (py * n + px) * 4, j = ((y * tp + ((py * k) | 0)) * W + x * tp + ((px * k) | 0)) * 4;
        out[i] = a * (tile[i] + sr) + b * td[j];
        out[i + 1] = a * (tile[i + 1] + sg) + b * td[j + 1];
        out[i + 2] = a * (tile[i + 2] + sb) + b * td[j + 2];
        out[i + 3] = 255;
      }
    }
    this._frame(out);
    return this._cellImg;
  }

  /** Same festive frame on every photo: red band, gold line, snow dots in the corners. */
  _frameOverlay() {
    const n = this.tilePx;
    if (this._fo && this._fo.n === n) return this._fo.px;
    const c = document.createElement('canvas'); c.width = c.height = n;
    const g = c.getContext('2d'), w = Math.max(3, Math.round(n * 0.05)), l = Math.max(1, Math.round(n * 0.018));
    g.fillStyle = '#b3202e'; g.fillRect(0, 0, n, n);
    g.clearRect(w, w, n - 2 * w, n - 2 * w);
    g.strokeStyle = '#f2c14e'; g.lineWidth = l; g.strokeRect(w - l / 2, w - l / 2, n - 2 * w + l, n - 2 * w + l);
    g.strokeStyle = 'rgba(255,255,255,.75)'; g.lineWidth = Math.max(1, l * 0.6); g.setLineDash([l * 1.2, w * 1.1]);
    g.strokeRect(w / 2, w / 2, n - w, n - w);
    g.setLineDash([]); g.fillStyle = '#1f7a45';
    const r = w * 0.95;
    for (const [cx, cy] of [[w, w], [n - w, w], [w, n - w], [n - w, n - w]]) { g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fill(); }
    g.fillStyle = '#fff';
    for (const [cx, cy] of [[w, w], [n - w, w], [w, n - w], [n - w, n - w]]) { g.beginPath(); g.arc(cx, cy, r * 0.35, 0, 7); g.fill(); }
    this._fo = { n, px: g.getImageData(0, 0, n, n).data };
    return this._fo.px;
  }

  _frame(out) {
    const f = this._frameOverlay();
    for (let i = 0; i < out.length; i += 4) {
      const a = f[i + 3]; if (!a) continue;
      const k = a / 255;
      out[i] = out[i] * (1 - k) + f[i] * k; out[i + 1] = out[i + 1] * (1 - k) + f[i + 1] * k; out[i + 2] = out[i + 2] * (1 - k) + f[i + 2] * k;
    }
  }

  /** Fixed "2027" in the bottom-right corner, drawn above the photos. */
  _badge(ctx) {
    const n = this.tilePx, h = n * 1.6, w = n * 4.4, m = n * 0.35;
    const x = this.width - w - m, y = this.height - h - m;
    ctx.save();
    ctx.fillStyle = 'rgba(10,12,28,.78)'; ctx.strokeStyle = '#f2c14e'; ctx.lineWidth = Math.max(2, n * 0.05);
    ctx.beginPath(); ctx.roundRect(x, y, w, h, n * 0.2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#f7d774'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = `800 ${Math.round(h * 0.72)}px "Futura","Helvetica Neue",Arial,sans-serif`;
    ctx.fillText('2027', x + w / 2, y + h / 2 + h * 0.04, w * 0.9);
    ctx.restore();
  }

  drawCell(ctx, x, y) {
    const n = this.tilePx;
    ctx.putImageData(this._renderCell(x, y), x * n, y * n);
    const bx = this.width - n * 4.75, by = this.height - n * 1.95;      // redraw the badge if this cell touches it
    if ((x + 1) * n > bx && (y + 1) * n > by) this._badge(ctx);
  }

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
