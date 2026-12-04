import { useState, useEffect } from 'react';
import { t, L, money, when, api, run, toast, errText, useLive, openModal, closeModal } from './lib.jsx';
import { Header, Btn, Badge, Stat, Table, formModal, askReason, applyColor } from './ui.jsx';
import { ImagePicker } from './image.jsx';

const SECTIONS = ['dashboard', 'orders', 'menu', 'tables', 'employees', 'reports', 'reviews', 'settings'];
const ICONS = { dashboard: '📊', orders: '🧾', menu: '🍽️', tables: '🔳', employees: '👥', reports: '📈', reviews: '⭐', settings: '⚙️' };
const yes = (v) => (v ? '✓' : '—');
const ADMIN_DISH_PHOTOS = {
  'Омлет с сыром': '/static/dishes/eggs.webp',
  'Оши палав': '/static/dishes/plov.webp', 'Қурутоб': '/static/dishes/qurutob.webp',
  'Шӯрбо': '/static/dishes/shurpa.webp', 'Угро': '/static/dishes/ugro.webp',
  'Мантӯ': '/static/dishes/manti.webp', 'Кабоби гӯсфанд': '/static/dishes/lamb-kebab.webp',
  'Кабоби мурғ': '/static/dishes/chicken-kebab.webp', 'Шакароб': '/static/dishes/shakarob.webp',
  'Салати юнонӣ': '/static/dishes/greek-salad.webp', 'Бургери классикӣ': '/static/dishes/burger.webp',
  'Пиццаи Маргарита': '/static/dishes/margherita.webp', 'Пицца бо занбӯруғ': '/static/dishes/mushroom-pizza.webp',
  'Тухмбирён': '/static/dishes/eggs.webp', 'Ширбиринҷ': '/static/dishes/rice-pudding.webp',
  'Чак-чак': '/static/dishes/chak-chak.webp', 'Яхмос': '/static/dishes/ice-cream.webp',
  'Компот': '/static/dishes/compot.webp', 'Чойи кабуд': '/static/dishes/green-tea.webp',
  'Чойи сиёҳ бо лимӯ': '/static/dishes/black-tea-lemon.webp',
  'Лассанг': '/static/dishes/lassi.webp', 'Газированная вода': '/static/dishes/sparkling-water.webp',
  'Блинчики с медом': '/static/dishes/pancakes.webp',
  'Чизкейк Нью-Йорк': '/static/dishes/cheesecake.webp',
  'Цезарь с курицей': '/static/dishes/caesar-salad.webp',
  'Салат с лососем': '/static/dishes/salmon-salad.webp', 'Оливье': '/static/dishes/olivier.webp',
  'Борщ': '/static/dishes/borscht.webp', 'Томатный суп-пюре': '/static/dishes/tomato-soup.webp',
  'Хаш': '/static/dishes/khash.webp', 'Гуш-e feeling': '/static/dishes/beef-stew.webp',
  'Лагмон': '/static/dishes/lagman.webp',
  'Люля-кебаб': '/static/dishes/lula-kebab.webp', 'Шашлык из лосося': '/static/dishes/salmon-kebab.webp',
  'Шашлык из говядины': '/static/dishes/beef-shashlik.webp',
  'Пицца Пепперони': '/static/dishes/pepperoni-pizza.webp',
  'Пицца с курицей': '/static/dishes/chicken-pizza.webp',
  'Чизбургер': '/static/dishes/cheeseburger.webp',
  'Куриный бургер': '/static/dishes/chicken-burger.webp',
  'Лососёвый бургер': '/static/dishes/salmon-burger.webp',
  'Тирамису': '/static/dishes/tiramisu.webp',
  'Шоколадный фондан': '/static/dishes/chocolate-fondant.webp'
};
const Loading = () => <div className="loading" />;

function Dashboard() {
  const { data: d } = useLive('/api/admin/dashboard', 5000);
  if (!d) return <Loading />;
  return <>
    <div className="stats">
      <Stat k="d_today" v={d.today} /><Stat k="d_new" v={d.new} /><Stat k="d_prep" v={d.preparing} /><Stat k="d_ready" v={d.ready} /><Stat k="d_done" v={d.completed} />
      <Stat k="d_rday" v={money(d.revenue_day)} /><Stat k="d_rweek" v={money(d.revenue_week)} /><Stat k="d_rmonth" v={money(d.revenue_month)} /><Stat k="d_avg" v={money(d.average_order)} />
    </div>
    <p className="row">{['kitchen', 'waiter', 'cashier'].map((n) => <a key={n} className="btn" href={'/' + n} target="_blank" rel="noopener">{t(n)}</a>)}</p>
  </>;
}

