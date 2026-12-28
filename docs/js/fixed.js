// Fixed (non-photo) tiles: "2027" built from coloured tiles.

const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const DIGITS = {
  2: ['.XX.', 'X..X', '...X', '..X.', '.X..', 'X...', 'XXXX'],
  0: ['.XX.', 'X..X', 'X..X', 'X..X', 'X..X', 'X..X', '.XX.'],
  7: ['XXXX', '...X', '..X.', '..X.', '.X..', '.X..', '.X..'],
};
const DIGIT_COLORS = ['#e2631f', '#f0a30a', '#1f9d8a', '#d93b30'].map(hex);   // terracotta, mustard, teal, brick

/** Returns an array (cols*rows) of null or { c: [r,g,b], kind: 'leaf' | 'orb' | 'flat' }. */
export function designFixed(cols, rows) {
  const out = new Array(cols * rows).fill(null);
  const set = (x, y, c, kind) => { if (x >= 0 && y >= 0 && x < cols && y < rows) out[y * cols + x] = { c, kind }; };
  const B = 3;                                              // the garland picture covers about this many cells
  // "2027" in the bottom-right, every pixel a framed colour tile
  const gw = 4, gap = 1, w = 4 * gw + 3 * gap, h = 7;
  const x0 = cols - B - 2 - w, y0 = rows - B - 2 - h;
  [...'2027'].forEach((ch, i) => {
    DIGITS[ch].forEach((row, r) => [...row].forEach((v, c) => {
      if (v === 'X') set(x0 + i * (gw + gap) + c, y0 + r, DIGIT_COLORS[i], 'framed');
    }));
  });
  return out;
}
