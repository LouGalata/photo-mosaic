import { MosaicEngine } from './engine.js?v=10';
import { MockDrive, GoogleDrive } from './drive.js?v=10';

const $ = id => document.getElementById(id);
const view = $('view'), stage = $('stage'), cv = $('cv'), ctx = cv.getContext('2d');
const SMALL_SCREEN = matchMedia('(max-width: 700px), (pointer: coarse)').matches;
// phones cannot handle huge canvases, so they default to 64 px per photo
const TILE = [64, 96, 128, 160, 192].includes(+localStorage.getItem('mosaic.tile')) ? +localStorage.getItem('mosaic.tile') : (SMALL_SCREEN ? 64 : 128);
const MAX_COLS = Math.min(70, Math.floor(12000 / TILE));      // keeps the canvas at a size browsers can handle
const engine = new MosaicEngine({ cols: Math.min(60, MAX_COLS), tilePx: TILE, tint: 0.2, detail: 0.06 });
let source = null, seen = new Set(), busy = false, scale = 1, tx = 0, ty = 0;

// ---------------------------------------------------------------- pan / zoom
const apply = () => { stage.style.transform = `translate(${tx}px,${ty}px) scale(${scale})`; };
function fit() {
  scale = Math.min(innerWidth / engine.width, innerHeight / engine.height) * 0.96;
  tx = (innerWidth - engine.width * scale) / 2; ty = (innerHeight - engine.height * scale) / 2; apply();
}
view.addEventListener('wheel', e => {
  e.preventDefault();
  const ns = Math.min(Math.max(scale * Math.exp(-e.deltaY * 0.0015), 0.05), 8);
  tx = e.clientX - ((e.clientX - tx) * ns) / scale; ty = e.clientY - ((e.clientY - ty) * ns) / scale; scale = ns; apply();
}, { passive: false });
// one finger drags, two fingers pinch-zoom (mouse: drag + wheel)
const ptrs = new Map(); let drag = null, pinch = null;
const dist = () => { const [a, b] = [...ptrs.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
view.addEventListener('pointerdown', e => {
  ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY }); view.setPointerCapture(e.pointerId); view.classList.add('drag');
  if (ptrs.size === 1) drag = { x: e.clientX - tx, y: e.clientY - ty };
  else if (ptrs.size === 2) {
    const [a, b] = [...ptrs.values()]; drag = null;
    pinch = { d: dist(), s: scale, cx: (a.x + b.x) / 2, cy: (a.y + b.y) / 2, tx, ty };
  }
});
view.addEventListener('pointermove', e => {
  if (!ptrs.has(e.pointerId)) return;
  ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pinch && ptrs.size === 2) {
    const ns = Math.min(Math.max(pinch.s * dist() / pinch.d, 0.05), 8);
    tx = pinch.cx - (pinch.cx - pinch.tx) * ns / pinch.s; ty = pinch.cy - (pinch.cy - pinch.ty) * ns / pinch.s; scale = ns; apply();
  } else if (drag) { tx = e.clientX - drag.x; ty = e.clientY - drag.y; apply(); }
});
const endPtr = e => {
  ptrs.delete(e.pointerId); pinch = null;
  if (ptrs.size === 1) { const [p] = [...ptrs.values()]; drag = { x: p.x - tx, y: p.y - ty }; }
  else { drag = null; view.classList.remove('drag'); }
};
view.addEventListener('pointerup', endPtr); view.addEventListener('pointercancel', endPtr);
addEventListener('resize', fit);

// ---------------------------------------------------------------- ui helpers
function setStats() {
  const s = engine.stats();
  $('s-photos').textContent = s.photos; $('s-cells').textContent = s.cells;
  $('s-used').textContent = s.used; $('s-max').textContent = '×' + s.maxReuse;
}
function log(t) {
  const el = $('log'), d = document.createElement('div');
  d.textContent = t; el.prepend(d); while (el.children.length > 7) el.lastChild.remove();
}
function status(t, on) { $('src').textContent = t; $('live').classList.toggle('on', !!on); }
function progress(t) { const o = $('loading'); o.style.display = t ? 'flex' : 'none'; $('loading-text').textContent = t || ''; }
const tick = () => new Promise(r => setTimeout(r));

