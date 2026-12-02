CREATE TABLE IF NOT EXISTS roles(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  role_id INTEGER NOT NULL REFERENCES roles(id), password_hash TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  csrf TEXT NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tables(id INTEGER PRIMARY KEY, number INTEGER UNIQUE NOT NULL, seats INTEGER NOT NULL DEFAULT 4,
  token TEXT UNIQUE NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS categories(id INTEGER PRIMARY KEY, name_tg TEXT NOT NULL, name_ru TEXT NOT NULL,
  icon TEXT NOT NULL DEFAULT '🍽️', sort INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, category_id INTEGER NOT NULL REFERENCES categories(id),
  price INTEGER NOT NULL CHECK(price>=0), weight TEXT NOT NULL DEFAULT '', image TEXT NOT NULL DEFAULT '',
  prep_min INTEGER, available INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS product_translations(product_id INTEGER NOT NULL REFERENCES products(id), lang TEXT NOT NULL,
  name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '', PRIMARY KEY(product_id,lang));
CREATE TABLE IF NOT EXISTS product_ingredients(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  name_tg TEXT NOT NULL, name_ru TEXT NOT NULL DEFAULT '', amount REAL NOT NULL CHECK(amount>=0), unit TEXT NOT NULL DEFAULT 'г',
  allergen INTEGER NOT NULL DEFAULT 0, sort INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS bills(id INTEGER PRIMARY KEY, table_id INTEGER NOT NULL REFERENCES tables(id),
  status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','paid','cancelled','refunded')),
  discount INTEGER NOT NULL DEFAULT 0, discount_reason TEXT, requested_at TEXT, created_at TEXT NOT NULL,
  closed_at TEXT, cleared INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_bill ON bills(table_id) WHERE status='open';
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, public_id TEXT UNIQUE NOT NULL, bill_id INTEGER NOT NULL REFERENCES bills(id),
  table_id INTEGER NOT NULL REFERENCES tables(id), status TEXT NOT NULL DEFAULT 'new'
    CHECK(status IN ('new','accepted','preparing','ready','served','completed','cancelled')),
  payment_status TEXT NOT NULL DEFAULT 'unpaid' CHECK(payment_status IN ('unpaid','paid','refunded')),
  confirmed INTEGER NOT NULL DEFAULT 1, total INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '',
  idem_key TEXT UNIQUE NOT NULL, waiter_id INTEGER REFERENCES users(id), chef_id INTEGER REFERENCES users(id),
  created_at TEXT NOT NULL, accepted_at TEXT, preparing_at TEXT, ready_at TEXT, served_at TEXT, completed_at TEXT, cancel_reason TEXT);
CREATE INDEX IF NOT EXISTS orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS orders_bill ON orders(bill_id);
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
  product_id INTEGER NOT NULL, name_tg TEXT NOT NULL, name_ru TEXT NOT NULL, price INTEGER NOT NULL,
  qty INTEGER NOT NULL CHECK(qty>0), note TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS items_order ON order_items(order_id);
CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY, bill_id INTEGER NOT NULL REFERENCES bills(id),
  amount INTEGER NOT NULL, received INTEGER NOT NULL, change INTEGER NOT NULL, cashier_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL DEFAULT 'confirmed' CHECK(status IN ('confirmed','refunded')), created_at TEXT NOT NULL,
  refunded_at TEXT, refunded_by INTEGER, refund_reason TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS one_payment_per_bill ON payments(bill_id);
CREATE TABLE IF NOT EXISTS order_status_history(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, status TEXT NOT NULL,
  user_id INTEGER, note TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY, user_id INTEGER, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS restaurant_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
