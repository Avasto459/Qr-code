"""Меню, фармоиш, ошхона, официант, касса."""
import secrets, sqlite3
from flask import request, jsonify, g
from . import db
from .core import app, Err, roles, body, text, integer, limit, settings

def table_by_token(c, token):
    t = c.execute("SELECT * FROM tables WHERE token=?", (token,)).fetchone()
    if not t:
        t = c.execute("SELECT * FROM tables WHERE active=1 ORDER BY number LIMIT 1").fetchone()
        if not t:
            raise Err("table_not_found", 404)
    if not t["active"]:
        raise Err("table_inactive", 403)
    return t

def menu_data(c):
    cats = [dict(r) for r in c.execute("SELECT id,name_tg,name_ru,icon FROM categories WHERE active=1 ORDER BY sort,id")]
    prods = [dict(r) for r in c.execute("""SELECT p.id,p.category_id,p.price,p.weight,p.image,p.prep_min,p.available,
        tg.name name_tg,tg.description desc_tg,ru.name name_ru,ru.description desc_ru FROM products p
        JOIN categories k ON k.id=p.category_id AND k.active=1
        JOIN product_translations tg ON tg.product_id=p.id AND tg.lang='tg'
        JOIN product_translations ru ON ru.product_id=p.id AND ru.lang='ru'
        WHERE p.active=1 ORDER BY p.id""")]
    ingredients = {}
    for r in c.execute("SELECT product_id,id,name_tg,name_ru,amount,unit,allergen FROM product_ingredients ORDER BY sort,id"):
        ingredients.setdefault(r["product_id"], []).append(dict(r))
    for product in prods:
        product["ingredients"] = ingredients.get(product["id"], [])
    summary = c.execute("SELECT COUNT(*) count,COALESCE(AVG(rating),0) average FROM reviews").fetchone()
    reviews = [dict(r) for r in c.execute(
        "SELECT rating,comment,created_at FROM reviews WHERE comment<>'' ORDER BY id DESC LIMIT 10")]
    return {"categories": cats, "products": prods,
            "reviews": {"count": summary["count"], "average": round(summary["average"], 1), "items": reviews}}

@app.get("/api/info")
def info():
    with db.read() as c:
        s = settings(c)
    return jsonify(name=s["name"], phone=s.get("phone", ""), color=s.get("color", ""))

@app.get("/api/menu/<token>")
def public_menu(token):
    with db.read() as c:
        t = table_by_token(c, token)
        return jsonify(table=t["number"], restaurant=settings(c)["name"], **menu_data(c))

def order_items(c, ids):
    out = {i: [] for i in ids}
    if ids:
        q = ",".join("?" * len(ids))
        for r in c.execute(f"SELECT i.*,COALESCE(p.image,'') image FROM order_items i LEFT JOIN products p ON p.id=i.product_id WHERE i.order_id IN ({q}) ORDER BY i.id", ids):
            out[r["order_id"]].append(dict(r))
    return out

def list_orders(c, where="1", args=(), limit_n=500):
    rows = [dict(r) for r in c.execute(f"""SELECT o.*,t.number table_number,w.name waiter,k.name chef FROM orders o
        JOIN tables t ON t.id=o.table_id LEFT JOIN users w ON w.id=o.waiter_id LEFT JOIN users k ON k.id=o.chef_id
        WHERE {where} ORDER BY o.id DESC LIMIT {int(limit_n)}""", args)]
    items = order_items(c, [r["id"] for r in rows])
    for r in rows:
        r["items"] = items[r["id"]]
        del r["idem_key"]
    return rows

def history(c, oid, status, user=None, note=None):
    c.execute("INSERT INTO order_status_history(order_id,status,user_id,note,created_at) VALUES(?,?,?,?,?)", (oid, status, user, note, db.now()))