function resizeCanvas() {
  cv.width = engine.width; cv.height = engine.height;
  stage.style.width = engine.width + 'px'; stage.style.height = engine.height + 'px';
  const o = $('original'); o.width = engine.width; o.height = engine.height;
  if (engine.targetImg) {
    const og = o.getContext('2d'), n = engine.tilePx;
    og.drawImage(engine.targetImg, 0, 0, o.width, o.height);
    engine.letters.forEach((f, ci) => { if (f) { og.fillStyle = `rgb(${f.c})`; og.fillRect((ci % engine.cols) * n, Math.floor(ci / engine.cols) * n, n, n); } });
  }
}

function pop(x, y) {
  const c = engine.cellCanvas(x, y), p = engine.tilePx;
  c.className = 'pop'; c.style.cssText = `left:${x * p}px;top:${y * p}px;width:${p}px;height:${p}px`;
  stage.appendChild(c); setTimeout(() => c.remove(), 2300);
}

// ---------------------------------------------------------------- loading photos
async function loadItems(items, label) {
  // load in small parallel batches so the page stays responsive
  const out = []; loadItems.failed = 0; loadItems.firstError = '';
  for (let i = 0; i < items.length; i += 12) {
    const batch = items.slice(i, i + 12);
    const res = await Promise.all(batch.map(it => it.load().then(img => ({ it, img }), e => {
      console.warn('skip', it.name, e); loadItems.failed++; loadItems.firstError ||= `${it.name}: ${e.message || e}`; return null; })));
    out.push(...res.filter(Boolean));
    progress(`${label} ${Math.min(i + 12, items.length)} / ${items.length}`);
    await tick();
  }
  return out;
}

let buildId = 0;
async function initialBuild() {
  const my = ++buildId, src = source;      // a newer build (e.g. Connect pressed meanwhile) cancels this one
  progress('Reading photos…');
  const items = await src.list();
  if (my !== buildId) return;
  if (src.scan) {
    const sc = src.scan;
    log(`Drive: ${sc.matches} folder(s) named like that, ${sc.folders} folder(s) scanned, ${sc.images} image file(s), ${sc.other} other file(s)`);
  }
  const loaded = await loadItems(items, 'Preparing photos');
  if (my !== buildId) return;
  if (loadItems.failed) log(`⚠ ${loadItems.failed} of ${items.length} photos could not be read (${loadItems.firstError})`);
  if (!items.length) status('⚠ Folder found, but it contains no image files', false);
  engine.reset(); seen = new Set();
  for (const { it, img } of loaded) { engine.addTile(it.name, img); seen.add(it.id); }
  progress('Building mosaic…'); await tick();
  engine.setTarget(engine.targetImg); resizeCanvas();   // setTarget keeps the library, resets the grid
  engine.tiles.length && engine.build();
  engine.renderAll(ctx);
  setStats(); progress(null); fit();
}

async function poll() {
  if (busy || !source || !engine.built) return;
  busy = true;
  try {
    const fresh = (await source.list()).filter(it => !seen.has(it.id));
    for (const it of fresh) {
      seen.add(it.id);
      let img; try { img = await it.load(); } catch (e) { console.warn('skip', it.name, e); continue; }
      const { cells } = engine.addPhoto(it.name, img);
      cells.forEach(({ x, y }) => { engine.drawCell(ctx, x, y); pop(x, y); });
      setStats(); log(`＋ ${it.name} → ${cells.length} cells`);
    }
  } catch (e) { status('⚠ ' + e.message, false); }
  busy = false;
}
setInterval(poll, 2500);

// ---------------------------------------------------------------- controls
$('fit').onclick = fit;
$('sim').onclick = () => { if (source instanceof MockDrive) { source.simulateUpload(); poll(); } else log('Simulating uploads only works with the mock Drive'); };

$('photos').onchange = e => {
  if (!(source instanceof MockDrive)) return log('Switch back to the mock Drive to add local photos');
  source.addFiles(e.target.files); poll(); e.target.value = '';
};
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => {
  e.preventDefault();
  if (source instanceof MockDrive) { source.addFiles(e.dataTransfer.files); poll(); }
});

$('target').onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  progress('Rebuilding for your picture…'); await tick();
  engine.targetImg = await createImageBitmap(f);
  engine.setTarget(engine.targetImg); resizeCanvas();
  engine.tiles.length && engine.build();
  engine.renderAll(ctx);
  setStats(); progress(null); fit(); e.target.value = '';
};

