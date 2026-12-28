// Fixed (non-photo) tiles: "2027" built from coloured tiles.

const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
const G = {
  H: ['X...X', 'X...X', 'X...X', 'XXXXX', 'X...X', 'X...X', 'X...X'],
  A: ['.XXX.', 'X...X', 'X...X', 'XXXXX', 'X...X', 'X...X', 'X...X'],
  P: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X....', 'X....', 'X....'],
  Y: ['X...X', 'X...X', '.X.X.', '..X..', '..X..', '..X..', '..X..'],
  N: ['X...X', 'XX..X', 'X.X.X', 'X..XX', 'X...X', 'X...X', 'X...X'],
  E: ['XXXXX', 'X....', 'X....', 'XXXX.', 'X....', 'X....', 'XXXXX'],
  W: ['X...X', 'X...X', 'X...X', 'X.X.X', 'X.X.X', 'XX.XX', 'X...X'],
  R: ['XXXX.', 'X...X', 'X...X', 'XXXX.', 'X.X..', 'X..X.', 'X...X'],
  2: ['.XXX.', 'X...X', '....X', '...X.', '..X..', '.X...', 'XXXXX'],
  0: ['.XXX.', 'X...X', 'X..XX', 'X.X.X', 'XX..X', 'X...X', '.XXX.'],
  7: ['XXXXX', '....X', '...X.', '..X..', '.X...', '.X...', '.X...'],
};
const LINES = ['HAPPY', 'NEW YEAR', '2027'];
const COLORS = ['#e2631f', '#f0a30a', '#1f9d8a', '#d93b30', '#7a9a2e'].map(hex);   // terracotta, mustard, teal, brick, olive

/** Returns an array (cols*rows) of null or { c: [r,g,b], kind: 'leaf' | 'orb' | 'flat' }. */
export function designFixed(cols, rows) {
  const out = new Array(cols * rows).fill(null);
  const set = (x, y, c, kind) => { if (x >= 0 && y >= 0 && x < cols && y < rows) out[y * cols + x] = { c, kind }; };
  const widthOf = t => [...t].reduce((n, ch) => n + (ch === ' ' ? 3 : 6), -1);
  const total = LINES.length * 7 + (LINES.length - 1) * 2;
  let y = Math.round((rows - total) / 2), k = 0;
  for (const line of LINES) {
    let x = Math.round((cols - widthOf(line)) / 2);
    for (const ch of line) {
      if (ch === ' ') { x += 3; continue; }
      G[ch].forEach((row, r) => [...row].forEach((v, c) => { if (v === 'X') set(x + c, y + r, COLORS[k % COLORS.length], 'framed'); }));
      x += 6; k++;
    }
    y += 9;
  }
  return out;
}