def create_order(table_id_or_token, d, user=None):
    key = text(d.get("idempotency_key"), 80, True)
    if len(key) < 12:
        raise Err("bad_input")
    items = d.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise Err("empty_cart")
    note = text(d.get("note"), 300)
    with db.tx() as c:
        if user:
            t = c.execute("SELECT * FROM tables WHERE id=? AND active=1", (table_id_or_token,)).fetchone()
            if not t:
                raise Err("table_inactive", 403)
        else:
            t = table_by_token(c, table_id_or_token)
        old = c.execute("SELECT id,public_id,table_id FROM orders WHERE idem_key=?", (key,)).fetchone()
        if old:  # пахши такрорӣ: ҳамон фармоиш бармегардад
            if old["table_id"] != t["id"]:
                raise Err("duplicate_key", 409)
            return {"id": old["id"], "public_id": old["public_id"], "duplicate": True}
        lines, total = [], 0
        for it in items:
            if not isinstance(it, dict):
                raise Err("bad_input")
            pid, qty = integer(it.get("product_id"), 1), integer(it.get("qty"), 1, 50)
            p = c.execute("""SELECT p.price,tg.name tg,ru.name ru FROM products p JOIN categories k ON k.id=p.category_id
                JOIN product_translations tg ON tg.product_id=p.id AND tg.lang='tg'
                JOIN product_translations ru ON ru.product_id=p.id AND ru.lang='ru'
                WHERE p.id=? AND p.active=1 AND p.available=1 AND k.active=1""", (pid,)).fetchone()
            if not p:
                raise Err("product_unavailable", 409)
            lines.append((pid, p["tg"], p["ru"], p["price"], qty, text(it.get("note"), 200)))
            total += p["price"] * qty  # нарх танҳо аз база
        bill = c.execute("SELECT id FROM bills WHERE table_id=? AND status='open'", (t["id"],)).fetchone()
        if bill:
            bid = bill["id"]
            c.execute("UPDATE bills SET requested_at=NULL WHERE id=?", (bid,))
        else:
            c.execute("UPDATE bills SET cleared=1 WHERE table_id=?", (t["id"],))
            bid = c.execute("INSERT INTO bills(table_id,created_at) VALUES(?,?)", (t["id"], db.now())).lastrowid
        confirmed = 1 if user or settings(c).get("confirm_qr_orders") != "1" else 0
        public = secrets.token_urlsafe(12)
        oid = c.execute("""INSERT INTO orders(public_id,bill_id,table_id,confirmed,total,note,idem_key,waiter_id,created_at)
            VALUES(?,?,?,?,?,?,?,?,?)""", (public, bid, t["id"], confirmed, total, note, key, user["id"] if user else None, db.now())).lastrowid
        c.executemany("INSERT INTO order_items(order_id,product_id,name_tg,name_ru,price,qty,note) VALUES(?,?,?,?,?,?,?)",
                      [(oid, *l) for l in lines])
        history(c, oid, "new", user["id"] if user else None)
    return {"id": oid, "public_id": public, "duplicate": False}

@app.post("/api/menu/<token>/orders")
def public_order(token):
    limit("order:" + token, 20, 60)
    r = create_order(token, body())
    return jsonify(number=r["id"], public_id=r["public_id"], duplicate=r["duplicate"]), 200 if r["duplicate"] else 201

@app.post("/api/order/<public_id>/review")
def submit_review(public_id):
    limit("review:" + public_id, 8, 3600)
    d = body()
    rating = integer(d.get("rating"), 1, 5)
    comment = text(d.get("comment"), 500)
    try:
        with db.tx() as c:
            order = c.execute("""SELECT o.id,o.bill_id,o.status,o.payment_status,b.status bill_status
                FROM orders o JOIN bills b ON b.id=o.bill_id WHERE o.public_id=?""", (public_id,)).fetchone()
            if not order:
                raise Err("not_found", 404)
            if order["status"] != "completed" or order["payment_status"] != "paid" or order["bill_status"] != "paid":
                raise Err("review_not_ready", 409)
            if c.execute("SELECT 1 FROM reviews WHERE bill_id=?", (order["bill_id"],)).fetchone():
                raise Err("review_exists", 409)
            c.execute("INSERT INTO reviews(bill_id,order_id,rating,comment,created_at) VALUES(?,?,?,?,?)",
                      (order["bill_id"], order["id"], rating, comment, db.now()))
    except sqlite3.IntegrityError:
        raise Err("review_exists", 409)
    return jsonify(ok=True), 201

