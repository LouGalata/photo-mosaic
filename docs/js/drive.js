// Photo sources. Every source offers: label, async list() -> [{id, name, load()}].
// load() resolves to something drawable (ImageBitmap / canvas).
import { mulberry32 } from './engine.js';
import { makePhoto } from './photos.js';

/** Fake Drive folder: generated photos + anything the user drops in. */
export class MockDrive {
  constructor(count = 1000) {
    this.label = 'Mock Drive (in your browser)';
    this.items = [];
    this.uploads = 0;
    for (let i = 0; i < count; i++) this.items.push(this._generated(`photo_${String(i).padStart(4, '0')}.jpg`, 1000 + i));
  }
  _generated(name, seed) {
    return { id: name, name, load: async () => makePhoto(mulberry32(seed)) };
  }
  async list() { return this.items; }
  simulateUpload() {
    const n = ++this.uploads, seed = (Math.random() * 1e9) | 0;
    this.items.push(this._generated(`upload_${Date.now()}_${n}.jpg`, seed));
  }
  addFiles(files) {
    for (const f of files) {
      if (!f.type.startsWith('image/')) continue;
      this.items.push({ id: `file:${f.name}:${f.size}:${f.lastModified}`, name: f.name, load: () => createImageBitmap(f) });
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
    const r = await this._api(`files?q=${encodeURIComponent(q)}&fields=files(id,name)`);
    if (!r.files.length) throw new Error(`No folder named "${this.folderName}" found in your Drive`);
    this.folderId = r.files[0].id;
  }

  _check() { if (Date.now() > this.expires) throw new Error('Google session expired — press Connect again'); }

  async _api(path) {
    this._check();
    const res = await fetch('https://www.googleapis.com/drive/v3/' + path, { headers: { Authorization: 'Bearer ' + this.token } });
    if (!res.ok) throw new Error(`Drive API ${res.status}`);
    return res.json();
  }

  async list() {
    const items = []; let page = '';
    do {
      const q = `'${this.folderId}' in parents and mimeType contains 'image/' and trashed=false`;
      const r = await this._api(`files?q=${encodeURIComponent(q)}&pageSize=1000&orderBy=createdTime&fields=nextPageToken,files(id,name,thumbnailLink)${page}`);
      for (const f of r.files) items.push({ id: f.id, name: f.name, load: () => this._load(f) });
      page = r.nextPageToken ? `&pageToken=${r.nextPageToken}` : '';
    } while (page);
    return items;
  }

  async _load(f) {
    if (f.thumbnailLink) {
      try {
        const r = await fetch(f.thumbnailLink.replace(/=s\d+$/, '=s160'));
        if (r.ok) return await createImageBitmap(await r.blob());
      } catch (_) { /* fall back to the full file */ }
    }
    this._check();
    const r = await fetch(`https://www.googleapis.com/drive/v3/files/${f.id}?alt=media`, { headers: { Authorization: 'Bearer ' + this.token } });
    if (!r.ok) throw new Error(`Download ${r.status}`);
    return createImageBitmap(await r.blob());
  }
}
