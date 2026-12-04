import { useState, useEffect } from 'react';
import { t, L, money, when, uid, api, store, fail, errText, useLive } from './lib.jsx';
import { Header, Btn, Badge } from './ui.jsx';
import { fly } from './fx.js';

const parse = (s, d) => { try { return JSON.parse(s) || d; } catch { return d; } };
const Dead = ({ error }) => <><Header title="Дастархон" /><main className="narrow"><p className="note">{errText(error)}</p></main></>;
const dishPhotos = {
  'Омлет с сыром': '/static/dishes/eggs.webp',
  'Оши палав': '/static/dishes/plov.webp',
  'Қурутоб': '/static/dishes/qurutob.webp',
  'Шӯрбо': '/static/dishes/shurpa.webp',
  'Угро': '/static/dishes/ugro.webp',
  'Мантӯ': '/static/dishes/manti.webp',
  'Кабоби гӯсфанд': '/static/dishes/lamb-kebab.webp',
  'Кабоби мурғ': '/static/dishes/chicken-kebab.webp',
  'Шакароб': '/static/dishes/shakarob.webp',
  'Салати юнонӣ': '/static/dishes/greek-salad.webp',
  'Бургери классикӣ': '/static/dishes/burger.webp',
  'Пиццаи Маргарита': '/static/dishes/margherita.webp',
  'Пицца бо занбӯруғ': '/static/dishes/mushroom-pizza.webp',
  'Тухмбирён': '/static/dishes/eggs.webp',
  'Ширбиринҷ': '/static/dishes/rice-pudding.webp',
  'Чак-чак': '/static/dishes/chak-chak.webp',
  'Яхмос': '/static/dishes/ice-cream.webp',
  'Компот': '/static/dishes/compot.webp',
  'Чойи кабуд': '/static/dishes/green-tea.webp',
  'Чойи сиёҳ бо лимӯ': '/static/dishes/black-tea-lemon.webp',
  'Лассанг': '/static/dishes/lassi.webp',
  'Газированная вода': '/static/dishes/sparkling-water.webp',
  'Блинчики с медом': '/static/dishes/pancakes.webp',
  'Чизкейк Нью-Йорк': '/static/dishes/cheesecake.webp',
  'Цезарь с курицей': '/static/dishes/caesar-salad.webp',
  'Салат с лососем': '/static/dishes/salmon-salad.webp',
  'Оливье': '/static/dishes/olivier.webp',
  'Борщ': '/static/dishes/borscht.webp',
  'Томатный суп-пюре': '/static/dishes/tomato-soup.webp',
  'Хаш': '/static/dishes/khash.webp',
  'Гуш-e feeling': '/static/dishes/beef-stew.webp',
  'Лагмон': '/static/dishes/lagman.webp',
  'Люля-кебаб': '/static/dishes/lula-kebab.webp',
  'Шашлык из говядины': '/static/dishes/beef-shashlik.webp',
  'Шашлык из лосося': '/static/dishes/salmon-kebab.webp',
  'Пицца Пепперони': '/static/dishes/pepperoni-pizza.webp',
  'Пицца с курицей': '/static/dishes/chicken-pizza.webp',
  'Чизбургер': '/static/dishes/cheeseburger.webp',
  'Куриный бургер': '/static/dishes/chicken-burger.webp',
  'Лососёвый бургер': '/static/dishes/salmon-burger.webp',
  'Тирамису': '/static/dishes/tiramisu.webp',
  'Шоколадный фондан': '/static/dishes/chocolate-fondant.webp',
};
const imageFor = (p) => (p?.image ? '/uploads/' + p.image : null) || dishPhotos[p?.name_tg];
const fallbackImage = (p) => dishPhotos[p?.name_tg] || null;
const categoryProduct = (products, categoryId) => products.find(
  (p) => p.category_id === categoryId && (imageFor(p) || fallbackImage(p))
);
const imageError = (fallback) => (e) => {
  const img = e.currentTarget;
  if (!fallback) {
    img.style.display = 'none';
    img.parentElement?.classList.add('image-unavailable');
    return;
  }
  if (img.dataset.fallback !== '1' && img.src !== new URL(fallback, location.href).href) {
    img.dataset.fallback = '1';
    img.src = fallback;
  } else {
    img.style.display = 'none';
    img.parentElement.classList.add('image-unavailable');
  }
};