@app.get("/api/product/<int:pid>")
def public_product(pid):
    """Отдельная страница товара: подробная информация о блюде/напитке."""
    with db.read() as c:
        p = c.execute("""SELECT p.id,p.category_id,p.price,p.weight,p.image,p.prep_min,p.available,p.active,
            tg.name name_tg,tg.description desc_tg,ru.name name_ru,ru.description desc_ru,
            k.name_tg cat_tg,k.name_ru cat_ru,k.icon cat_icon
            FROM products p
            JOIN categories k ON k.id=p.category_id AND k.active=1
            JOIN product_translations tg ON tg.product_id=p.id AND tg.lang='tg'
            JOIN product_translations ru ON ru.product_id=p.id AND ru.lang='ru'
            WHERE p.id=? AND p.active=1""", (pid,)).fetchone()
        if not p:
            raise Err("not_found", 404)
        d = dict(p)
        d["ingredients"] = [dict(r) for r in c.execute(
            "SELECT id,name_tg,name_ru,amount,unit,allergen FROM product_ingredients WHERE product_id=? ORDER BY sort,id", (pid,))]
        return jsonify(d)

@app.get("/api/order/<public_id>")
def public_status(public_id):
    with db.read() as c:
        o = c.execute("""SELECT o.id,o.status,o.payment_status,o.total,o.created_at,o.confirmed,t.number table_number,t.token
            ,o.bill_id,b.status bill_status
            FROM orders o JOIN tables t ON t.id=o.table_id JOIN bills b ON b.id=o.bill_id WHERE public_id=?""", (public_id,)).fetchone()
        if not o:
            raise Err("not_found", 404)
        d = dict(o)
        d["reviewed"] = bool(c.execute("SELECT 1 FROM reviews WHERE bill_id=?", (o["bill_id"],)).fetchone())
        d["can_review"] = (o["status"] == "completed" and o["payment_status"] == "paid"
                           and o["bill_status"] == "paid" and not d["reviewed"])
        del d["bill_id"]
        del d["bill_status"]
        d["items"] = [{k: i[k] for k in ("name_tg", "name_ru", "price", "qty", "note")} for i in order_items(c, [o["id"]])[o["id"]]]
        return jsonify(d)

# ---------- ошхона ----------
@app.get("/api/kitchen")
@roles("kitchen")
def kitchen():
    with db.read() as c:
        rows = list_orders(c, "o.confirmed=1 AND o.status IN ('new','accepted','preparing','ready')")
    for r in rows:  # ошпаз маълумоти молиявиро намебинад
        for k in ("total", "payment_status", "public_id", "bill_id"):
            r.pop(k)
        for i in r["items"]:
            i.pop("price")
    return jsonify(orders=rows[::-1])

FLOW = {"accepted": ("new", "kitchen", "accepted_at"), "preparing": ("accepted", "kitchen", "preparing_at"),
        "ready": ("preparing", "kitchen", "ready_at"), "served": ("ready", "waiter", "served_at")}

@app.post("/api/orders/<int:oid>/status")
@roles("kitchen", "waiter")
def set_status(oid):
    new = body().get("status")
    if not isinstance(new, str) or new not in FLOW:
        raise Err("bad_input")
    prev, role, col = FLOW[new]
    if g.user["role"] not in (role, "admin"):
        raise Err("forbidden", 403)
    with db.tx() as c:
        who = ",chef_id=?" if role == "kitchen" else ",waiter_id=?"
        cur = c.execute(f"UPDATE orders SET status=?,{col}=?{who} WHERE id=? AND status=? AND confirmed=1",
                        (new, db.now(), g.user["id"], oid, prev))
        if not cur.rowcount:
            raise Err("status_conflict", 409)
        history(c, oid, new, g.user["id"])
    return jsonify(ok=True)