async function saveImage(maxWidth) {
  progress('Preparing the image…'); await tick();
  try {
    const k = maxWidth ? Math.min(1, maxWidth / cv.width) : 1;
    const c = document.createElement('canvas');
    c.width = Math.round(cv.width * k); c.height = Math.round(cv.height * k);
    const g = c.getContext('2d'); g.imageSmoothingQuality = 'high';
    g.drawImage(cv, 0, 0, c.width, c.height);
    const fr = $('frame'); if (fr.complete && fr.naturalWidth) g.drawImage(fr, 0, 0, c.width, c.height);
    const blob = await new Promise(r => c.toBlob(r, 'image/png'));
    if (!blob) throw new Error('your browser cannot make an image this big');
    const url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = `happy-2027-mosaic-${c.width}px.png`; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    log(`Saved ${c.width}×${c.height} PNG (${(blob.size / 1e6).toFixed(1)} MB)`);
  } catch (e) {
    log('⚠ Could not save: ' + e.message + (maxWidth ? '' : ' — try "Save standard size"'));
  }
  progress(null);
}
$('save').onclick = () => saveImage(4096);
$('savefull').onclick = () => saveImage(0);

const orig = $('original'), ob = $('orig');
ob.addEventListener('pointerdown', () => orig.classList.add('on'));
['pointerup', 'pointerleave'].forEach(n => ob.addEventListener(n, () => orig.classList.remove('on')));

const panel = $('panel');
if (SMALL_SCREEN) panel.classList.add('min');                 // start collapsed on phones so the mosaic is visible
$('min').onclick = () => panel.classList.toggle('min');
$('res').value = TILE; $('cols').max = MAX_COLS; $('cols').value = engine.cols; $('v-cols').textContent = engine.cols;
$('res').onchange = () => { localStorage.setItem('mosaic.tile', $('res').value); location.reload(); };
$('gid').value = localStorage.getItem('mosaic.clientId') || '';
$('gconnect').onclick = async () => {
  const id = $('gid').value.trim(); if (!id) return log('Paste your Google OAuth client ID first');
  localStorage.setItem('mosaic.clientId', id);
  try {
    status('Connecting to Google…', false);
    const g = new GoogleDrive(id, $('gfolder').value.trim() || 'mosaic');
    await g.connect(); source = g; await initialBuild();
    status('source: ' + g.label, true); log('Connected to ' + g.label);
  } catch (e) { status('⚠ ' + e.message, false); progress(null); }
};

let lookTimer = 0;
function applyLook() {
  const v = $('vis').value / 100;
  engine.tint = 0.5 * (1 - v) + 0.05;      // how far each photo is shifted toward the picture's colour
  engine.detail = 0.2 * (1 - v);           // how much of the real picture shows through
  $('v-vis').textContent = $('vis').value;
}
$('vis').oninput = () => {
  applyLook(); clearTimeout(lookTimer);
  lookTimer = setTimeout(() => engine.built && engine.renderAll(ctx), 60);
};
$('lettering').onchange = async () => {
  engine.letterMode = $('lettering').value;
  progress('Rebuilding…'); await tick();
  engine.setTarget(engine.targetImg); resizeCanvas();
  engine.tiles.length && engine.build();
  engine.renderAll(ctx); setStats(); progress(null);
};
$('letterTint').oninput = () => {
  engine.letterTint = $('letterTint').value / 100; $('v-lt').textContent = $('letterTint').value;
  clearTimeout(lookTimer); lookTimer = setTimeout(() => engine.built && engine.renderAll(ctx), 60);
};
$('cols').oninput = () => { $('v-cols').textContent = $('cols').value; };
$('cols').onchange = async () => {
  progress('Rebuilding…'); await tick();
  engine.cols = +$('cols').value;
  engine.setTarget(engine.targetImg); resizeCanvas();
  engine.tiles.length && engine.build();
  engine.renderAll(ctx); setStats(); progress(null); fit();
};

// ---------------------------------------------------------------- start
(async function start() {
  progress('Loading the Christmas picture…');
  const img = new Image(); img.src = 'target/happy-2027.png?v=10'; await img.decode();
  engine.targetImg = img; engine.setTarget(img); resizeCanvas();
  source = new MockDrive(1000, TILE);
  await initialBuild();
  if (source instanceof MockDrive) status('source: ' + source.label, true);
})();