function OrderDetail({ o, reload }) {
  const { data } = useLive(`/api/admin/orders/${o.id}/history`);
  return <>
    <p><Badge s={o.status} /> <Badge s={o.payment_status} /></p>
    {o.items.map((i) => <div key={i.id}>{i.qty} × {L(i, 'name')} — {money(i.price * i.qty)} {i.note}</div>)}
    {o.note && <p className="note">{o.note}</p>}
    <p><b>{money(o.total)}</b></p>
    {o.cancel_reason && <p className="note">{o.cancel_reason}</p>}
    <p>{t('chef')}: {o.chef || '—'} · {t('waiter')}: {o.waiter || '—'}</p>
    {data && <Table head={[t('status'), t('name'), '']} rows={data.history.map((x) => [t('s_' + x.status), x.user || 'QR', `${when(x.created_at)} ${x.note || ''}`])} />}
    {o.payment_status === 'unpaid' && !['cancelled', 'completed'].includes(o.status) && <p><Btn className="danger" onClick={() => askReason(t('cancel'), (reason) => api(`/api/orders/${o.id}/cancel`, { reason }), reload)}>{t('cancel')}</Btn></p>}
  </>;
}

function Orders() {
  const [form, setForm] = useState({});
  const [query, setQuery] = useState('');
  const { data: d, error, reload } = useLive('/api/admin/orders?' + query);
  const set = (k) => ({ value: form[k] || '', onChange: (e) => { const v = e.target.value; setForm((f) => ({ ...f, [k]: v })); } });
  const input = (k, type, label = k) => <label>{t(label)}<input type={type} {...set(k)} /></label>;
  const select = (k, label, opts) => <label>{t(label)}<select {...set(k)}><option value="">{t('all')}</option>{opts.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>;
  const staff = (role) => (d?.staff || []).filter((u) => [role, 'admin'].includes(u.role)).map((u) => [u.id, u.name]);
  const search = (e) => { e.preventDefault(); const q = new URLSearchParams(Object.entries(form).filter(([, v]) => v)).toString(); if (q === query) reload(); else setQuery(q); };
  return <>
    <form className="card" onSubmit={search}>
      <div className="filters">
        {input('from', 'date')}{input('to', 'date')}{input('number', 'number')}{input('table', 'number')}
        {select('chef', 'chef', staff('kitchen'))}{select('waiter', 'waiter', staff('waiter'))}
        {select('status', 'status', ['new', 'accepted', 'preparing', 'ready', 'served', 'completed', 'cancelled'].map((s) => [s, t('s_' + s)]))}
        {select('payment_status', 'payment', ['unpaid', 'paid', 'refunded'].map((s) => [s, t('s_' + s)]))}
      </div>
      <p><button type="submit" className="primary">{t('search')}</button></p>
    </form>
    <p />
    {error ? <p className="note">{t('e_bad_input')}</p> : !d ? <Loading /> : <Table head={[t('number'), t('time'), t('table'), t('status'), t('payment'), t('amount'), '']}
      rows={d.orders.map((o) => [o.id, when(o.created_at), o.table_number, <Badge s={o.status} />, <Badge s={o.payment_status} />, money(o.total),
        <Btn className="small" onClick={() => openModal(`${t('order')} №${o.id} · ${t('table')} ${o.table_number}`, <OrderDetail o={o} reload={reload} />)}>{t('details')}</Btn>])} />}
  </>;
}

function RecipeEditor({ product, done }) {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api(`/api/admin/products/${product.id}/ingredients`).then(x => setRows(x.ingredients)).catch(e => { toast(errText(e)); setRows([]); }); }, [product.id]);
  const update = (i, key, value) => setRows(old => old.map((r, n) => n === i ? { ...r, [key]: value } : r));
  const add = () => setRows(old => [...old, { name_tg: '', name_ru: '', amount: 100, unit: 'г', allergen: false }]);
  const save = async () => { setBusy(true); try { await api(`/api/admin/products/${product.id}/ingredients`, { ingredients: rows }); toast('Таркиби таом сабт шуд'); done(); closeModal(); } catch(e) { toast(errText(e)); setBusy(false); } };
  if (!rows) return <div className="loading" />;
  return <div className="recipe-editor"><p className="recipe-help">Миқдори маҳсулот барои як порсияи таомро ворид кунед.</p>
    {rows.map((r,i) => <div className="recipe-row" key={i}>
      <input aria-label="Номи маҳсулот" placeholder="Масалан: Гӯшти гов" value={r.name_tg} onChange={e=>update(i,'name_tg',e.target.value)} />
      <input aria-label="Русский перевод" placeholder="Название по-русски" value={r.name_ru || ''} onChange={e=>update(i,'name_ru',e.target.value)} />
      <input aria-label="Миқдор" type="number" min="0.1" step="0.1" value={r.amount} onChange={e=>update(i,'amount',e.target.value)} />
      <select value={r.unit} onChange={e=>update(i,'unit',e.target.value)}><option>г</option><option>кг</option><option>мл</option><option>л</option><option>адад</option></select>
      <label className="recipe-allergen"><input type="checkbox" checked={!!r.allergen} onChange={e=>update(i,'allergen',e.target.checked)} /> Аллерген</label>
      <button type="button" className="recipe-remove" onClick={()=>setRows(old=>old.filter((_,n)=>n!==i))}>✕</button>
    </div>)}
    <div className="row between"><Btn onClick={add}>＋ Иловаи маҳсулот</Btn><Btn className="primary" disabled={busy} onClick={save}>{busy?'Сабт шуда истодааст…':'Сабт кардани таркиб'}</Btn></div>
  </div>;
}

