import { useState } from 'react';
import { t, api, toast, fail, closeModal } from './lib.jsx';

// акси калони телефон пеш аз фиристодан хурд карда мешавад
async function shrink(file) {
  try {
    const img = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const k = Math.min(1, 1600 / Math.max(img.width, img.height));
    const c = document.createElement('canvas');
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
    return await new Promise((ok) => c.toBlob((b) => ok(b || file), 'image/jpeg', 0.88));
  } catch { return file; }
}

export function ImagePicker({ product, done }) {
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const send = async (fn) => {
    setBusy(true);
    try { await fn(); toast(t('saved')); closeModal(); done(); } catch (e) { fail(e); setBusy(false); }
  };
  const file = (e) => {
    const f = e.target.files[0];
    e.target.value = '';
    if (f) send(async () => { const fd = new FormData(); fd.append('image', await shrink(f), 'photo.jpg'); await api(`/api/admin/products/${product.id}/image`, fd); });
  };
  return (
    <div className="picker">
      {product.image && <img src={'/uploads/' + product.image} alt="" onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/dishes/plov.webp'; }} />}
      <div className="choices">
        <label className="btn file big">📷 {t('img_camera')}<input type="file" accept="image/*" capture="environment" disabled={busy} onChange={file} /></label>
        <label className="btn file big">🖼️ {t('img_file')}<input type="file" name="photo" accept="image/*" disabled={busy} onChange={file} /></label>
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(() => api(`/api/admin/products/${product.id}/image-url`, { url })); }}>
        <label>🔗 {t('img_url')}<input type="url" required placeholder="https://..." value={url} onChange={(e) => setUrl(e.target.value)} /></label>
        <p><button type="submit" className="primary" disabled={busy || !url}>{t('img_load')}</button></p>
      </form>
      {busy && <div className="loading" />}
    </div>
  );
}
