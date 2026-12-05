import { useState, useEffect, useRef } from 'react';
import { createPortal, flushSync } from 'react-dom';
import { t, L, money, when, uid, api, run, toast, fail, somoni, useLive, openModal, closeModal } from './lib.jsx';
import { Header, Btn, Badge, formModal, askReason } from './ui.jsx';

let audio = null;
function beep() {
  if (!audio) return;
  for (const at of [0, 0.22, 0.44]) {
    const o = audio.createOscillator(); const g = audio.createGain();
    o.frequency.value = 880; g.gain.value = 0.25; o.connect(g).connect(audio.destination);
    o.start(audio.currentTime + at); o.stop(audio.currentTime + at + 0.14);
  }
}
// садо ва нишон барои фармоишҳои нав пайдошуда
function useNotify(ids, message) {
  const seen = useRef(null);
  const [fresh, setFresh] = useState(new Set());
  const key = ids ? ids.join(',') : null;
  useEffect(() => {
    if (key === null) return;
    const added = seen.current ? ids.filter((i) => !seen.current.has(i)) : [];
    seen.current = new Set(ids);
    if (added.length) { setFresh(new Set(added)); beep(); toast(message); setTimeout(() => setFresh(new Set()), 7000); }
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return fresh;
}
const STAFF_PHOTOS = {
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
const itemPhoto = (i) => i.image ? '/uploads/' + i.image : STAFF_PHOTOS[i.name_tg];

const Items = ({ o }) => (
  <ul className="items">{o.items.map((i) => (
    <li key={i.id}>
      {itemPhoto(i) ? <img src={itemPhoto(i)} alt={L(i, 'name')} loading="lazy" onError={(e) => { const img=e.currentTarget; const fallback=STAFF_PHOTOS[i.name_tg] || '/static/dishes/plov.webp'; if (img.dataset.fallback !== '1' && img.src !== new URL(fallback, location.href).href) { img.dataset.fallback='1'; img.src=fallback; } else { img.style.display='none'; } }} /> : <span className="noimg">🍽️</span>}
      <span className="name">{L(i, 'name')}{i.note && <span className="note">{i.note}</span>}</span>
      <b className="count">×{i.qty}</b>
    </li>
  ))}</ul>
);

const age = (o) => Math.max(0, Math.floor((Date.now() - new Date(o.created_at)) / 60000));

const ICON = { new: '🔔', accepted: '📋', preparing: '🔥', ready: '✅' };
const TABLE_ICON = { free: '🪑', ordered: '📝', cooking: '🔥', ready: '🍽️', served: '😋', bill: '🧾', paid: '✅', off: '🚫' };
function Kitchen({ data, post }) {
  const [, tick] = useState(0);
  useEffect(() => { const i = setInterval(() => tick((n) => n + 1), 30000); return () => clearInterval(i); }, []);
  const fresh = useNotify(data.orders.filter((o) => o.status === 'new').map((o) => o.id), t('new_order'));
  const cols = [['new', 'accept', 'accepted'], ['accepted', 'start', 'preparing'], ['preparing', 'done', 'ready'], ['ready']];
  return (
    <main className="wide"><div className="columns">{cols.map(([s, label, next]) => {
      const list = data.orders.filter((o) => o.status === s);
      return (
        <section key={s} data-col={s} className={'col col-' + s}>
          <h2>{ICON[s]} {t('s_' + s)} ({list.length})</h2>
          {!list.length && <div className="empty">{ICON[s]}<span>{t('none')}</span></div>}
          {list.map((o) => (
            <div key={o.id} className={'card ticket' + (fresh.has(o.id) ? ' fresh' : '')}>
              <div className="row between"><h3>№{o.id} · {t('table')} {o.table_number}</h3><span className={'age' + (age(o) >= 20 ? ' late' : '')} title={when(o.created_at)}>⏱ {age(o)} {t('minutes')}</span></div>
              <Items o={o} />
              {o.note && <div className="note">📝 {o.note}</div>}
              {next && <Btn className={'primary ' + next} onClick={() => post(`/api/orders/${o.id}/status`, { status: next })}>{t(label)}</Btn>}
            </div>
          ))}
        </section>
      );
    })}</div></main>
  );
}

const staffPhoto = (p) => p.image ? '/uploads/' + p.image : STAFF_PHOTOS[p.name_tg];

function NewOrder({ table, data, done }) {
  const [draft, setDraft] = useState({});
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [cat, setCat] = useState(null);
  const key = useRef(uid());
  const total = data.products.reduce((s, p) => s + (draft[p.id] || 0) * p.price, 0);
  const categoryPhoto = (id) => { const p = data.products.find((x) => x.category_id === id && staffPhoto(x)); return p ? staffPhoto(p) : null; };
  const change = (id, d) => { key.current = uid(); setDraft((x) => ({ ...x, [id]: Math.max(0, Math.min(50, (x[id] || 0) + d)) })); };
  async function send() {
    const items = Object.entries(draft).filter(([, q]) => q > 0).map(([id, q]) => ({ product_id: +id, qty: q }));
    if (!items.length) return toast(t('empty'));
    setBusy(true);
    try { await api(`/api/waiter/tables/${table.id}/orders`, { idempotency_key: key.current, items, note }); toast(t('sent')); done(); }
    catch (e) { fail(e); setBusy(false); }
  }
  return (
    <>
      <div className="mchips">
        <Btn className={cat === null ? 'on' : ''} onClick={() => setCat(null)}>{t('all')}</Btn>
        {data.categories.map((c) => <Btn key={c.id} className={cat === c.id ? 'on' : ''} onClick={() => setCat(c.id)}>{categoryPhoto(c.id) ? <img className="waiter-cat-thumb" src={categoryPhoto(c.id)} alt="" onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/dishes/plov.webp'; }} /> : c.icon} {L(c, 'name')}</Btn>)}
      </div>
      <div className="picks">{data.products.filter((p) => p.available && (cat === null || p.category_id === cat)).map((p, i) => {
        const n = draft[p.id] || 0;
        return (
          <div className={'pick' + (n ? ' chosen' : '')} key={p.id} style={{ '--i': i % 8 }}>
            <button type="button" className="face" onClick={() => change(p.id, 1)}>
              {staffPhoto(p) ? <img src={staffPhoto(p)} alt={L(p, 'name')} loading="lazy" onError={(e) => { const img=e.currentTarget; const fallback=STAFF_PHOTOS[p.name_tg] || '/static/dishes/plov.webp'; if (img.dataset.fallback !== '1' && img.src !== new URL(fallback, location.href).href) { img.dataset.fallback='1'; img.src=fallback; } else { img.style.display='none'; } }} /> : <span className="noimg">🍽️</span>}
              {n > 0 && <b className="bubble" key={n}>{n}</b>}
              <span className="name">{L(p, 'name')}</span>
              <span className="price">{money(p.price)}</span>
            </button>
            {(p.ingredients?.length || p.desc_tg || p.desc_ru) &&             <details className="pick-composition"><summary>🥘 {t('composition')}</summary>
              {p.ingredients?.length ? <div className="ingredient-list">{p.ingredients.map((ing) => <div className="ingredient-line" key={ing.id}><span>{L(ing, 'name') || ing.name_tg}{ing.allergen ? ' ⚠️' : ''}</span><b>{Number(ing.amount).toLocaleString('ru-RU')} {ing.unit}</b></div>)}</div> : <p>{L(p, 'desc')}</p>}
            </details>}
            <span className="qty"><Btn aria-label={'− ' + L(p, 'name')} disabled={!n} onClick={() => change(p.id, -1)}>−</Btn><b>{n}</b><Btn aria-label={'+ ' + L(p, 'name')} onClick={() => change(p.id, 1)}>+</Btn></span>
          </div>
        );
      })}</div>
      <label>{t('order_note')}<textarea maxLength="300" value={note} onChange={(e) => { key.current = uid(); setNote(e.target.value); }} /></label>
      <div className="sendbar"><b key={total}>{money(total)}</b><Btn className="primary sendorder" disabled={busy} onClick={send}>{t('send')} →</Btn></div>
    </>
  );
}

function Waiter({ data, post, reload, me }) {
  const [open, setOpen] = useState(null);
  const [newOrderOpen, setNewOrderOpen] = useState(false);
  useEffect(() => {
    if (!open && !newOrderOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKey = (e) => { if (e.key === 'Escape') { if (newOrderOpen) setNewOrderOpen(false); else setOpen(null); } };
    window.addEventListener('keydown', onKey);
    return () => { document.body.style.overflow = previous; window.removeEventListener('keydown', onKey); };
  }, [open, newOrderOpen]);
  useNotify(data.tables.flatMap((x) => (x.bill ? x.bill.orders.filter((o) => o.status === 'ready' || !o.confirmed).map((o) => o.id) : [])), t('ready_note'));
  const table = data.tables.find((x) => x.id === open);
  const names = (f) => data.tables.filter((x) => x.bill && x.bill.orders.some(f)).map((x) => `${t('table')} ${x.number}`).join(', ');
  const ready = names((o) => o.status === 'ready');
  const pending = names((o) => !o.confirmed && o.status === 'new');
  const cancel = (o) => <Btn className="small danger" onClick={() => askReason(`${t('cancel')} №${o.id}`, (reason) => api(`/api/orders/${o.id}/cancel`, { reason }), reload)}>{t('cancel')}</Btn>;
  const b = table?.bill;
  const orderScreen = table && newOrderOpen && createPortal(
    <div className="waiter-neworder-screen" role="dialog" aria-modal="true" aria-label={t('new_order')}>
      <div className="waiter-neworder-head"><div><span className="waiter-eyebrow">{t('waiter_panel')} · {t('new_order')}</span><h1>{t('table')} {table.number}</h1><p>{t('waiter_neworder_hint')}</p></div><button className="waiter-close" onClick={() => setNewOrderOpen(false)} aria-label={t('close')}>✕</button></div>
      <div className="waiter-neworder-content"><NewOrder table={table} data={data} done={() => { setNewOrderOpen(false); reload(); }} /></div>
    </div>, document.body);
  const detail = table && createPortal(
    <div className="waiter-screen" role="dialog" aria-modal="true" aria-label={`${t('table')} ${table.number}`}>
      <div className="waiter-screen-head">
        <div><span className="waiter-eyebrow">ДАСТАРХОН · {t('waiter_panel')}</span><h1>{t('table')} {table.number}</h1><p>{t(table.active ? 't_' + table.state : 't_off')}</p></div>
        <button className="waiter-close" onClick={() => setOpen(null)} aria-label={t('close')}>✕</button>
      </div>
      <div className="waiter-screen-body">
        <div className="waiter-orders">
          {b?.orders.map((o) => (
            <div className="card waiter-order-card" key={o.id}>
              <div className="row between"><b>№{o.id} · {when(o.created_at)}</b><span><Badge s={o.status} /> {money(o.total)}</span></div>
              <Items o={o} />
              {o.note && <div className="note">📝 {o.note}</div>}
              <div className="row waiter-actions">
                {!o.confirmed && o.status === 'new' && <><Btn className="ok" onClick={() => post(`/api/orders/${o.id}/confirm`)}>{t('confirm')}</Btn>{cancel(o)}</>}
                {o.status === 'ready' && <Btn className="ok served" onClick={() => post(`/api/orders/${o.id}/status`, { status: 'served' })}>{t('serve')}</Btn>}
                {me.role === 'admin' && !!o.confirmed && !['cancelled', 'completed'].includes(o.status) && cancel(o)}
              </div>
            </div>
          ))}
          {!b?.orders?.length && <div className="waiter-empty"><span>🍽️</span><h2>{t('new_order')}</h2><p>Барои ин миз ҳоло фармоиш нест</p></div>}
        </div>
        <aside className="waiter-summary card">
          <span className="waiter-eyebrow">{t('table_bill')}</span>
          <div className="waiter-total">{money(b?.total || 0)}</div>
          {b?.discount > 0 && <p>{t('discount')}: {money(b.discount)}</p>}
          <div className="waiter-summary-actions">
            {!!table.active && <Btn className="primary neworder" onClick={() => setNewOrderOpen(true)}>＋ {t('new_order')}</Btn>}
            {b && <Btn className="askbill" disabled={!!b.requested_at} onClick={() => post(`/api/bills/${b.id}/request`)}>{t('ask_bill')}</Btn>}
            {table.state === 'paid' && <Btn onClick={() => post(`/api/waiter/tables/${table.id}/clear`)}>{t('free_table')}</Btn>}
          </div>
          <p className="waiter-hint">💡 {t('waiter_composition_hint')}</p>
        </aside>
      </div>
    </div>, document.body);
  return (
    <main className="waiter-home">
      <div className="waiter-welcome"><div><span>ДАСТАРХОН · {t('waiter_panel')}</span><h1>{t('waiter_tables')}</h1><p>{t('waiter_table_hint')}</p></div><div className="waiter-count">{data.tables.length}<small>{t('tables_short')}</small></div></div>
      {ready && <p className="note">🔔 {t('ready_note')}: {ready}</p>}
      {pending && <p className="note">✋ {t('confirm')}: {pending}</p>}
      <div className="tables">{data.tables.map((x) => {
        const s = !x.active && !x.bill ? 'off' : x.state;
        return <button type="button" key={x.id} data-table={x.number} className={`tbl t-${s}`} onClick={() => setOpen(x.id)}>
          <i aria-hidden="true">{TABLE_ICON[s]}</i><b>{x.number}</b><span>{t('t_' + s)}</span>{x.bill && <small>{money(x.bill.total)}</small>}
          <em>Кушодан →</em>
        </button>;
      })}</div>
      {detail}
      {orderScreen}
    </main>
  );
}

function PayConfirm({ b, v, done }) {
  const [busy, setBusy] = useState(false);
  const pay = async () => {
    setBusy(true);
    await run(async () => { await api(`/api/bills/${b.id}/pay`, { received: v, expected_total: b.total }); toast(`${t('change')}: ${money(v - b.total)}`); done(); });
    closeModal();
  };
  return <><p>{t('table')} {b.table_number}: {t('total')} {money(b.total)}, {t('received')} {money(v)}, {t('change')} {money(v - b.total)}</p><Btn className="ok yes" disabled={busy} onClick={pay}>{t('confirm')}</Btn></>;
}
const sold = (b) => b.orders.filter((o) => o.status !== 'cancelled').flatMap((o) => o.items);

function Receipt({ b, s }) {
  if (!b) return null;
  const p = b.payment;
  return createPortal(
    <div id="receipt">
      <h3>{s.name}</h3><div>{s.address} {s.phone}</div><div>{t('table')} {b.table_number} · №{b.id} · {when(p.created_at)}</div><hr />
      <table><tbody>{sold(b).map((i) => <tr key={i.id}><td>{i.qty} × {L(i, 'name')}</td><td>{money(i.price * i.qty)}</td></tr>)}</tbody></table><hr />
      {b.discount > 0 && <div>{t('discount')}: {money(b.discount)}</div>}
      <b>{t('total')}: {money(p.amount)}</b>
      <div>{t('received')}: {money(p.received)}</div><div>{t('change')}: {money(p.change)}</div><div>{t('cashier')}: {p.cashier}</div>
      {p.status === 'refunded' && <b>{t('s_refunded')}</b>}
    </div>, document.body);
}

function Cashier({ data, reload, me }) {
  const [typed, setTyped] = useState({});
  const [receipt, setReceipt] = useState(null);
  const print = (b) => { flushSync(() => setReceipt(b)); window.print(); };
  return (
    <main className="cashier-workspace">
      <section className="cashier-hero">
        <span className="cashier-hero-icon" aria-hidden="true">✦</span>
        <div><span className="cashier-eyebrow">{t('cashier_workspace')}</span><h1>{t('cashier_welcome')}</h1><p>{t('cashier_subtitle')}</p></div>
        <div className="cashier-hero-count"><b>{data.open.length}</b><span>{t('open_bills')}</span></div>
      </section>
      <h2>{t('open_bills')}</h2>
      {!data.open.length && <div className="cashier-empty-state">
        <span className="cashier-empty-icon" aria-hidden="true">✓</span>
        <div><h3>{t('cashier_no_open_title')}</h3><p>{t('cashier_no_open')}</p></div>
        <span className="cashier-empty-count">0</span>
      </div>}
      <div className="grid">{data.open.map((b) => {
        const v = somoni(typed[b.id] ?? '');
        return (
          <div className="card" key={b.id} data-bill={b.table_number}>
            <div className="row between"><h3>{t('table')} {b.table_number}</h3>{b.requested_at && <span className="badge s-accepted">{t('t_bill')}</span>}</div>
            {sold(b).map((i) => <div className="row between" key={i.id}><span>{i.qty} × {L(i, 'name')}</span><span>{money(i.price * i.qty)}</span></div>)}
            {b.discount > 0 && <div>{t('discount')}: −{money(b.discount)} ({b.discount_reason})</div>}
            <p className="sum"><b>{t('total')}: {money(b.total)}</b></p>
            <label>{t('received')}<input inputMode="decimal" className="received" value={typed[b.id] ?? ''} onChange={(e) => { const x = e.target.value; setTyped((o) => ({ ...o, [b.id]: x })); }} /></label>
            <p>{t('change')}: <b className="change">{v != null && v >= b.total ? money(v - b.total) : '—'}</b></p>
            {!b.all_served && <p className="note">{t('not_served_hint')}</p>}
            <div className="row">
              <Btn className="primary pay" disabled={!b.all_served || !b.orders.length} onClick={() => {
                if (v == null || v < b.total) return toast(t('e_not_enough'));
                openModal(t('confirm'), <PayConfirm b={b} v={v} done={() => { setTyped((o) => ({ ...o, [b.id]: '' })); reload(); }} />);
              }}>{t('pay')}</Btn>
              {me.role === 'admin' && <Btn onClick={() => formModal(t('discount'), [['amount', 'number'], ['reason', 'area']], { amount: b.discount / 100 }, (f) => api(`/api/bills/${b.id}/discount`, { amount: somoni(f.amount), reason: f.reason }), reload)}>{t('discount')}</Btn>}
            </div>
          </div>
        );
      })}</div>
      <h2>{t('paid_bills')}</h2>
      {!data.paid.length && <div className="cashier-empty-state paid-empty">
        <span className="cashier-empty-icon" aria-hidden="true">↗</span>
        <div><h3>{t('cashier_no_paid_title')}</h3><p>{t('cashier_no_paid')}</p></div>
      </div>}
      <div className="grid">{data.paid.map((b) => (
        <div className="card" key={b.id}>
          <div className="row between"><h3>{t('table')} {b.table_number} · {money(b.payment.amount)}</h3><Badge s={b.payment.status === 'refunded' ? 'refunded' : 'paid'} /></div>
          <small>{when(b.payment.created_at)} · {b.payment.cashier} · {t('change')} {money(b.payment.change)}</small>
          <div className="row">
            <Btn className="small" onClick={() => print(b)}>{t('receipt')}</Btn>
            {me.role === 'admin' && b.payment.status === 'confirmed' && <Btn className="small danger" onClick={() => askReason(t('refund'), (reason) => api(`/api/bills/${b.id}/refund`, { reason }), reload)}>{t('refund')}</Btn>}
          </div>
        </div>
      ))}</div>
      <Receipt b={receipt} s={data.settings} />
    </main>
  );
}

const views = { kitchen: Kitchen, waiter: Waiter, cashier: Cashier };
export function Staff({ page, me, buttons }) {
  const { data, reload } = useLive('/api/' + page, 2500);
  const [sound, setSound] = useState(!!audio);
  const post = (url, body = {}) => run(async () => { await api(url, body); await reload(); });
  const View = views[page];
  return (
    <>
      <Header title="Дастархон" sub={t(page)}>
        {page !== 'cashier' && <Btn onClick={() => { audio = audio || new AudioContext(); audio.resume(); beep(); setSound(true); }}>{sound ? '🔔 ' : '🔕 '}{t('sound')}</Btn>}
        {me.role === 'admin' && <a className="btn ghost" href="/admin">{t('admin')}</a>}
        {buttons}
      </Header>
      {data ? <View {...{ data, post, reload, me }} /> : <div className="loading" />}
    </>
  );
}
