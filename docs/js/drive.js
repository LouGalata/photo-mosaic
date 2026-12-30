// Photo sources. Every source offers: label, async list() -> [{id, name, load()}].
// load() resolves to something drawable (ImageBitmap / canvas).
import { mulberry32 } from './engine.js?v=10';
import { makePhoto } from './photos.js?v=10';

/** Fake Drive folder: generated photos + anything the user drops in. */
export class MockDrive {
  constructor(count = 1000, photoSize = 128) {
    this.photoSize = photoSize;
    this.label = 'Mock Drive (in your browser)';
    this.items = [];
    this.uploads = 0;
    for (let i = 0; i < count; i++) this.items.push(this._generated(`photo_${String(i).padStart(4, '0')}.jpg`, 1000 + i));
  }
  _generated(name, seed) {
    return { id: name, name, load: async () => makePhoto(mulberry32(seed), this.photoSize) };
  }
  async list() { return this.items; }
  simulateUpload() {
    const n = ++this.uploads, seed = (Math.random() * 1e9) | 0;
    this.items.push(this._generated(`upload_${Date.now()}_${n}.jpg`, seed));
  }
  addFiles(files) {
    for (const f of files) {
      if (!f.type.startsWith('image/') && !/\.hei[cf]$/i.test(f.name)) continue;
      this.items.push({ id: `file:${f.name}:${f.size}:${f.lastModified}`, name: f.name, load: () => decodeBlob(f, f.name) });
    }
  }
}

function loadScript(src) {
  return new Promise((res, rej) => {
    if (document.querySelector(`script[src="${src}"]`)) return res();
    const s = document.createElement('script');
    s.src = src; s.onload = res; s.onerror = () => rej(new Error('Could not load ' + src));
    document.head.appendChild(s);
  });
}

// Decode any picture blob. HEIC/HEIF (iPhone photos) is converted in the browser, one at a time.
let heicQueue = Promise.resolve();
const isHeic = (blob, name = '') => /hei[cf]/i.test(blob.type) || /\.hei[cf]$/i.test(name);

export async function decodeBlob(blob, name = '') {
  const bmp = await decodeRaw(blob, name);
  const m = Math.max(bmp.width, bmp.height);
  if (m <= 256) return bmp;                 // keep phones' memory low: never hold full-size photos
  const k = 256 / m, c = document.createElement('canvas');
  c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); bmp.close?.();
  return c;
}

async function decodeRaw(blob, name = '') {
  if (!isHeic(blob, name)) {
    try { return await createImageBitmap(blob); } catch (e) { if (!/\.hei[cf]$/i.test(name)) throw e; }
  } else {
    try { return await createImageBitmap(blob); } catch (_) { /* Chrome/Edge cannot: convert below */ }
  }
  const run = heicQueue.then(async () => {
    await loadScript('https://cdn.jsdelivr.net/npm/heic2any@0.0.4/dist/heic2any.min.js');
    const out = await window.heic2any({ blob, toType: 'image/jpeg', quality: 0.6 });
    return createImageBitmap(Array.isArray(out) ? out[0] : out);
  });
  heicQueue = run.catch(() => {});
  return run;
}

/** Real Google Drive: reads the folder named `folderName` with read-only access. */
export class GoogleDrive {
  constructor(clientId, folderName = 'mosaic') {
    this.clientId = clientId; this.folderName = folderName;
    this.label = `Google Drive / ${folderName}`;
    this.token = null; this.expires = 0; this.folderId = null;
  }

  async connect() {
    await loadScript('https://accounts.google.com/gsi/client');
    await new Promise((resolve, reject) => {
      this.client = google.accounts.oauth2.initTokenClient({
        client_id: this.clientId,
        scope: 'https://www.googleapis.com/auth/drive.readonly',
        callback: r => {
          if (r.error) return reject(new Error(r.error_description || r.error));
          this.token = r.access_token; this.expires = Date.now() + (r.expires_in - 60) * 1000; resolve();
        },
        error_callback: e => reject(new Error(e.message || e.type)),
      });
      this.client.requestAccessToken();
    });
    const q = `mimeType='application/vnd.google-apps.folder' and name='${this.folderName}' and trashed=false`;
    const r = await this._api(`files?q=${encodeURIComponent(q)}&fields=files(id,name)&supportsAllDrives=true&includeItemsFromAllDrives=true`);
    if (!r.files.length) throw new Error(`No folder named "${this.folderName}" found in your Drive`);
    this.folderIds = r.files.map(f => f.id);   // use every folder with that name
    this.foundFolders = r.files.length;
  }

  _check() { if (Date.now() > this.expires) throw new Error('Google session expired — press Connect again'); }

  async _api(path) {
    this._check();
    const res = await fetch('https://www.googleapis.com/drive/v3/' + path, { headers: { Authorization: 'Bearer ' + this.token } });
    if (!res.ok) throw new Error(`Drive API ${res.status}`);
    return res.json();
  }

  async list() {
    const items = [], queue = [...this.folderIds], seenFolders = new Set(queue);
    let folders = 0, other = 0;
    while (queue.length) {
      const folder = queue.shift(); folders++;
      let page = '';
      do {
        const q = `'${folder}' in parents and trashed=false`;
        const r = await this._api(`files?q=${encodeURIComponent(q)}&pageSize=1000&orderBy=createdTime&fields=nextPageToken,files(id,name,mimeType,thumbnailLink)&supportsAllDrives=true&includeItemsFromAllDrives=true${page}`);
        for (const f of r.files) {
          if (f.mimeType === 'application/vnd.google-apps.folder') {
            if (!seenFolders.has(f.id)) { seenFolders.add(f.id); queue.push(f.id); }
          } else if (f.mimeType.startsWith('image/')) {
            items.push({ id: f.id, name: f.name, load: () => this._load(f) });
          } else other++;
        }
        page = r.nextPageToken ? `&pageToken=${r.nextPageToken}` : '';
      } while (page);
    }
    this.scan = { folders, images: items.length, other, matches: this.foundFolders };
    return items;
  }

  async _load(f) {
    if (f.thumbnailLink) {
      try {
        const r = await fetch(f.thumbnailLink.replace(/=s\d+$/, '=s160'));
        if (r.ok) return await decodeBlob(await r.blob(), f.name);
      } catch (_) { /* fall back to the full file */ }
    }
    this._check();
    const r = await fetch(`https://www.googleapis.com/drive/v3/files/${f.id}?alt=media`, { headers: { Authorization: 'Bearer ' + this.token } });
    if (!r.ok) throw new Error(`Download ${r.status}`);
    return decodeBlob(await r.blob(), f.name);
  }
}
