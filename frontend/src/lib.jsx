import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { I18N } from './i18n.js';

export const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
};

// ---- ҳолати умумӣ: забон, toast, modal, пайваст ----
let ui = { lang: store.get('lang') === 'ru' ? 'ru' : 'tg', toast: '', modal: null, online: true };
const subs = new Set();
export const setUI = (patch) => { ui = { ...ui, ...patch }; subs.forEach((f) => f()); };
export const useUI = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => ui);

export const t = (k) => (I18N[k] || [k, k])[ui.lang === 'ru' ? 1 : 0];
export const L = (o, f) => o[`${f}_${ui.lang}`];
export const money = (v) => (v / 100).toLocaleString('ru-RU', { minimumFractionDigits: v % 100 ? 2 : 0, maximumFractionDigits: 2 }) + (ui.lang === 'ru' ? ' сом.' : ' смн');

// ═════════════════════════════════════════════════════════════════════
// Константы контактов ресторана — легко заменить на реальные данные
// ═════════════════════════════════════════════════════════════════════
export const RESTAURANT_PHONE = '+992 783 777 777'; // ← замените на реальный номер
export const RESTAURANT_INSTAGRAM = 'https://instagram.com/dastarkhon'; // ← замените на реальный профиль
export const RESTAURANT_NAME_TG = 'Дастархон';
export const RESTAURANT_NAME_RU = 'Дастархон';
export const when = (s) => (s ? new Date(s).toLocaleString('ru-RU', { timeZone: 'Asia/Dushanbe', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '');
export const uid = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('');
export const somoni = (s) => { const v = Math.round(parseFloat(String(s).replace(',', '.')) * 100); return Number.isFinite(v) && v >= 0 ? v : null; };

let toastTimer;
export const toast = (m) => { setUI({ toast: m }); clearTimeout(toastTimer); toastTimer = setTimeout(() => setUI({ toast: '' }), 3500); };
export const errText = (e) => (I18N['e_' + e.code] ? t('e_' + e.code) : t('e_other'));

let CSRF = '';
export const setCsrf = (v) => { CSRF = v; };
export async function api(url, data) {
  const o = { headers: {}, credentials: 'same-origin' };
  if (data !== undefined) {
    o.method = 'POST';
    o.headers['X-CSRF-Token'] = CSRF;
    if (data instanceof FormData) o.body = data;
    else { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(data); }
  }
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 30000);
  o.signal = ctl.signal;
  let r, j;
  try { r = await fetch(url, o); j = await r.json(); if (!ui.online) setUI({ online: true }); }
  catch { setUI({ online: false }); throw { code: 'network' }; }
  finally { clearTimeout(timer); }
  if (!r.ok) throw { code: j.error, status: r.status };
  return j;
}
export const fail = (e) => { if (e.status === 401 && CSRF) return location.reload(); if (!e.code) console.error(e); toast(errText(e)); };
export const run = async (fn) => { try { await fn(); } catch (e) { fail(e); } };
addEventListener('offline', () => setUI({ online: false }));
addEventListener('online', () => setUI({ online: true }));

// Маълумоти сервер + навсозии худкор. reload() фавран аз нав мехонад.
export function useLive(url, ms) {
  const [state, setState] = useState({ url: null, data: null, error: null });
  const ref = useRef({ seq: 0, last: '' });
  const reload = useRef(null);
  reload.current = async () => {
    const seq = ++ref.current.seq;
    try {
      const data = await api(url);
      if (seq !== ref.current.seq) return;
      const s = url + JSON.stringify(data);
      if (s !== ref.current.last) { ref.current.last = s; setState({ url, data, error: null }); }
    } catch (e) {
      if (e.status === 401) location.reload();
      if (seq === ref.current.seq && e.code !== 'network') { ref.current.last = ''; setState({ url, data: null, error: e }); }
    }
  };
  useEffect(() => {
    reload.current();
    if (!ms) return undefined;
    const i = setInterval(() => reload.current(), ms);
    return () => clearInterval(i);
  }, [url, ms]);
  const same = state.url === url;
  return { data: same ? state.data : null, error: same ? state.error : null, reload: () => reload.current() };
}

export const openModal = (title, body) => setUI({ modal: { title, body, id: uid() } });
export const closeModal = () => setUI({ modal: null });