function MenuAdmin() {
  const { data: d, reload } = useLive('/api/admin/menu');
  if (!d) return <Loading />;
  const cats = d.categories.map((c) => [c.id, L(c, 'name')]);
  const editCat = (c) => formModal(t('category'), [['name_tg'], ['name_ru'], ['icon'], ['sort', 'number'], ['active', 'check']], c,
    (v) => api('/api/admin/categories', { ...v, id: c.id, sort: Math.round(+v.sort || 0) }), reload);
  const editProd = (p) => formModal(t('product'), [['category', 'select', cats], ['name_tg'], ['name_ru'], ['desc_tg', 'area'], ['desc_ru', 'area'], ['price', 'number'], ['weight'], ['prep', 'number'], ['image_link', 'url'], ['available', 'check'], ['active', 'check']],
    { ...p, category: p.category_id, price: p.price != null ? p.price / 100 : '', prep: p.prep_min ?? '' },
    async (v) => {
      if (v.price === '') throw { code: 'bad_input' };
      // агар тоҷикӣ тағйир ёбад ва русӣ дастнахӯрда монад, аз нав тарҷума мешавад
      const ru = (f) => (p.id && v[f + '_tg'] !== p[f + '_tg'] && v[f + '_ru'] === p[f + '_ru'] ? '' : v[f + '_ru']);
      const saved = await api('/api/admin/products', { ...v, name_ru: ru('name'), desc_ru: ru('desc'), id: p.id, category_id: +v.category, price: Math.round(+v.price * 100), prep_min: v.prep === '' ? null : Math.round(+v.prep) });
      let problem = saved.translated ? null : t('no_translate');
      // маҳсулот аллакай сабт шуд: хатои акс онро такроран насозад
      if (v.image_link) { try { await api(`/api/admin/products/${saved.id}/image-url`, { url: v.image_link }); } catch (e) { problem = errText(e); } }
      if (problem) setTimeout(() => toast(problem), 100);
    }, reload);
  const remove = (p) => openModal(t('delete'), <>
    <p>{t('delete_q')} <b>{L(p, 'name')}</b></p>
    <p className="row"><Btn className="danger yesdel" onClick={() => run(async () => { await api(`/api/admin/products/${p.id}/delete`, {}); closeModal(); toast(t('saved')); reload(); })}>🗑 {t('delete')}</Btn><Btn onClick={closeModal}>{t('cancel')}</Btn></p>
  </>);
  const photo = (p) => openModal(`${t('image')}: ${L(p, 'name')}`, <ImagePicker product={p} done={reload} />);
  return <>
    <div className="row between"><h2>{t('menu')}</h2><Btn className="primary addproduct" onClick={() => editProd({})}>+ {t('product')}</Btn></div>
    <div className="pgrid">{d.products.map((p) => (
      <article className={'pcard' + (p.active ? '' : ' off')} key={p.id}>
        <button type="button" className="shot" onClick={() => photo(p)} aria-label={`${t('image')}: ${L(p, 'name')}`}>
          {p.image || ADMIN_DISH_PHOTOS[p.name_tg] ? <img src={p.image ? '/uploads/' + p.image : ADMIN_DISH_PHOTOS[p.name_tg]} alt={L(p, 'name')} loading="lazy" onError={(e) => { const img=e.currentTarget; const fallback=ADMIN_DISH_PHOTOS[p.name_tg] || '/static/dishes/plov.webp'; if (img.dataset.fallback !== '1' && img.src !== new URL(fallback, location.href).href) { img.dataset.fallback='1'; img.src=fallback; } else { img.style.display='none'; } }} /> : <span>📷</span>}
        </button>
        <div className="body">
          <h3>{L(p, 'name')}</h3>
          <small>{cats.find((c) => c[0] === p.category_id)?.[1]} · {p.weight}</small>
          <div className="row between"><span className="price">{money(p.price)}</span><span className={'badge ' + (p.available ? 's-paid' : 's-cancelled')}>{p.available ? t('available') : t('unavailable')}</span></div>
          <div className="row"><Btn className="small" onClick={() => editProd(p)}>✏️ {t('edit')}</Btn><Btn className="small photo" onClick={() => photo(p)}>📷 {t('image')}</Btn><Btn className="small" onClick={() => openModal(`Таркиби таом · ${L(p,'name')}`, <RecipeEditor product={p} done={reload} />)}>🥘 Таркиб</Btn><Btn className="small danger remove" onClick={() => remove(p)}>🗑 {t('delete')}</Btn></div>
        </div>
      </article>
    ))}</div>
    <div className="row between"><h2>{t('categories')}</h2><Btn className="primary" onClick={() => editCat({ sort: d.categories.length })}>+ {t('category')}</Btn></div>
    <Table head={[t('sort'), '', t('name_tg'), t('name_ru'), t('active'), '']} rows={d.categories.map((c) => [c.sort, c.icon, c.name_tg, c.name_ru, yes(c.active), <Btn className="small" onClick={() => editCat(c)}>{t('edit')}</Btn>])} />
  </>;
}

