import { useState, useEffect } from 'react';
import { t, api, useUI, setUI, closeModal, openModal, store, toast, fail, RESTAURANT_PHONE, RESTAURANT_INSTAGRAM } from './lib.jsx';

export const Btn = ({ className, children, ...p }) => <button type="button" className={className} {...p}>{children}</button>;
export const Badge = ({ s }) => <span className={'badge s-' + s}>{t('s_' + s)}</span>;
export const Stat = ({ k, v }) => <div className="card stat">{t(k)}<b>{v}</b></div>;

let info = null;
export function applyColor(color) {
  const s = document.documentElement.style;
  if (!color) { s.removeProperty('--brand'); s.removeProperty('--brand2'); return; }
  s.setProperty('--brand', color);
  s.setProperty('--brand2', `color-mix(in srgb, ${color} 78%, white)`);
}
function Phone() {
  const [phone, setPhone] = useState(RESTAURANT_PHONE);
  useEffect(() => {
    api('/api/info').then((d) => { info = d; if (d.phone) setPhone(d.phone); applyColor(d.color); }).catch(() => {});
  }, []);
  if (!phone) return null;
  const digits = phone.replace(/[^+\d]/g, '');
  return <a className="header-phone" href={'tel:' + digits} aria-label={t('call') + ' ' + phone}><span className="phone-icon">📞</span><span className="phone-number">{phone}</span></a>;
}

function Instagram() {
  return <a className="header-instagram" href={RESTAURANT_INSTAGRAM} target="_blank" rel="noopener noreferrer" aria-label="Instagram">
    <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" /><circle cx="12" cy="12" r="4" /><circle className="camera-flash" cx="18" cy="6" r="1" /></svg>
  </a>;
}

export function Header({ title, sub, children }) {
  const { lang } = useUI();
  const pick = (next) => { store.set('lang', next); document.documentElement.lang = next; setUI({ lang: next, modal: null }); };
  return (
    <header>
      <span className="logo" aria-hidden="true">✦</span>
      <div className={'header-copy' + (sub ? ' has-subtitle' : '')}>
        {sub ? <><span className="header-brand">{title}</span><h1 className="header-page-title">{sub}</h1></> : <h1>{title}</h1>}
      </div>
      <Phone />
      {children}
      <Instagram />
      <div className="lang" role="group" aria-label="Забон / Язык">
        {[['tg', 'Тоҷикӣ'], ['ru', 'Русский']].map(([code, name]) => (
          <Btn key={code} data-lang={code} className={lang === code ? 'on' : ''} aria-pressed={lang === code} onClick={() => pick(code)}>{name}</Btn>
        ))}
      </div>
    </header>
  );
}

export function Overlays() {
  const { modal, toast: msg, online } = useUI();
  return (
    <>
      {!online && <div id="offline">{t('offline')}</div>}
      <div id="toast" role="status">{msg}</div>
      {modal && (
        <div id="modal">
          <div role="dialog" key={modal.id}>
            <div className="row between"><h3>{modal.title}</h3><Btn className="small" aria-label={t('close')} onClick={closeModal}>✕</Btn></div>
            {modal.body}
          </div>
        </div>
      )}
    </>
  );
}

export function Table({ head, rows }) {
  return (
    <div className="scroll"><table>
      <thead><tr>{head.map((x, i) => <th key={i}>{x}</th>)}</tr></thead>
      <tbody>
        {rows.length ? rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)
          : <tr><td colSpan={head.length}>{t('none')}</td></tr>}
      </tbody>
    </table></div>
  );
}

// fields: [калид, навъ, интихобҳо]
function Form({ fields, values, submit, after }) {
  const [v, setV] = useState(() => Object.fromEntries(fields.map(([k, type, opts]) => [k, type === 'check' ? !!(values[k] ?? true) : values[k] ?? (type === 'select' ? opts[0][0] : '')])));
  const [visiblePasswords, setVisiblePasswords] = useState({});
  const [busy, setBusy] = useState(false);
  const send = async (e) => {
    e.preventDefault(); setBusy(true);
    try { await submit(v); closeModal(); toast(t('saved')); after?.(); } catch (err) { fail(err); setBusy(false); }
  };
  return (
    <form onSubmit={send}>
      {fields.map(([k, type = 'text', opts]) => {
        const p = { name: k, value: v[k], onChange: (e) => { const x = e.target.value; setV((o) => ({ ...o, [k]: x })); } };
        if (type === 'check') {
          return <label className="check" key={k}><input type="checkbox" name={k} checked={v[k]} onChange={(e) => { const x = e.target.checked; setV((o) => ({ ...o, [k]: x })); }} />{t(k)}</label>;
        }
        return (
          <label key={k}>{t(k)}
            {type === 'select' ? <select {...p}>{opts.map(([o, n]) => <option key={o} value={o}>{n}</option>)}</select>
              : type === 'area' ? <textarea rows="2" {...p} />
                : type === 'password' ? <span className="modal-password-wrap">
                  <input type={visiblePasswords[k] ? 'text' : 'password'}
                    autoComplete={k === 'old_password' ? 'current-password' : 'new-password'} {...p} />
                  <button type="button" className="password-visibility" aria-label={t(visiblePasswords[k] ? 'hide_password' : 'show_password')}
                    aria-pressed={!!visiblePasswords[k]} title={t(visiblePasswords[k] ? 'hide_password' : 'show_password')}
                    onClick={() => setVisiblePasswords((current) => ({ ...current, [k]: !current[k] }))}>
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      {visiblePasswords[k]
                        ? <><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /><path d="m4 4 16 16" /></>
                        : <><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></>}
                    </svg>
                  </button>
                </span>
                  : <input type={type} {...(type === 'number' ? { step: 'any', min: 0 } : {})} {...p} />}
          </label>
        );
      })}
      <p><button type="submit" className="primary" disabled={busy}>{t('save')}</button></p>
    </form>
  );
}
export const formModal = (title, fields, values, submit, after) => openModal(title, <Form {...{ fields, values, submit, after }} />);
export const askReason = (title, submit, after) => formModal(title, [['reason', 'area']], {}, (v) => submit(v.reason), after);