export function Menu({ token, startInCart }) {
  const { data, error, reload } = useLive('/api/menu/' + token, 15000);
  const [view, setView] = useState(startInCart ? 'cart' : 'menu');
  const [cat, setCat] = useState(null);
  const [find, setFind] = useState('');
  const [cart, setCart] = useState(() => parse(store.get('cart:' + token), { items: {}, note: '', idem: null }));
  const [sending, setSending] = useState(false);
  useEffect(() => { store.set('cart:' + token, JSON.stringify(cart)); }, [cart, token]);
  useEffect(() => { if (data) store.set('table', token); }, [data, token]);
  if (error) return <Dead error={error} />;
  if (!data) return <div className="loading" />;

  const prod = (id) => data.products.find((p) => p.id === +id);
  const lines = Object.entries(cart.items).filter(([id]) => prod(id));
  const sum = lines.reduce((s, [id, l]) => s + prod(id).price * l.qty, 0);
  const count = lines.reduce((s, [, l]) => s + l.qty, 0);
  const orders = parse(store.get('orders:' + token), []);
  // ҳар тағйири сабад калиди навро талаб мекунад; такрори ҳамон сабад калиди кӯҳна дорад
  const change = (fn) => setCart((c) => ({ ...fn(c), idem: null }));
  const setQty = (id, d) => change((c) => {
    const items = { ...c.items };
    const l = items[id] || { qty: 0, note: '' };
    const qty = Math.min(50, l.qty + d);
    if (qty <= 0) delete items[id]; else items[id] = { ...l, qty };
    return { ...c, items };
  });
  const go = (v) => { setView(v); scrollTo(0, 0); };
  const icon = (id) => data.categories.find((c) => c.id === id)?.icon || '🍽️';
  const picture = (p) => {
    const src = imageFor(p) || fallbackImage(p);
    if (!src) return <span className="pic noimg" role="img" aria-label={L(p, 'name')}>🍽️</span>;
    return <img className="pic" src={src} alt={L(p, 'name')} loading="lazy" onError={imageError(fallbackImage(p))} />;
  };
  const heroProduct = data.products.find((p) => p.name_tg === 'Оши палав') || data.products[0];
  const hero = dishPhotos[heroProduct?.name_tg] || imageFor(heroProduct) || '/static/dishes/plov.webp';
  // Открываем товар на отдельной странице вместо модального окна
  const details = (p) => {
    location.href = '/menu/' + token + '/product/' + p.id;
  };

  const q = find.trim().toLocaleLowerCase();
  const sections = data.categories.filter((c) => q || cat === null || c.id === cat)
    .map((c) => ({ c, list: data.products.filter((p) => p.category_id === c.id && (!q || `${p.name_tg} ${p.name_ru}`.toLocaleLowerCase().includes(q))) }))
    .filter((x) => x.list.length);
  // Вертикальная карточка товара в стиле референса (скриншот 4)
  const card = (p, i) => (
    <article className="dish" key={p.id} style={{ '--i': i % 6 }}>
      <button type="button" className="open" aria-label={L(p, 'name')} onClick={() => details(p)}>
        {picture(p)}
        {p.weight && <span className="weight-badge">{p.weight}</span>}
        {!p.available && <span className="badge s-cancelled">{t('unavailable')}</span>}
      </button>
      <div className="body">
        <div className="row between" style={{ marginBottom: '4px' }}>
          <h3>{L(p, 'name')}</h3>
          <span className="price">{money(p.price)}</span>
        </div>
        <p className="desc">{L(p, 'desc') || ''}</p>
        <div className="row between" style={{ marginTop: 'auto' }}>
          <span className="prep-time">{p.prep_min ? `⏱ ${p.prep_min} ${t('min')}` : ''}</span>
          {!p.available ? <span className="badge s-cancelled">{t('unavailable')}</span>
            : cart.items[p.id] ? qty(p.id)
            : <Btn className="add" aria-label={`${t('add')}: ${L(p, 'name')}`} onClick={(e) => { fly(e.currentTarget); setQty(p.id, 1); }}><span aria-hidden="true">+</span>{t('add')}</Btn>}
        </div>
      </div>
    </article>
  );

  async function send() {
    if (sending || !lines.length) return;
    setSending(true);
    const idem = cart.idem || uid();
    const kept = { ...cart, idem };
    setCart(kept); store.set('cart:' + token, JSON.stringify(kept));
    try {
      const r = await api(`/api/menu/${token}/orders`, { idempotency_key: idem, note: cart.note, items: lines.map(([id, l]) => ({ product_id: +id, qty: l.qty, note: l.note })) });
      store.set('cart:' + token, JSON.stringify({ items: {}, note: '', idem: null }));
      if (!orders.some((o) => o.id === r.public_id)) store.set('orders:' + token, JSON.stringify([{ id: r.public_id, n: r.number }, ...orders].slice(0, 10)));
      location.href = '/order/' + r.public_id;
    } catch (e) {
      if (e.code === 'product_unavailable') {
        try {
          const fresh = await api('/api/menu/' + token);
          change((c) => ({ ...c, items: Object.fromEntries(Object.entries(c.items).filter(([id]) => fresh.products.some((p) => p.id === +id && p.available))) }));
          reload();
        } catch (x) { fail(x); }
      }
      fail(e); setSending(false);
    }
  }

  const qty = (id) => (
    <span className="qty"><Btn aria-label="−" onClick={() => setQty(id, -1)}>−</Btn><b>{cart.items[id].qty}</b><Btn aria-label="+" onClick={() => setQty(id, 1)}>+</Btn></span>
  );

  return (
    <>
      <Header title={data.restaurant} />
      <main className="narrow">
        {view === 'menu' && <>
          <div className="banner">
            {hero && <img src={hero} alt="" onError={imageError('/static/dishes/plov.webp')} />}
            <div className="banner-copy">
              <span className="banner-kicker">{t('welcome')}</span>
              <b>{data.restaurant}</b>
            </div>
            <div className="table-badge">{t('table')} {data.table ?? 1}</div>
          </div>
          <nav className={'catbar' + (count ? ' has-cart' : '')} aria-label={t('category')}>
            <Btn className={'all' + (cat === null ? ' on' : '')} onClick={() => setCat(null)}><span className="dot">🍽️</span>{t('all')}</Btn>
            {data.categories.map((c) => {
              const product = categoryProduct(data.products, c.id);
              const src = product && (imageFor(product) || fallbackImage(product));
              return <button type="button" key={c.id} className={'cat' + (c.id === cat ? ' on' : '')} aria-pressed={c.id === cat} onClick={() => { setCat(c.id); setFind(''); }}>
                <span className="dot category-icon" aria-hidden="true">
                  {src ? <img src={src} alt="" loading="lazy" onError={imageError(fallbackImage(product))} /> : c.icon || '🍽️'}
                </span>{L(c, 'name')}
              </button>;
            })}
          </nav>
          <div className="search-wrap">
            <svg className="search-icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.2 4.2" /></svg>
            <input type="search" className="search" placeholder={t('search')} aria-label={t('search')} value={find} onChange={(e) => setFind(e.target.value)} />
            {find && <Btn className="clear-search" aria-label={t('clear_search')} onClick={() => setFind('')}>×</Btn>}
          </div>
          {sections.map(({ c, list }) => (
            <section key={c.id}>
              <h2>{L(c, 'name')}</h2>
              <div className="dishes">{list.map(card)}</div>
            </section>
          ))}
          {!sections.length && <p>{t('none')}</p>}
          <section className="reviews-section">
            <h2>{t('reviews')}</h2>
            <div className="review-summary">
              <strong>★ {data.reviews.average.toFixed(1)}</strong>
              <span>{t('review_average')} · {data.reviews.count} {t('review_count')}</span>
            </div>
            {data.reviews.items.length
              ? <div className="review-list">{data.reviews.items.map((review, index) => (
                <article className="review-card" key={`${review.created_at}-${index}`}>
                  <span className="review-stars" aria-label={`${review.rating} / 5`}>{'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}</span>
                  {review.comment && <p>{review.comment}</p>}
                  <small>{when(review.created_at)}</small>
                </article>
              ))}</div>
              : <p className="review-empty">{t('review_empty')}</p>}
          </section>
          {orders.length > 0 && <><h2>{t('my_orders')}</h2><div className="row">{orders.map((o) => <a className="btn" key={o.id} href={'/order/' + o.id}>№{o.n}</a>)}</div></>}
        </>}
        {view === 'cart' && <>
          <Btn onClick={() => go('menu')}>← {t('back')}</Btn>
          <h2>{t('cart')}</h2>
          {lines.length ? <>
            {lines.map(([id, l]) => (
              <div className="card line" key={id}>
                <div className="row between"><h3>{L(prod(id), 'name')}</h3><span className="price">{money(prod(id).price * l.qty)}</span></div>
                <div className="row">{qty(id)}
                  <input className="grow" placeholder={t('note')} aria-label={t('note')} maxLength="200" value={l.note}
                    onChange={(e) => { const note = e.target.value; change((c) => ({ ...c, items: { ...c.items, [id]: { ...c.items[id], note } } })); }} />
                </div>
              </div>
            ))}
            <label>{t('order_note')}<textarea maxLength="300" rows="2" value={cart.note} onChange={(e) => { const note = e.target.value; change((c) => ({ ...c, note })); }} /></label>
            <p>{t('pay_cash')}</p>
          </> : <p>{t('empty')}</p>}
        </>}
      </main>
      {view === 'cart' ? lines.length > 0 && <div className="bar"><Btn className="primary send" disabled={sending} onClick={send}><span>{t('send')}</span><span>{money(sum)}</span></Btn></div>
        : count > 0 && <div className="bar"><Btn key={count} className="primary tocart" onClick={() => go('cart')}>
          <span className="cart-bar-main">
            <span className="cart-icon-wrap"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h2l2.2 10.1a2 2 0 0 0 2 1.6h8.5a2 2 0 0 0 1.9-1.4L21 8H6" /><circle cx="10" cy="20" r="1" /><circle cx="18" cy="20" r="1" /></svg><span className="cart-count">{count}</span></span>
            <span className="cart-bar-label"><b>{t('cart')}</b><small>{count} {t('qty')}</small></span>
          </span>
          <span className="cart-bar-total"><b>{money(sum)}</b><span aria-hidden="true">→</span></span>
        </Btn></div>}
    </>
  );
}

export function OrderStatus({ id }) {
  const { data: o, error, reload } = useLive('/api/order/' + id, 3000);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [sendingReview, setSendingReview] = useState(false);
  if (error) return <Dead error={error} />;
  if (!o) return <div className="loading" />;
  const steps = ['new', 'accepted', 'preparing', 'ready', 'served', 'completed'];
  const at = steps.indexOf(o.status);
  const sendReview = async (event) => {
    event.preventDefault();
    if (sendingReview) return;
    setSendingReview(true);
    try {
      await api(`/api/order/${id}/review`, { rating, comment });
      await reload();
    } catch (e) {
      fail(e);
    } finally {
      setSendingReview(false);
    }
  };
  return (
    <>
      <Header title={`${t('order')} №${o.id}`} sub={`${t('table')} ${o.table_number}`} />
      <main className="narrow">
        <div className="row"><Badge s={o.status} /><Badge s={o.payment_status} /></div>
        {!o.confirmed && o.status === 'new' && <p className="note">{t('wait_confirm')}</p>}
        {o.status !== 'cancelled' && <div className="steps">{steps.map((s, i) => <div key={s} className={i <= at ? 'done' : ''}>{t('s_' + s)}</div>)}</div>}
        <div className="card">
          {o.items.map((i, n) => <div className="row between" key={n}><span>{i.qty} × {L(i, 'name')}{i.note && <small> — {i.note}</small>}</span><span>{money(i.price * i.qty)}</span></div>)}
          <hr />
          <div className="row between"><b>{t('total')}</b><span className="price">{money(o.total)}</span></div>
        </div>
        <p>{t('pay_cash')}</p>
        <a className="btn" href={'/menu/' + o.token}>{t('more')}</a>
        {o.can_review && <form className="card review-form" onSubmit={sendReview}>
          <h2>{t('review_prompt')}</h2>
          <div className="review-rating" role="group" aria-label={t('review_prompt')}>
            {[1, 2, 3, 4, 5].map((value) => <button key={value} type="button" className={value <= rating ? 'selected' : ''}
              aria-label={`${value} / 5`} aria-pressed={rating === value} onClick={() => setRating(value)}>★</button>)}
          </div>
          <label>{t('review_comment')}<textarea maxLength={500} rows={3} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
          <button type="submit" className="primary" disabled={sendingReview}>{t('review_submit')}</button>
        </form>}
        {o.reviewed && <p className="review-thanks">{t('review_sent')}</p>}
      </main>
    </>
  );
}


export function ProductPage({ token, pid }) {
  const { data, error } = useLive('/api/menu/' + token, 0);
  const [cart, setCart] = useState(() => parse(store.get('cart:' + token), { items: {}, note: '', idem: null }));
  useEffect(() => { store.set('cart:' + token, JSON.stringify(cart)); }, [cart, token]);
  useEffect(() => { if (data) store.set('table', token); }, [data, token]);

  if (error) return <Dead error={error} />;
  if (!data) return <div className="loading" />;

  const p = data.products.find((product) => product.id === pid);
  if (!p) return <Dead error={{ code: 'not_found' }} />;
  const available = p.available;
  const quantity = cart.items[pid]?.qty || 0;
  const cartLines = Object.entries(cart.items).filter(([id]) => data.products.some((product) => product.id === +id));
  const cartCount = cartLines.reduce((total, [, line]) => total + line.qty, 0);
  const cartSum = cartLines.reduce((total, [id, line]) => total + data.products.find((product) => product.id === +id).price * line.qty, 0);
  const imageUrl = imageFor(p) || fallbackImage(p);
  const category = data.categories.find((item) => item.id === p.category_id);

  const changeQty = (d) => {
    setCart((c) => {
      const items = { ...c.items };
      const current = items[pid] || { qty: 0, note: '' };
      const n = Math.min(50, Math.max(0, current.qty + d));
      if (n <= 0) delete items[pid]; else items[pid] = { ...current, qty: n };
      return { ...c, items, idem: null };
    });
  };

  return (
    <>
      <Header title={data.restaurant} sub={`${t('table')} ${data.table ?? 1}`} />
      <main className="narrow">
        <div className="product-page">
          <Btn onClick={() => { location.href = '/menu/' + token; }} className="back-btn">← {t('back')}</Btn>
          <div className="product-gallery">
            {imageUrl
              ? <img className="product-photo" src={imageUrl} alt={L(p, 'name')} onError={imageError(fallbackImage(p))} />
              : <div className="product-photo noimg" role="img" aria-label={L(p, 'name')}>🍽️</div>}
            {p.weight && <span className="product-weight">{p.weight}</span>}
          </div>
          <div className="product-info">
            <span className="product-cat">{category ? L(category, 'name') : ''}</span>
            <h1>{L(p, 'name')}</h1>
            <div className="product-price">{money(p.price)}</div>
            <p className="product-desc">{L(p, 'desc') || ''}</p>
            <dl className="product-details">
              {p.weight && <><dt>{t('weight_l')}</dt><dd>{p.weight}</dd></>}
              {p.prep_min && <><dt>{t('time_l')}</dt><dd>{p.prep_min} {t('min')}</dd></>}
            </dl>
            {p.ingredients && p.ingredients.length > 0 && (
              <div className="product-ingredients">
                <h4>{t('composition')}</h4>
                <ul>
                  {p.ingredients.map((ing) => (
                    <li key={ing.id}>{L(ing, 'name') || ing.name_tg} <span className="ing-amt">{ing.amount} {ing.unit}</span></li>
                  ))}
                </ul>
              </div>
            )}
            <div className="product-actions">
              {!available ? (
                <span className="badge s-cancelled">{t('unavailable')}</span>
              ) : (
                <>
                  <div className="qty-control">
                    <Btn onClick={() => changeQty(-1)} disabled={quantity <= 0} aria-label="−">−</Btn>
                    <b>{quantity}</b>
                    <Btn onClick={() => changeQty(+1)} disabled={quantity >= 50} aria-label="+">+</Btn>
                  </div>
                  <Btn className="primary add-to-cart" disabled={quantity >= 50} onClick={() => changeQty(1)}>
                    + {t('add')}
                  </Btn>
                </>
              )}
            </div>
          </div>
        </div>
      </main>
      {cartCount > 0 && <div className="bar"><Btn className="primary tocart" onClick={() => { location.href = '/cart'; }}>
        <span className="cart-bar-main">
          <span className="cart-icon-wrap"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 4h2l2.2 10.1a2 2 0 0 0 2 1.6h8.5a2 2 0 0 0 1.9-1.4L21 8H6" /><circle cx="10" cy="20" r="1" /><circle cx="18" cy="20" r="1" /></svg><span className="cart-count">{cartCount}</span></span>
          <span className="cart-bar-label"><b>{t('cart')}</b><small>{cartCount} {t('qty')}</small></span>
        </span>
        <span className="cart-bar-total"><b>{money(cartSum)}</b><span aria-hidden="true">→</span></span>
      </Btn></div>}
    </>
  );
}