function Tables() {
  const { data: d, reload } = useLive('/api/admin/tables');
  if (!d) return <Loading />;
  const edit = (x) => formModal(t('table'), [['number', 'number'], ['seats', 'number'], ['active', 'check']], x,
    (v) => api('/api/admin/tables', { id: x.id, number: +v.number, seats: +v.seats, active: v.active }), reload);
  const regen = (x) => { if (confirm(t('regen_q'))) run(async () => { await api(`/api/admin/tables/${x.id}/regenerate`, {}); toast(t('saved')); reload(); }); };
  return <>
    <p className="note">{t('base_warn')} <b>{d.base}</b><br/>📱 Барои санҷиш телефон ва компютерро ба як Wi‑Fi пайваст кунед. Агар ресторан дар интернет бошад, дар Танзимот суроғаи HTTPS-и доменро ворид кунед.</p>
    <p className="row"><Btn className="primary" onClick={() => edit({ number: Math.max(0, ...d.tables.map((x) => x.number)) + 1, seats: 4 })}>+ {t('table')}</Btn><a className="btn" href="/api/admin/qr.pdf">⬇ {t('all_pdf')}</a></p>
    <div className="grid">{d.tables.map((x) => (
      <div className="card" key={x.id}>
        <div className="row between"><h3>{t('table')} {x.number}</h3><span className={'badge ' + (x.active ? 's-paid' : 's-cancelled')}>{t(x.active ? 'active' : 't_off')}</span></div>
        <small>{t('seats')}: {x.seats}</small>
        <p className="url">{x.url}</p>
        <div className="row">
          <a className="btn" href={`/api/admin/tables/${x.id}/qr.png`}>⬇ PNG</a><a className="btn" href={x.url} target="_blank" rel="noopener">{t('link')}</a>
          <Btn className="small" onClick={() => edit(x)}>{t('edit')}</Btn><Btn className="small danger" onClick={() => regen(x)}>{t('regen')}</Btn>
        </div>
      </div>
    ))}</div>
  </>;
}

function Employees() {
  const { data: d, reload } = useLive('/api/admin/employees');
  if (!d) return <Loading />;
  const roles = ['admin', 'kitchen', 'waiter', 'cashier'].map((r) => [r, t(r)]);
  const edit = (u) => formModal(t('employees'), [['name'], ['login'], ['role', 'select', roles], ['new_password', 'password'], ['active', 'check']], u,
    (v) => api('/api/admin/employees', { ...v, id: u.id, password: v.new_password }), reload);
  return <>
    <p><Btn className="primary" onClick={() => edit({ role: 'waiter' })}>+ {t('add')}</Btn></p>
    <Table head={[t('name'), t('login'), t('role'), t('active'), '']} rows={d.users.map((u) => [u.name, u.login, t(u.role), yes(u.active), <Btn className="small" onClick={() => edit(u)}>{t('edit')}</Btn>])} />
  </>;
}

