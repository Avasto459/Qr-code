path = '/Users/apple/Downloads/dastarkhon-v5 2/frontend/src/menu.jsx'
with open(path, 'r') as f:
    content = f.read()

# Append ProductPage component after OrderStatus function
product_page_code = '''

export function ProductPage({ token, pid }) {
  const { data, error, reload } = useLive('/api/product/' + pid, 0);
  const [cart, setCart] = useState(() => parse(store.get('cart:' + token), { items: {}, note: '', idem: null }));
  const [qtyVal, setQtyVal] = useState(cart.items[pid]?.qty || 0);
  const [sending, setSending] = useState(false);
  useEffect(() => { store.set('cart:' + token, JSON.stringify(cart)); }, [cart, token]);

  if (error) return <Dead error={error} />;
  if (!data) return <div className="loading" />;

  const p = data;
  const available = p.available;
  const inCart = cart.items[pid]?.qty || 0;
  const imageUrl = p.image ? '/uploads/' + p.image : '/static/dishes/plov.webp';

  const changeQty = (d) => {
    const n = Math.min(50, Math.max(0, inCart + d));
    setQtyVal(n);
    setCart((c) => {
      const items = { ...c.items };
      if (n <= 0) delete items[pid]; else items[pid] = { qty: n, note: '' };
      return { ...c, items };
    });
  };

  const addToCart = async () => {
    if (!available || qtyVal <= 0) return;
    setSending(true);
    try {
      const idem = cart.idem || uid();
      const kept = { ...cart, idem };
      setCart(kept);
      store.set('cart:' + token, JSON.stringify(kept));
      await api(`/api/menu/${token}/orders`, {
        idempotency_key: idem,
        note: cart.note,
        items: [{ product_id: pid, qty: qtyVal, note: '' }]
      });
      toast(t('sent'));
      location.href = '/order/pending';
    } catch (e) {
      fail(e);
      setSending(false);
    }
  };

  return (
    <>
      <Header title={data.restaurant} sub={`${t('table')} ${data.table}`} />
      <main className="narrow">
        <div className="product-page">
          <Btn onClick={() => { location.href = '/menu/' + token; }} className="back-btn">← {t('back')}</Btn>
          <div className="product-gallery">
            <img className="product-photo" src={imageUrl} alt={L(p, 'name')} onError={(e) => { e.currentTarget.src = '/static/dishes/plov.webp'; }} />
          </div>
          <div className="product-info">
            <span className="product-cat">{L(p, 'cat_ru') || L(p, 'cat_tg') || ''}</span>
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
                    <Btn onClick={() => changeQty(-1)} disabled={qtyVal <= 0} aria-label="−">−</Btn>
                    <b>{qtyVal}</b>
                    <Btn onClick={() => changeQty(+1)} disabled={qtyVal >= 50} aria-label="+">+</Btn>
                  </div>
                  <Btn className="primary add-to-cart" disabled={sending || qtyVal <= 0} onClick={addToCart}>
                    {sending ? '…' : '+'} {t('add')}
                  </Btn>
                </>
              )}
            </div>
          </div>
        </div>
      </main>
      {qtyVal > 0 && <div className="bar"><Btn className="primary tocart" onClick={() => { location.href = '/menu/' + token + '?view=cart'; }}><span>🛒 {t('cart')} ({qtyVal})</span></Btn></div>}
    </>
  );
}
'''

content = content.rstrip() + '\n' + product_page_code + '\n'

with open(path, 'w') as f:
    f.write(content)
print('ProductPage component appended successfully')