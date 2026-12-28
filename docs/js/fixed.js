// Fixed (non-photo) tiles: a Christmas garland frame around the picture and "2027" built from coloured tiles.
import { mulberry32 } from './engine.js?v=4';

const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const GREENS = ['#0f4d2a', '#16653a', '#1c7a45', '#0b3d22'].map(hex);
const ORBS = ['#d62839', '#f2c14e', '#d62839', '#e8eef7', '#f2c14e', '#3b82d6'].map(hex);
const RED = hex('#b3202e'), PLATE = hex('#0c1226');
const DIGITS = {
  2: ['.XX.', 'X..X', '...X', '..X.', '.X..', 'X...', 'XXXX'],
  0: ['.XX.', 'X..X', 'X..X', 'X..X', 'X..X', 'X..X', '.XX.'],
  7: ['XXXX', '...X', '..X.', '..X.', '.X..', '.X..', '.X..'],
};
const DIGIT_COLORS = ['#f2c14e', '#e5383b', '#f2c14e', '#2fa866'].map(hex);

/** Returns an array (cols*rows) of null or { c: [r,g,b], kind: 'leaf' | 'orb' | 'flat' }. */
export function designFixed(cols, rows) {
  const out = new Array(cols * rows).fill(null), rng = mulberry32(2027);
  const set = (x, y, c, kind) => { if (x >= 0 && y >= 0 && x < cols && y < rows) out[y * cols + x] = { c, kind }; };
  const pick = a => a[Math.floor(rng() * a.length)];
  const B = 2;                                              // frame thickness in cells
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      const d = Math.min(x, y, cols - 1 - x, rows - 1 - y);  // 0 = outermost ring
      if (d >= B) continue;
      const corner = Math.min(x, cols - 1 - x) < 3 && Math.min(y, rows - 1 - y) < 3;
      if (corner) set(x, y, RED, 'flat');                   // red bow in each corner
      else if (d === 1 && rng() < 0.55) set(x, y, pick(ORBS), 'orb');
      else set(x, y, pick(GREENS), 'leaf');
    }
  }
  // "2027" in the bottom-right, on a dark plate
  const gw = 4, gap = 1, w = 4 * gw + 3 * gap, h = 7, pad = 1;
  const x0 = cols - B - 2 - w, y0 = rows - B - 2 - h;
  for (let y = y0 - pad; y < y0 + h + pad; y++) for (let x = x0 - pad; x < x0 + w + pad; x++) set(x, y, PLATE, 'flat');
  [...'2027'].forEach((ch, i) => {
    DIGITS[ch].forEach((row, r) => [...row].forEach((v, c) => {
      if (v === 'X') set(x0 + i * (gw + gap) + c, y0 + r, DIGIT_COLORS[i], 'flat');
    }));
  });
  return out;
}