@app.post("/api/orders/<int:oid>/confirm")
@roles("waiter")
def confirm(oid):
    with db.tx() as c:
        if not c.execute("UPDATE orders SET confirmed=1,waiter_id=? WHERE id=? AND confirmed=0 AND status='new'", (g.user["id"], oid)).rowcount:
            raise Err("status_conflict", 409)
        history(c, oid, "new", g.user["id"], "confirmed")
    return jsonify(ok=True)

@app.post("/api/orders/<int:oid>/cancel")
@roles("waiter")
def cancel(oid):
    """Админ: ҳама гуна фармоиши пардохтнашуда. Официант: танҳо фармоиши QR-и тасдиқнашуда."""
    reason = text(body().get("reason"), 300, True)
    with db.tx() as c:
        o = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not o:
            raise Err("not_found", 404)
        if g.user["role"] != "admin" and (o["confirmed"] or o["status"] != "new"):
            raise Err("forbidden", 403)
        if o["status"] in ("cancelled", "completed") or o["payment_status"] != "unpaid":
            raise Err("status_conflict", 409)
        c.execute("UPDATE orders SET status='cancelled',cancel_reason=? WHERE id=?", (reason, oid))
        history(c, oid, "cancelled", g.user["id"], reason)
        db.audit(c, g.user["id"], "order_cancel", f"#{oid}: {reason}")
        if not c.execute("SELECT 1 FROM orders WHERE bill_id=? AND status<>'cancelled'", (o["bill_id"],)).fetchone():
            c.execute("UPDATE bills SET status='cancelled',closed_at=?,cleared=1 WHERE id=?", (db.now(), o["bill_id"]))
    return jsonify(ok=True)

# ---------- официант ва ҳисоб ----------
def bill_data(c, bid):
    b = c.execute("SELECT b.*,t.number table_number FROM bills b JOIN tables t ON t.id=b.table_id WHERE b.id=?", (bid,)).fetchone()
    if not b:
        raise Err("not_found", 404)
    d = dict(b)
    d["orders"] = list_orders(c, "o.bill_id=?", (bid,))[::-1]
    d["subtotal"] = sum(o["total"] for o in d["orders"] if o["status"] != "cancelled")
    d["total"] = max(0, d["subtotal"] - d["discount"])
    d["all_served"] = all(o["status"] in ("served", "completed", "cancelled") for o in d["orders"])
    p = c.execute("SELECT p.*,u.name cashier FROM payments p JOIN users u ON u.id=p.cashier_id WHERE bill_id=?", (bid,)).fetchone()
    d["payment"] = dict(p) if p else None
    return d

@app.get("/api/waiter")
@roles("waiter")
def waiter():
    with db.read() as c:
        c.execute("BEGIN")
        tables = []
        for t in c.execute("SELECT id,number,seats,active FROM tables ORDER BY number").fetchall():
            d = dict(t)
            b = c.execute("SELECT id,status,cleared FROM bills WHERE table_id=? ORDER BY id DESC LIMIT 1", (t["id"],)).fetchone()
            d["state"], d["bill"] = "free", None
            if b and b["status"] == "open":
                bill = d["bill"] = bill_data(c, b["id"])
                st = {o["status"] for o in bill["orders"]}
                d["state"] = ("bill" if bill["requested_at"] else "ready" if "ready" in st else
                              "cooking" if st & {"accepted", "preparing"} else "ordered" if "new" in st else "served")
            elif b and b["status"] == "paid" and not b["cleared"]:
                d["state"] = "paid"
            tables.append(d)
        return jsonify(tables=tables, **menu_data(c))

@app.post("/api/waiter/tables/<int:tid>/orders")
@roles("waiter")
def waiter_order(tid):
    r = create_order(tid, body(), g.user)
    return jsonify(number=r["id"], duplicate=r["duplicate"]), 200 if r["duplicate"] else 201

@app.post("/api/waiter/tables/<int:tid>/clear")
@roles("waiter")
def clear_table(tid):
    with db.tx() as c:
        c.execute("UPDATE bills SET cleared=1 WHERE table_id=? AND status<>'open'", (tid,))
    return jsonify(ok=True)

