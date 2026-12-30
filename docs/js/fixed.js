// Fixed (non-photo) tiles: "HAPPY NEW YEAR 2027" in pale-orange solid tiles (mask from lettering.js).
import { MASK } from './lettering.js?v=10';

const TOP = [255, 216, 176], BOT = [240, 162, 104];

/** Returns an array (cols*rows) of null or { c: [r,g,b], kind: 'solid' }. */
export function designFixed(cols, rows) {
  const out = new Array(cols * rows).fill(null);
  const ox = Math.floor((cols - MASK[0].length) / 2), oy = Math.floor((rows - MASK.length) / 2);
  MASK.forEach((line, y) => [...line].forEach((v, x) => {
    const cx = x + ox, cy = y + oy;
    if (v !== 'X' || cx < 0 || cy < 0 || cx >= cols || cy >= rows) return;
    const f = Math.min(1, Math.max(0, (y - 7) / 30));
    out[cy * cols + cx] = { c: TOP.map((t, i) => Math.round(t + (BOT[i] - t) * f)), kind: 'solid' };
  }));
  return out;
}