function Reports() {
  const [rep, setRep] = useState({ period: 'day', from: '', to: '' });
  const q = new URLSearchParams(rep.period === 'custom' ? rep : { period: rep.period }).toString();
  const { data: d, error } = useLive('/api/admin/report?' + q);
  const date = (k) => <label>{t(k)}<input type="date" value={rep[k]} onChange={(e) => { const v = e.target.value; setRep((r) => ({ ...r, [k]: v })); }} /></label>;
  return <>
    <div className="chips">{['day', 'week', 'month', 'custom'].map((p) => <Btn key={p} className={rep.period === p ? 'on' : ''} onClick={() => setRep((r) => ({ ...r, period: p }))}>{t(p)}</Btn>)}</div>
    {rep.period === 'custom' && <div className="row">{date('from')}{date('to')}</div>}
    {error ? <p>{t('e_bad_date')}</p> : !d ? <Loading /> : <>
      <p>{d.from} — {d.to}</p>
      <div className="stats"><Stat k="revenue" v={money(d.revenue)} /><Stat k="orders" v={d.orders} /><Stat k="bills" v={d.bills} /><Stat k="avg_check" v={money(d.average)} /></div>
      <p className="row"><a className="btn" href={'/api/admin/report.xlsx?' + q}>⬇ Excel</a><a className="btn" href={'/api/admin/report.pdf?' + q}>⬇ PDF</a></p>
      <h2>{t('top')}</h2><Table head={[t('product'), t('qty'), t('amount')]} rows={d.top.map(([n, c, a]) => [n, c, money(a)])} />
      <h2>{t('by_table')}</h2><Table head={[t('table'), t('bills'), t('revenue')]} rows={d.tables.map(([n, c, a]) => [n, c, money(a)])} />
    </>}
  </>;
}

function Settings() {
  const { data: d, reload } = useLive('/api/admin/settings');
  if (!d) return <Loading />;
  const s = d.settings;
  const edit = () => formModal(t('settings'), [['name'], ['address'], ['phone'], ['base_url'], ['color', 'color'], ['qr_confirm', 'check']], { ...s, color: s.color || '#0f6b46', qr_confirm: s.confirm_qr_orders === '1' },
    async (v) => { await api('/api/admin/settings', { ...v, confirm_qr_orders: v.qr_confirm }); applyColor(v.color); }, reload);
  return <>
    <div className="card">
      <p>{s.name} · {s.address} {s.phone}</p><p>{t('base_url')}: {s.base_url || 'Автоматӣ муайян мешавад (IP-и шабака)'}</p><p className="note">Барои QR дар дохили ресторан суроғаи асосиро холӣ гузоред. Барои истифода аз интернет домени HTTPS ворид кунед.</p><p>{t('qr_confirm')}: {yes(s.confirm_qr_orders === '1')}</p>
      <div className="row"><Btn className="primary" onClick={edit}>{t('edit')}</Btn><a className="btn" href="/api/admin/backup">⬇ {t('backup')}</a></div>
    </div>
    <h2>{t('log')}</h2>
    <Table head={[t('time'), t('name'), '', t('details')]} rows={d.logs.map((l) => [when(l.created_at), l.user || '—', l.action, l.details])} />
  </>;
}

function Reviews() {
  const { data, error } = useLive('/api/admin/reviews');
  if (error) return <p className="note">{errText(error)}</p>;
  if (!data) return <Loading />;
  return data.reviews.length
    ? <Table head={[t('time'), t('review_order'), t('table'), t('reviews'), t('review_comment')]}
      rows={data.reviews.map((review) => [when(review.created_at), review.order_number, review.table_number,
        <span className="review-stars">{'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}</span>, review.comment || '—'])} />
    : <p className="note">{t('review_empty')}</p>;
}

const VIEWS = { dashboard: Dashboard, orders: Orders, menu: MenuAdmin, tables: Tables, employees: Employees, reports: Reports, reviews: Reviews, settings: Settings };
const fromUrl = () => { const s = location.pathname.split('/')[2]; return s === 'categories' ? 'menu' : VIEWS[s] ? s : 'dashboard'; };

export function Admin({ me, buttons }) {
  const [section, setSection] = useState(fromUrl);
  useEffect(() => { const f = () => setSection(fromUrl()); addEventListener('popstate', f); return () => removeEventListener('popstate', f); }, []);
  const View = VIEWS[section];
  return <>
    <Header title="Дастархон" sub={t('admin')}>{buttons}</Header>
    <nav className="tabs">{SECTIONS.map((s) => <Btn key={s} data-section={s} className={s === section ? 'on' : ''} onClick={() => { setSection(s); history.pushState(null, '', '/admin/' + s); }}><span aria-hidden="true">{ICONS[s]}</span> {t(s)}</Btn>)}</nav>
    <main><View /></main>
  </>;
}