@app.post("/api/bills/<int:bid>/request")
@roles("waiter")
def request_bill(bid):
    with db.tx() as c:
        if not c.execute("UPDATE bills SET requested_at=? WHERE id=? AND status='open'", (db.now(), bid)).rowcount:
            raise Err("status_conflict", 409)
        db.audit(c, g.user["id"], "bill_request", f"bill {bid}")
    return jsonify(ok=True)

@app.post("/api/bills/<int:bid>/discount")
@roles()  # танҳо admin
def discount(bid):
    d = body()
    amount, reason = integer(d.get("amount")), text(d.get("reason"), 300, True)
    with db.tx() as c:
        b = bill_data(c, bid)
        if b["status"] != "open" or amount > b["subtotal"]:
            raise Err("status_conflict", 409)
        c.execute("UPDATE bills SET discount=?,discount_reason=? WHERE id=?", (amount, reason, bid))
        db.audit(c, g.user["id"], "discount", f"bill {bid}: {b['discount']/100} -> {amount/100}: {reason}")
    return jsonify(ok=True)

# ---------- касса ----------
@app.get("/api/cashier")
@roles("cashier")
def cashier():
    with db.read() as c:
        c.execute("BEGIN")
        open_ids = [r[0] for r in c.execute("SELECT id FROM bills WHERE status='open' ORDER BY requested_at IS NULL, requested_at, id")]
        done_ids = [r[0] for r in c.execute("SELECT bill_id FROM payments ORDER BY id DESC LIMIT 30")]
        return jsonify(open=[bill_data(c, i) for i in open_ids], paid=[bill_data(c, i) for i in done_ids], settings=settings(c))

@app.post("/api/bills/<int:bid>/pay")
@roles("cashier")
def pay(bid):
    d = body()
    received, expected = integer(d.get("received")), integer(d.get("expected_total"))
    try:
        with db.tx() as c:
            b = bill_data(c, bid)
            if b["status"] != "open":
                raise Err("already_paid", 409)
            if not b["all_served"]:
                raise Err("not_served", 409)
            if expected != b["total"]:
                raise Err("total_changed", 409)
            if received < b["total"]:
                raise Err("not_enough", 400)
            change, ts = received - b["total"], db.now()
            c.execute("INSERT INTO payments(bill_id,amount,received,change,cashier_id,created_at) VALUES(?,?,?,?,?,?)",
                      (bid, b["total"], received, change, g.user["id"], ts))
            c.execute("UPDATE bills SET status='paid',closed_at=? WHERE id=?", (ts, bid))
            for o in b["orders"]:
                if o["status"] != "cancelled":
                    c.execute("UPDATE orders SET status='completed',payment_status='paid',completed_at=? WHERE id=?", (ts, o["id"]))
                    history(c, o["id"], "completed", g.user["id"], "paid")
            db.audit(c, g.user["id"], "payment", f"bill {bid}: {b['total']/100}, received {received/100}, change {change/100}")
    except sqlite3.IntegrityError:
        raise Err("already_paid", 409)
    return jsonify(change=change)

@app.post("/api/bills/<int:bid>/refund")
@roles()  # танҳо admin, сабаб ҳатмӣ
def refund(bid):
    reason = text(body().get("reason"), 300, True)
    with db.tx() as c:
        if not c.execute("UPDATE payments SET status='refunded',refunded_at=?,refunded_by=?,refund_reason=? WHERE bill_id=? AND status='confirmed'",
                         (db.now(), g.user["id"], reason, bid)).rowcount:
            raise Err("status_conflict", 409)
        c.execute("UPDATE bills SET status='refunded',cleared=1 WHERE id=?", (bid,))
        for o in c.execute("SELECT id FROM orders WHERE bill_id=? AND payment_status='paid'", (bid,)).fetchall():
            c.execute("UPDATE orders SET payment_status='refunded' WHERE id=?", (o["id"],))
            history(c, o["id"], "completed", g.user["id"], "refunded: " + reason)
        db.audit(c, g.user["id"], "refund", f"bill {bid}: {reason}")
    return jsonify(ok=True)
