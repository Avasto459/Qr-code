path = '/Users/apple/Downloads/dastarkhon-v5 2/frontend/src/menu.jsx'
with open(path, 'r') as f:
    content = f.read()

# 1. Update imports - add navigate helper
old_import = "import { t, L, money, uid, api, store, toast, fail, errText, useLive, openModal, closeModal } from './lib.jsx';"
new_import = "import { t, L, money, uid, api, store, toast, fail, errText, useLive, openModal, closeModal } from './lib.jsx';\nimport { RESTAURANT_PHONE } from './lib.jsx';"
content = content.replace(old_import, new_import, 1)

# 2. Replace the details() function - navigate to product page instead of modal
old_details = """  const details = (p) => openModal(L(p, 'name'), (
    <div className=\"info\">
      {picture(p)}
      <h4>{t('composition')}</h4><p>{L(p, 'desc') || '—'}</p>
      <dl>
        {p.weight && <><dt>{t('weight_l')}</dt><dd>{p.weight}</dd></>}
        {p.prep_min && <><dt>{t('time_l')}</dt><dd>{p.prep_min} {t('min')}</dd></>}
      </dl>
      <div className=\"row between\">
        <span className=\"price\">{money(p.price)}</span>
        {p.available ? <Btn className=\"primary\" onClick={() => { setQty(p.id, 1); closeModal(); }}>+ {t('add')}</Btn> : <span className=\"badge s-cancelled\">{t('unavailable')}</span>}
      </div>
    </div>
  ));"""

new_details = """  // Открываем товар на отдельной странице вместо модального окна
  const details = (p) => {
    location.href = '/menu/' + token + '/product/' + p.id;
  };"""

content = content.replace(old_details, new_details, 1)

# 3. Replace the card component with vertical redesign
old_card = """  const card = (p, i) => (
    <article className=\"dish\" key={p.id} style={{ '--i': i % 6 }}>
      <button type=\"button\" className=\"open\" aria-label={L(p, 'name')} onClick={() => details(p)}>{picture(p)}</button>
      <div className=\"body\">
        <h3>{L(p, 'name')}</h3>
        <p>{[p.weight, p.prep_min ? `⏱ ${p.prep_min} ${t('min')}` : ''].filter(Boolean).join(' · ')}</p>
        <div className=\"row between\">
          <span className=\"price\">{money(p.price)}</span>
          {!p.available ? <span className=\"badge s-cancelled\">{t('unavailable')}</span>
            : cart.items[p.id] ? qty(p.id)
              : <Btn className=\"add\" aria-label={`${t('add')}: ${L(p, 'name')}`} onClick={(e) => { fly(e.currentTarget); setQty(p.id, 1); }}>+</Btn>}
        </div>
      </div>
    </article>
  );"""

new_card = """  // Вертикальная карточка товара в стиле референса (скриншот 4)
  const card = (p, i) => (
    <article className=\"dish\" key={p.id} style={{ '--i': i % 6 }}>
      <button type=\"button\" className=\"open\" aria-label={L(p, 'name')} onClick={() => details(p)}>
        {picture(p)}
        {p.weight && <span className=\"weight-badge\">{p.weight}</span>}
        {!p.available && <span className=\"badge s-cancelled\">{t('unavailable')}</span>}
      </button>
      <div className=\"body\">
        <div className=\"row between\" style={{ marginBottom: '4px' }}>
          <h3>{L(p, 'name')}</h3>
          <span className=\"price\">{money(p.price)}</span>
        </div>
        <p className=\"desc\">{L(p, 'desc') || ''}</p>
        <div className=\"row between\" style={{ marginTop: 'auto' }}>
          <span className=\"prep-time\">{p.prep_min ? `⏱ ${p.prep_min} ${t('min')}` : ''}</span>
          {!p.available ? <span className=\"badge s-cancelled\">{t('unavailable')}</span>
            : cart.items[p.id] ? qty(p.id)
              : <Btn className=\"add\" aria-label={`${t('add')}: ${L(p, 'name')}`} onClick={(e) => { fly(e.currentTarget); setQty(p.id, 1); }}>+</Btn>}
        </div>
      </div>
    </article>
  );"""

content = content.replace(old_card, new_card, 1)

# 4. Update banner to include table badge
old_banner = """          <div className=\"banner\">
            {hero && <img src={hero} alt=\"\" onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/dishes/plov.webp'; }} />}
            <div><b>{data.restaurant}</b><span>{t('table')} {data.table}</span></div>
          </div>"""

new_banner = """          <div className=\"banner\">
            {hero && <img src={hero} alt=\"\" onError={(e) => { e.currentTarget.onerror = null; e.currentTarget.src = '/static/dishes/plov.webp'; }} />}
            <div className=\"table-badge\">{t('table')} {data.table}</div>
            <div className=\"banner-info\"><b>{data.restaurant}</b><span>{t('table')} {data.table}</span></div>
          </div>"""

content = content.replace(old_banner, new_banner, 1)

with open(path, 'w') as f:
    f.write(content)
print('menu.jsx part 1 patched successfully')