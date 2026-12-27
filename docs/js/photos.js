// Synthetic "holiday snapshots" for the mock Drive (browser port of make_photo).
function hsv(h, s, v) {
  h = ((h % 1) + 1) % 1; s = Math.min(Math.max(s, 0), 1); v = Math.min(Math.max(v, 0), 1);
  const i = Math.floor(h * 6), f = h * 6 - i, p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
  const [r, g, b] = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][i % 6];
  return [Math.round(r * 255), Math.round(g * 255), Math.round(b * 255)];
}
const rgba = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

export function makePhoto(rng, size = 128) {
  const U = (a, b) => a + (b - a) * rng();
  const I = (a, b) => Math.floor(U(a, b + 1));
  const pick = arr => arr[Math.floor(rng() * arr.length)];
  const V = 192; // draw in a 192-unit space, scaled to `size`

  let h;
  if (rng() < 0.55) h = pick([0, 0.02, 0.33, 0.38, 0.12, 0.6, 0.65, 0.97]) + U(-0.04, 0.04); else h = rng();
  const s = pick([U(0, 0.25), U(0.4, 1), U(0.6, 1)]);
  const v = pick([U(0.08, 0.35), U(0.3, 0.8), U(0.7, 1)]);
  const c1 = hsv(h, s, v), c2 = hsv(h + U(-0.12, 0.12), s * U(0.6, 1.1), v * U(0.5, 1.3));

  const cv = document.createElement('canvas');
  cv.width = cv.height = size;
  const ctx = cv.getContext('2d');
  ctx.scale(size / V, size / V);
  const ang = U(0, Math.PI * 2), ca = Math.cos(ang) / 2, sa = Math.sin(ang) / 2;
  const g = ctx.createLinearGradient((0.5 - ca) * V, (0.5 - sa) * V, (0.5 + ca) * V, (0.5 + sa) * V);
  g.addColorStop(0, rgba(c1)); g.addColorStop(1, rgba(c2));
  ctx.fillStyle = g; ctx.fillRect(0, 0, V, V);

  const circle = (x, y, r, fill) => { ctx.fillStyle = fill; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill(); };
  const kind = pick(['bokeh', 'bokeh', 'stripes', 'snow', 'tree', 'rings', 'gift']);
  if (kind === 'bokeh') {
    for (let k = I(6, 22); k > 0; k--) circle(I(0, V), I(0, V), I(4, 26), rgba(hsv(pick([0, 0.12, 0.15, 0.33, 0.6, 0.9]), U(0.3, 1), 1), U(0.25, 0.65)));
  } else if (kind === 'stripes') {
    const w = I(6, 20), col = rgba(hsv(pick([0, 0.33, 0]), 0.9, U(0.5, 1)), 0.5);
    ctx.fillStyle = col;
    for (let k = -V; k < V * 2; k += w * 2) { ctx.beginPath(); ctx.moveTo(k, 0); ctx.lineTo(k + w, 0); ctx.lineTo(k + w - V, V); ctx.lineTo(k - V, V); ctx.fill(); }
  } else if (kind === 'snow') {
    for (let k = I(30, 90); k > 0; k--) circle(I(0, V), I(0, V), I(1, 5), `rgba(255,255,255,${U(0.47, 1)})`);
  } else if (kind === 'tree') {
    const cx = I(V / 3, (2 * V) / 3), gc = rgba(hsv(U(0.28, 0.4), U(0.6, 1), U(0.25, 0.6)));
    for (let k = 0; k < 3; k++) {
      const top = 20 + k * 40;
      ctx.fillStyle = gc; ctx.beginPath(); ctx.moveTo(cx, top); ctx.lineTo(cx - 40 - k * 8, top + 60); ctx.lineTo(cx + 40 + k * 8, top + 60); ctx.fill();
    }
    ctx.fillStyle = 'rgb(90,55,30)'; ctx.fillRect(cx - 6, 140, 12, 30);
    for (let k = 0; k < 8; k++) circle(cx + I(-35, 35), I(50, 130), 4, rgba(hsv(pick([0, 0.12, 0.6]), 0.9, 1)));
  } else if (kind === 'rings') {
    const cx = I(0, V), cy = I(0, V);
    ctx.strokeStyle = rgba(hsv(h + 0.5, 0.8, 1), 0.6); ctx.lineWidth = 4;
    for (let r = 10; r < 200; r += I(12, 24)) { ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke(); }
  } else {
    const bw = I(60, 110), x0 = I(10, V - bw - 10), y0 = I(40, V - bw - 5);
    ctx.fillStyle = rgba(hsv(pick([0, 0.33, 0.6, 0]), 0.85, U(0.5, 0.95))); ctx.fillRect(x0, y0, bw, bw);
    ctx.fillStyle = 'rgb(250,210,80)';
    ctx.fillRect(x0 + bw / 2 - 5, y0, 10, bw); ctx.fillRect(x0, y0 + bw / 2 - 5, bw, 10);
  }
  return cv;
}
