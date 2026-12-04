"""Панели администратор: dashboard, меню, мизҳо/QR, кормандон, ҳисобот, танзимот."""
import io, ipaddress, os, re, secrets, socket, sqlite3, ssl, urllib.request
from urllib.parse import urlsplit, urlunsplit
from datetime import datetime, timedelta, timezone
from flask import request, jsonify, g, send_file, send_from_directory
from PIL import Image, ImageDraw, ImageFont, ImageOps
from reportlab.graphics.barcode import qr
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import ParagraphStyle
from openpyxl import Workbook
from openpyxl.styles import Font
from . import db
from .translate import to_russian
from .core import app, Err, roles, body, text, integer, settings
from .orders import list_orders, menu_data

FONTS = os.path.join(db.ROOT, "fonts")
pdfmetrics.registerFont(TTFont("DV", os.path.join(FONTS, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", os.path.join(FONTS, "DejaVuSans-Bold.ttf")))

def utc(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def day(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=db.TZ)
    except (ValueError, TypeError, OverflowError):
        raise Err("bad_date")

def today():
    return datetime.now(db.TZ).replace(hour=0, minute=0, second=0, microsecond=0)

def revenue(c, a, b):
    r = c.execute("SELECT COALESCE(SUM(amount),0),COUNT(*) FROM payments WHERE status='confirmed' AND created_at>=? AND created_at<?", (a, b)).fetchone()
    return r[0], r[1]

@app.get("/api/admin/dashboard")
@roles()
def dashboard():
    t = today()
    end = utc(t + timedelta(days=1))
    with db.read() as c:
        count = lambda w: c.execute(f"SELECT COUNT(*) FROM orders WHERE created_at>=? AND {w}", (utc(t),)).fetchone()[0]
        live = lambda w: c.execute(f"SELECT COUNT(*) FROM orders WHERE {w}").fetchone()[0]
        d_rev, d_n = revenue(c, utc(t), end)
        paid_orders = c.execute("""SELECT COUNT(*) FROM orders o JOIN payments p ON p.bill_id=o.bill_id
            WHERE p.status='confirmed' AND p.created_at>=? AND o.status<>'cancelled'""", (utc(t),)).fetchone()[0]
        return jsonify(today=count("1"), new=live("status IN ('new','accepted')"), preparing=live("status='preparing'"),
            ready=live("status='ready'"), completed=count("status='completed'"), revenue_day=d_rev,
            revenue_week=revenue(c, utc(t - timedelta(days=t.weekday())), end)[0],
            revenue_month=revenue(c, utc(t.replace(day=1)), end)[0],
            average_order=d_rev // paid_orders if paid_orders else 0, bills_paid=d_n)

@app.get("/api/admin/orders")
@roles()
def admin_orders():
    w, args, a = ["1"], [], request.args
    if a.get("from"):
        w.append("o.created_at>=?"); args.append(utc(day(a["from"])))
    if a.get("to"):
        w.append("o.created_at<?"); args.append(utc(day(a["to"]) + timedelta(days=1)))
    for key, col in (("number", "o.id"), ("table", "t.number"), ("chef", "o.chef_id"), ("waiter", "o.waiter_id")):
        if a.get(key):
            if not re.fullmatch(r"\d{1,9}", a[key]):
                raise Err("bad_input")
            w.append(f"{col}=?"); args.append(int(a[key]))
    for key in ("status", "payment_status"):
        if a.get(key):
            w.append(f"o.{key}=?"); args.append(a[key])
    with db.read() as c:
        rows = list_orders(c, " AND ".join(w), args, 300)
        bills = {r["id"]: dict(r) for r in c.execute("SELECT id,status,discount FROM bills")}
        for r in rows:
            r["bill"] = bills[r["bill_id"]]
        staff = [dict(r) for r in c.execute("SELECT u.id,u.name,r.name role FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.name")]
    return jsonify(orders=rows, staff=staff)

@app.get("/api/admin/reviews")
@roles()
def admin_reviews():
    with db.read() as c:
        rows = [dict(r) for r in c.execute("""SELECT r.rating,r.comment,r.created_at,o.id order_number,t.number table_number
            FROM reviews r JOIN orders o ON o.id=r.order_id JOIN tables t ON t.id=o.table_id
            ORDER BY r.id DESC LIMIT 300""")]
    return jsonify(reviews=rows)

@app.get("/api/admin/orders/<int:oid>/history")
@roles()
def order_history(oid):
    with db.read() as c:
        return jsonify(history=[dict(r) for r in c.execute("""SELECT h.status,h.note,h.created_at,u.name user FROM order_status_history h
            LEFT JOIN users u ON u.id=h.user_id WHERE order_id=? ORDER BY h.id""", (oid,))])

@app.get("/api/admin/menu")
@roles()
def admin_menu():
    with db.read() as c:
        cats = [dict(r) for r in c.execute("SELECT * FROM categories ORDER BY sort,id")]
        prods = [dict(r) for r in c.execute("""SELECT p.*,tg.name name_tg,tg.description desc_tg,ru.name name_ru,ru.description desc_ru
            FROM products p JOIN product_translations tg ON tg.product_id=p.id AND tg.lang='tg'
            JOIN product_translations ru ON ru.product_id=p.id AND ru.lang='ru' ORDER BY p.category_id,p.id""")]
    return jsonify(categories=cats, products=prods)

@app.post("/api/admin/categories")
@roles()
def save_category():
    d = body()
    name_tg = text(d.get("name_tg"), 60, True)
    name_ru = text(d.get("name_ru"), 60) or (to_russian(name_tg) or name_tg)[:60]
    v = (name_tg, name_ru, text(d.get("icon"), 8) or "🍽️",
         integer(d.get("sort"), 0, 9999), int(bool(d.get("active", True))))
    with db.tx() as c:
        if d.get("id"):
            c.execute("UPDATE categories SET name_tg=?,name_ru=?,icon=?,sort=?,active=? WHERE id=?", (*v, integer(d["id"], 1)))
        else:
            c.execute("INSERT INTO categories(name_tg,name_ru,icon,sort,active) VALUES(?,?,?,?,?)", v)
        db.audit(c, g.user["id"], "category_save", v[0])
    return jsonify(ok=True)

@app.post("/api/admin/products")
@roles()
def save_product():
    d = body()
    cat, price = integer(d.get("category_id"), 1), integer(d.get("price"), 0, 10**8)
    prep = None if d.get("prep_min") in (None, "") else integer(d["prep_min"], 0, 600)
    v = (cat, price, text(d.get("weight"), 30), prep, int(bool(d.get("available", True))), int(bool(d.get("active", True))))
    tg = (text(d.get("name_tg"), 80, True), text(d.get("desc_tg"), 400))
    ru = [text(d.get("name_ru"), 80), text(d.get("desc_ru"), 400)]
    previous = None
    if d.get("id"):
        with db.read() as c:
            previous = c.execute("SELECT name,description FROM product_translations WHERE product_id=? AND lang='ru'", (integer(d["id"], 1),)).fetchone()
    translated = True
    for i, limit_len in enumerate((80, 400)):  # русии холӣ худкор тарҷума мешавад
        if not ru[i] and tg[i]:
            result = to_russian(tg[i])
            if result:
                ru[i] = result[:limit_len]
            else:
                translated = False
                ru[i] = previous[i] if previous and previous[i] else tg[i]
    names = {"tg": tg, "ru": tuple(ru)}
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM categories WHERE id=?", (cat,)).fetchone():
            raise Err("bad_input")
        if d.get("id"):
            pid = integer(d["id"], 1)
            old = c.execute("SELECT price FROM products WHERE id=?", (pid,)).fetchone()
            if not old:
                raise Err("not_found", 404)
            c.execute("UPDATE products SET category_id=?,price=?,weight=?,prep_min=?,available=?,active=? WHERE id=?", (*v, pid))
            if old["price"] != price:
                db.audit(c, g.user["id"], "price_change", f"product {pid}: {old['price']/100} -> {price/100}")
        else:
            pid = c.execute("""SELECT 1+MAX(COALESCE((SELECT MAX(id) FROM products),0),COALESCE((SELECT MAX(product_id) FROM order_items),0))""").fetchone()[0]
            c.execute("INSERT INTO products(id,category_id,price,weight,prep_min,available,active) VALUES(?,?,?,?,?,?,?)", (pid, *v))
        for lang, (n, desc) in names.items():
            c.execute("INSERT OR REPLACE INTO product_translations VALUES(?,?,?,?)", (pid, lang, n, desc))
        db.audit(c, g.user["id"], "product_save", f"{pid} {names['tg'][0]}")
    return jsonify(id=pid, translated=translated)

@app.get("/api/admin/products/<int:pid>/ingredients")
@roles()
def get_product_ingredients(pid):
    with db.read() as c:
        if not c.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone():
            raise Err("not_found", 404)
        rows = [dict(r) for r in c.execute("SELECT * FROM product_ingredients WHERE product_id=? ORDER BY sort,id", (pid,))]
    return jsonify(ingredients=rows)

@app.post("/api/admin/products/<int:pid>/ingredients")
@roles()
def save_product_ingredients(pid):
    d = body(); rows = d.get("ingredients")
    if not isinstance(rows, list) or len(rows) > 100:
        raise Err("bad_input")
    clean = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict): raise Err("bad_input")
        name_tg = text(row.get("name_tg"), 80, True)
        name_ru = text(row.get("name_ru"), 80) or name_tg
        unit = text(row.get("unit"), 12, True)
        try: amount = float(row.get("amount"))
        except (TypeError, ValueError): raise Err("bad_input")
        if not name_tg or amount <= 0 or amount > 100000 or unit not in ("г", "кг", "мл", "л", "адад"):
            raise Err("bad_input")
        clean.append((pid, name_tg, name_ru, amount, unit, int(bool(row.get("allergen"))), i))
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone(): raise Err("not_found", 404)
        c.execute("DELETE FROM product_ingredients WHERE product_id=?", (pid,))
        c.executemany("INSERT INTO product_ingredients(product_id,name_tg,name_ru,amount,unit,allergen,sort) VALUES(?,?,?,?,?,?,?)", clean)
        db.audit(c, g.user["id"], "ingredients_save", f"product {pid}: {len(clean)} ingredients")
    return jsonify(ok=True, count=len(clean))

@app.post("/api/admin/products/<int:pid>/delete")
@roles()
def delete_product(pid):
    """Фармоишҳои гузашта ном ва нархи худро нигоҳ медоранд (snapshot)."""
    with db.tx() as c:
        p = c.execute("SELECT name FROM product_translations WHERE product_id=? AND lang='tg'", (pid,)).fetchone()
        if not p:
            raise Err("not_found", 404)
        c.execute("DELETE FROM product_translations WHERE product_id=?", (pid,))
        c.execute("DELETE FROM products WHERE id=?", (pid,))
        db.audit(c, g.user["id"], "product_delete", f"{pid} {p['name']}")
    return jsonify(ok=True)

def store_image(pid, stream):
    try:
        img = Image.open(stream)
        if img.format not in ("JPEG", "PNG", "WEBP") or img.width * img.height > 40_000_000:
            raise Err("bad_image")
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((1600, 1600))
    except Err:
        raise
    except Exception:
        raise Err("bad_image")
    name = secrets.token_hex(10) + ".webp"
    with db.tx() as c:
        if not c.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone():
            raise Err("not_found", 404)
        img.save(os.path.join(db.UPLOADS, name), "WEBP", quality=82)
        c.execute("UPDATE products SET image=? WHERE id=?", (name, pid))
        db.audit(c, g.user["id"], "product_image", pid)
    return jsonify(image=name)

@app.post("/api/admin/products/<int:pid>/image")
@roles()
def upload_image(pid):
    f = request.files.get("image")
    if not f:
        raise Err("bad_image")
    return store_image(pid, f.stream)

def public_url(url):
    """Танҳо суроғаҳои оммавии интернет (на шабакаи дохилӣ)."""
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            raise Err("bad_url")
        found = socket.getaddrinfo(p.hostname, p.port or 443)
    except (OSError, ValueError):
        raise Err("url_failed")
    if any(not ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in found):
        raise Err("bad_url")

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def download(url, limit=8 * 1024 * 1024):
    public_url(url)
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        context = ssl.create_default_context()
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), SafeRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Dastarkhon"}), timeout=10) as r:
            data = r.read(limit + 1)
    except Err:
        raise
    except Exception:
        raise Err("url_failed")
    if len(data) > limit:
        raise Err("bad_image")
    return data

@app.post("/api/admin/products/<int:pid>/image-url")
@roles()
def image_url(pid):
    return store_image(pid, io.BytesIO(download(text(body().get("url"), 2000, True))))

@app.get("/uploads/<name>")
def uploads(name):
    return send_from_directory(db.UPLOADS, name, max_age=86400 * 30)

# ---------- мизҳо ва QR ----------
def lan_ip():
    # Аввал интерфейси фаъоли шабакаро меёбем; баъд ба суроғаҳои hostname fallback мекунем.
    for target in (("10.255.255.255", 1), ("8.8.8.8", 80)):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(target)
            address = s.getsockname()[0]
            if address and not address.startswith("127."):
                return address
        except OSError:
            pass
        finally:
            s.close()
    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = item[4][0]
            if not address.startswith("127."):
                return address
    except OSError:
        pass
    return "127.0.0.1"

def base_url(c):
    """Суроғаи воқеан дастрас барои QR; localhost дар телефон кушода намешавад."""
    configured = (settings(c).get("base_url") or "").strip()
    url = configured or request.host_url
    parts = urlsplit(url)
    local_hosts = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
    if (parts.hostname or "").lower() in local_hosts:
        host = lan_ip()
        try:
            port = parts.port
        except ValueError:
            port = None
        if port is None:
            try:
                port = int(request.environ.get("SERVER_PORT") or 8000)
            except (TypeError, ValueError):
                port = 8000
        netloc = f"{host}:{port}"
        url = urlunsplit((parts.scheme or request.scheme, netloc, parts.path.rstrip("/"), "", ""))
    return url.rstrip("/")

@app.get("/api/admin/tables")
@roles()
def admin_tables():
    with db.read() as c:
        base = base_url(c)
        return jsonify(tables=[dict(r, url=f"{base}/menu/{r['token']}") for r in c.execute("SELECT * FROM tables ORDER BY number")], base=base)

@app.post("/api/admin/tables")
@roles()
def save_table():
    d = body()
    number, seats, active = integer(d.get("number"), 1, 999), integer(d.get("seats"), 1, 100), int(bool(d.get("active", True)))
    try:
        with db.tx() as c:
            if d.get("id"):
                c.execute("UPDATE tables SET number=?,seats=?,active=? WHERE id=?", (number, seats, active, integer(d["id"], 1)))
                c.execute("UPDATE tables SET token=? WHERE id=?", (f"table-{number}", integer(d["id"], 1)))
            else:
                c.execute("INSERT INTO tables(number,seats,active,token) VALUES(?,?,?,?)", (number, seats, active, f"table-{number}"))
            db.audit(c, g.user["id"], "table_save", f"{number} active={active}")
    except sqlite3.IntegrityError:
        raise Err("duplicate", 409)
    return jsonify(ok=True)

@app.post("/api/admin/tables/<int:tid>/regenerate")
@roles()
def regenerate(tid):
    with db.tx() as c:
        t = c.execute("SELECT number FROM tables WHERE id=?", (tid,)).fetchone()
        if not t:
            raise Err("not_found", 404)
        c.execute("UPDATE tables SET token=? WHERE id=?", (f"table-{t['number']}", tid))
        db.audit(c, g.user["id"], "qr_regenerate", tid)
    return jsonify(ok=True)

def matrix(url):
    w = qr.QrCodeWidget(url, barLevel="H")
    w.qr.make()
    n = w.qr.getModuleCount()
    return [[bool(w.qr.isDark(r, c)) for c in range(n)] for r in range(n)]

def qr_png(url, number, name):
    m = matrix(url)
    n, s = len(m), 16
    q = (n + 8) * s
    img = Image.new("RGB", (q, q + 220), "white")
    d = ImageDraw.Draw(img)
    for r in range(n):
        for c in range(n):
            if m[r][c]:
                d.rectangle([(c + 4) * s, (r + 4) * s + 100, (c + 5) * s - 1, (r + 5) * s + 99], fill="black")
    big = ImageFont.truetype(os.path.join(FONTS, "DejaVuSans-Bold.ttf"), 48)
    small = ImageFont.truetype(os.path.join(FONTS, "DejaVuSans.ttf"), 28)
    d.text((q / 2, 60), name, font=big, fill="#123d2e", anchor="mm")
    d.text((q / 2, q + 125), f"Мизи {number}  ·  Стол {number}", font=big, fill="black", anchor="mm")
    d.text((q / 2, q + 185), "Скан кунед · Сканируйте", font=small, fill="#555555", anchor="mm")
    b = io.BytesIO()
    img.save(b, "PNG")
    b.seek(0)
    return b

@app.get("/api/admin/tables/<int:tid>/qr.png")
@roles()
def table_png(tid):
    with db.read() as c:
        t = c.execute("SELECT * FROM tables WHERE id=?", (tid,)).fetchone()
        if not t:
            raise Err("not_found", 404)
        b = qr_png(f"{base_url(c)}/menu/{t['token']}", t["number"], settings(c)["name"])
    return send_file(b, mimetype="image/png", as_attachment=True, download_name=f"qr-table-{t['number']}.png")

@app.get("/api/admin/qr.pdf")
@roles()
def qr_pdf():
    """4 миз дар як саҳифаи A4."""
    with db.read() as c:
        base, name = base_url(c), settings(c)["name"]
        tables = c.execute("SELECT * FROM tables WHERE active=1 ORDER BY number").fetchall()
    out = io.BytesIO()
    pdf = canvas.Canvas(out, pagesize=A4)
    W, H = A4
    for i, t in enumerate(tables):
        if i and i % 4 == 0:
            pdf.showPage()
        x, y = (i % 2) * W / 2, H / 2 - (i % 4 // 2) * H / 2
        pdf.setStrokeColor(colors.lightgrey)
        pdf.rect(x + 12, y + 12, W / 2 - 24, H / 2 - 24)
        pdf.setFillColor(colors.HexColor("#123d2e"))
        pdf.setFont("DVB", 20)
        pdf.drawCentredString(x + W / 4, y + H / 2 - 55, name[:22])
        pdf.setFillColor(colors.black)
        m = matrix(f"{base}/menu/{t['token']}")
        n = len(m)
        s = 220 / n
        left, top = x + W / 4 - 110, y + H / 2 - 90
        for r in range(n):
            for k in range(n):
                if m[r][k]:
                    pdf.rect(left + k * s, top - (r + 1) * s, s + .1, s + .1, stroke=0, fill=1)
        pdf.setFont("DVB", 18)
        pdf.drawCentredString(x + W / 4, y + 72, f"Мизи {t['number']} · Стол {t['number']}")
        pdf.setFont("DV", 10)
        pdf.drawCentredString(x + W / 4, y + 50, "Скан кунед ва фармоиш диҳед")
        pdf.drawCentredString(x + W / 4, y + 35, "Сканируйте и закажите")
    if not tables:
        pdf.drawString(50, 800, "-")
    pdf.save()
    out.seek(0)
    return send_file(out, mimetype="application/pdf", as_attachment=True, download_name="qr-all-tables.pdf")

# ---------- кормандон ----------
@app.get("/api/admin/employees")
@roles()
def employees():
    with db.read() as c:
        return jsonify(users=[dict(r) for r in c.execute("SELECT u.id,u.login,u.name,u.active,r.name role FROM users u JOIN roles r ON r.id=u.role_id ORDER BY u.id")])

@app.post("/api/admin/employees")
@roles()
def save_employee():
    d = body()
    login = text(d.get("login"), 40, True).lower()
    name, role, active = text(d.get("name"), 80, True), d.get("role"), int(bool(d.get("active", True)))
    pw = text(d.get("password"), 100)
    if not re.fullmatch(r"[a-z0-9_.-]{3,40}", login):
        raise Err("bad_login")
    if pw and len(pw) < 8:
        raise Err("weak_password")
    try:
        with db.tx() as c:
            r = c.execute("SELECT id FROM roles WHERE name=?", (str(role),)).fetchone()
            if not r:
                raise Err("bad_input")
            if d.get("id"):
                uid = integer(d["id"], 1)
                if uid == g.user["id"] and (role != "admin" or not active):
                    raise Err("self_lockout", 409)
                old = c.execute("SELECT role_id,active FROM users WHERE id=?", (uid,)).fetchone()
                if not old:
                    raise Err("not_found", 404)
                c.execute("UPDATE users SET login=?,name=?,role_id=?,active=? WHERE id=?", (login, name, r["id"], active, uid))
                if pw:
                    c.execute("UPDATE users SET password_hash=? WHERE id=?", (db.hash_password(pw), uid))
                    db.audit(c, g.user["id"], "password_reset", login)
                if (pw and uid != g.user["id"]) or old["role_id"] != r["id"] or not active:
                    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                if old["role_id"] != r["id"]:
                    db.audit(c, g.user["id"], "role_change", f"{login} -> {role}")
            else:
                if not pw:
                    raise Err("weak_password")
                c.execute("INSERT INTO users(login,name,role_id,password_hash,active) VALUES(?,?,?,?,?)", (login, name, r["id"], db.hash_password(pw), active))
            db.audit(c, g.user["id"], "employee_save", f"{login} {role} active={active}")
    except sqlite3.IntegrityError:
        raise Err("duplicate", 409)
    return jsonify(ok=True)

# ---------- ҳисобот ----------
def report_data():
    a, t = request.args, today()
    period = a.get("period", "day")
    if period == "week":
        start, last = t - timedelta(days=t.weekday()), t
    elif period == "month":
        start, last = t.replace(day=1), t
    elif period == "custom":
        start, last = day(a.get("from")), day(a.get("to"))
    else:
        start, last = t, t
    if last < start or (last - start).days > 3660:
        raise Err("bad_date")
    x, y = utc(start), utc(last + timedelta(days=1))
    paid = "FROM payments p JOIN bills b ON b.id=p.bill_id WHERE p.status='confirmed' AND p.created_at>=? AND p.created_at<?"
    with db.read() as c:
        c.execute("BEGIN")
        total, bills = revenue(c, x, y)
        orders = c.execute("SELECT COUNT(*) FROM orders WHERE created_at>=? AND created_at<? AND status<>'cancelled'", (x, y)).fetchone()[0]
        top = [list(r) for r in c.execute(f"""SELECT i.name_tg,SUM(i.qty),SUM(i.qty*i.price) FROM order_items i JOIN orders o ON o.id=i.order_id
            WHERE o.status<>'cancelled' AND o.bill_id IN (SELECT b.id {paid}) GROUP BY i.name_tg ORDER BY 2 DESC,3 DESC LIMIT 20""", (x, y))]
        tables = [list(r) for r in c.execute(f"""SELECT t.number,COUNT(*),SUM(q.amount) FROM (SELECT b.table_id,p.amount {paid}) q
            JOIN tables t ON t.id=q.table_id GROUP BY t.number ORDER BY 3 DESC""", (x, y))]
        pays = [[r["id"], db.local(r["created_at"]), r["number"], r["amount"], r["name"]] for r in c.execute("""SELECT p.id,p.created_at,t.number,p.amount,u.name
            FROM payments p JOIN bills b ON b.id=p.bill_id JOIN tables t ON t.id=b.table_id JOIN users u ON u.id=p.cashier_id
            WHERE p.status='confirmed' AND p.created_at>=? AND p.created_at<? ORDER BY p.id""", (x, y))]
    return {"from": start.strftime("%Y-%m-%d"), "to": last.strftime("%Y-%m-%d"), "revenue": total, "bills": bills, "orders": orders,
            "average": total // bills if bills else 0, "top": top, "tables": tables, "payments": pays}

@app.get("/api/admin/report")
@roles()
def report():
    return jsonify(report_data())

def sections(r):
    m = lambda v: v / 100
    return [
        ("Ҷамъбаст", ["Нишондиҳанда", "Қимат"], [["Даромад (сомонӣ)", m(r["revenue"])], ["Фармоишҳо", r["orders"]],
            ["Чекҳои пардохтшуда", r["bills"]], ["Миёнаи чек (сомонӣ)", m(r["average"])]]),
        ("Маҳсулоти серхаридор", ["Маҳсулот", "Миқдор", "Маблағ (пеш аз тахфиф)"], [[n, q, m(s)] for n, q, s in r["top"]]),
        ("Даромад аз рӯи миз", ["Миз", "Чекҳо", "Даромад"], [[n, q, m(s)] for n, q, s in r["tables"]]),
        ("Пардохтҳо", ["№", "Вақт", "Миз", "Маблағ", "Кассир"], [[i, w, t, m(a), u] for i, w, t, a, u in r["payments"]]),
    ]

@app.get("/api/admin/report.xlsx")
@roles()
def report_xlsx():
    r = report_data()
    wb = Workbook()
    wb.remove(wb.active)
    for title, head, rows in sections(r):
        ws = wb.create_sheet(title[:31])
        ws.append(head)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append(row)
            for cell in ws[ws.max_row]:
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # матн ҳеҷ гоҳ формула намешавад
        for col in "ABCDE":
            ws.column_dimensions[col].width = 26
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return send_file(out, as_attachment=True, download_name=f"report-{r['from']}_{r['to']}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.get("/api/admin/report.pdf")
@roles()
def report_pdf():
    r = report_data()
    out = io.BytesIO()
    h = ParagraphStyle("h", fontName="DVB", fontSize=13, spaceAfter=8, leading=17)
    story = [Paragraph(f"Ҳисобот: {r['from']} — {r['to']}", h)]
    for title, head, rows in sections(r):
        story += [Spacer(1, 10), Paragraph(title, h)]
        t = Table([head] + [[str(v) for v in row] for row in rows] if rows else [head], repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "DV"), ("FONTNAME", (0, 0), (-1, 0), "DVB"), ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), .5, colors.lightgrey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3e9d8"))]))
        story.append(t)
    SimpleDocTemplate(out, pagesize=A4).build(story)
    out.seek(0)
    return send_file(out, mimetype="application/pdf", as_attachment=True, download_name=f"report-{r['from']}_{r['to']}.pdf")

# ---------- танзимот, журнал, backup ----------
@app.get("/api/admin/settings")
@roles()
def get_settings():
    with db.read() as c:
        logs = [dict(r) for r in c.execute("SELECT a.*,u.name user FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 200")]
        return jsonify(settings=settings(c), logs=logs)

@app.post("/api/admin/settings")
@roles()
def set_settings():
    d = body()
    v = {"name": text(d.get("name"), 40, True), "address": text(d.get("address"), 100), "phone": text(d.get("phone"), 40),
         "base_url": text(d.get("base_url"), 200).rstrip("/"), "confirm_qr_orders": "1" if d.get("confirm_qr_orders") else "0", "color": text(d.get("color"), 7)}
    if v["color"] and not re.fullmatch(r"#[0-9a-fA-F]{6}", v["color"]):
        raise Err("bad_input")
    if v["base_url"] and not re.fullmatch(r"https?://[^\s/]+(/[^\s]*)?", v["base_url"]):
        raise Err("bad_url")
    with db.tx() as c:
        c.executemany("INSERT OR REPLACE INTO restaurant_settings VALUES(?,?)", list(v.items()))
        db.audit(c, g.user["id"], "settings_save", v)
    return jsonify(ok=True)

@app.get("/api/admin/backup")
@roles()
def backup():
    from .backup import make_backup
    with db.tx() as c:
        db.audit(c, g.user["id"], "backup_download")
    path = make_backup()
    return send_file(path, as_attachment=True, download_name=os.path.basename(path))
