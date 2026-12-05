import { useState, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { t, api, run, store, fail, errText, useUI, setCsrf } from './lib.jsx';
import { Header, Overlays, Btn, formModal } from './ui.jsx';
import { Menu, OrderStatus, ProductPage } from './menu.jsx';
import { Staff } from './staff.jsx';
import { Admin } from './admin.jsx';

const ROLES = { admin: '👑', kitchen: '👨‍🍳', waiter: '🤵', cashier: '💰' };
function Login({ wanted }) {
  const [selected, setSelected] = useState(wanted || '');
  const [show, setShow] = useState(false);
  const [v, setV] = useState({ login: '', password: '' });
  const [error, setError] = useState('');
  const field = (k) => ({ name: k, required: true, value: v[k], onChange: (e) => { const x = e.target.value; setV((o) => ({ ...o, [k]: x })); } });
  const submit = (e) => {
    e.preventDefault();
    if (!selected) { setError('Аввал нақши худро интихоб кунед'); return; }
    setError('');
    run(async () => {
      try {
        const me = await api('/api/login', { ...v, expected_role: selected });
        location.href = '/' + me.role;
      } catch (e) {
        setError(e.code === 'role_mismatch' ? t('role_mismatch') : errText(e));
      }
    });
  };
  const roles = [
    ['admin', '👑'], ['waiter', '🤵'], ['kitchen', '👨‍🍳'], ['cashier', '💰'],
  ];
  const role = ROLES[selected] || '🍽️';
  return (
    <div className="auth auth-portal">
      <div className="art" aria-hidden="true">
        <img src="/static/dishes/plov.webp" alt="" /><img src="/static/dishes/margherita.webp" alt="" /><img src="/static/dishes/greek-salad.webp" alt="" />
        <div className="auth-brand"><span>ДАСТАРХОН</span><small>Системаи идоракунии тарабхона</small></div>
      </div>
      <div className="side">
        <Header title="Дастархон" />
        {!selected ? (
          <section className="role-picker">
            <div className="role-heading"><span className="eyebrow">{t('welcome')}</span><h1>{t('sign_in')}</h1><p>{t('choose_role')}</p></div>
            <div className="role-grid">
              {roles.map(([key, icon]) => <button type="button" className="role-card" key={key} onClick={() => { setSelected(key); setError(''); }}>
                <span className="role-icon">{icon}</span><strong>{t(key)}</strong><span className="role-arrow">→</span>
              </button>)}
            </div>
          </section>
        ) : (
          <form className="card login-card" onSubmit={submit}>
            <button type="button" className="back-role" onClick={() => { if (!wanted) setSelected(''); setV({ login: '', password: '' }); setError(''); }}>← {wanted ? t('back_home') : t('choose_role')}</button>
            <div className="avatar" aria-hidden="true">{role}</div>
            <span className="eyebrow">{t('staff_sign_in')}</span>
            <h2>{t(selected)}</h2>
            <p className="login-hint">{t('enter_credentials')}</p>
            <label>👤 {t('login')}<input autoComplete="username" autoCapitalize="none" {...field('login')} /></label>
            <label>🔒 {t('password')}
              <span className="pw"><input type={show ? 'text' : 'password'} autoComplete="current-password" {...field('password')} />
                <button type="button" aria-label={t('password')} aria-pressed={show} onClick={() => setShow(!show)}>{show ? '🙈' : '👁️'}</button></span>
            </label>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button type="submit" className="primary">{t('enter')} →</button>
          </form>
        )}
      </div>
    </div>
  );
}

function Protected({ page }) {
  const wanted = page === 'home' ? null : page;
  const [me, setMe] = useState(undefined);
  useEffect(() => {
    api('/api/me').then((m) => {
      setCsrf(m.csrf);
      if (!wanted) location.href = '/' + m.role;
      else if (m.role !== wanted) location.href = '/' + m.role;
      else setMe(m);
    }).catch((e) => { if (e.status !== 401) fail(e); setMe(null); });
  }, [wanted]);
  if (me === undefined) return <div className="loading" />;
  if (me === null) return <Login wanted={wanted} />;
  const buttons = <>
    <Btn className="header-account-action" onClick={() => formModal(t('change_password'), [
      ['old_password', 'password'], ['new_password', 'password'], ['confirm_new_password', 'password'],
    ], {}, (v) => {
      if (v.new_password !== v.confirm_new_password) throw { code: 'password_mismatch' };
      return api('/api/password', { old: v.old_password, new: v.new_password });
    })}>{t('change_password')}</Btn>
    <Btn onClick={() => run(async () => { await api('/api/logout', {}); location.href = '/'; })}>{t('logout')}</Btn>
  </>;
  document.body.dataset.role = page;
  return page === 'admin' ? <Admin me={me} buttons={buttons} /> : <Staff page={page} me={me} buttons={buttons} />;
}

function App() {
  useUI(); // забон ва огоҳиҳо: ҳама чиз аз нав кашида мешавад
  const page = document.body.dataset.page;
  const part = location.pathname.split('/')[2];
  let view;
  // Product detail page: /menu/<token>/product/<pid>
  if (page === 'menu' && part && location.pathname.includes('/product/')) {
    const m = location.pathname.match(/\/menu\/([^\/]+)\/product\/(\d+)/);
    view = m ? <ProductPage token={m[1]} pid={parseInt(m[2], 10)} /> : <Menu token={part} />;
  }
  else if (page === 'menu') view = <Menu token={part} />;
  else if (page === 'cart') view = store.get('table') ? <Menu token={store.get('table')} startInCart /> : <><Header title="Дастархон" /><main><p className="note">{errText({ code: 'table_not_found' })}</p></main></>;
  else if (page === 'order') view = <OrderStatus id={part} />;
  else view = <Protected page={page} />;
  return <>{view}<Overlays /></>;
}

createRoot(document.getElementById('app')).render(<App />);
