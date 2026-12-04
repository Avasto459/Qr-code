"""Санҷиши пурра (сервери ҳақиқӣ, базаи муваққатӣ):  python tests/test_system.py"""
import io, json, os, shutil, subprocess, sys, tempfile, time, unittest, uuid, zipfile, sqlite3
import urllib.request, urllib.error, http.cookiejar
from concurrent.futures import ThreadPoolExecutor
from openpyxl import load_workbook
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}"
PW = "test-password-1"
DATA = tempfile.mkdtemp()

class Client:
    def __init__(self, login=None, password=PW):
        self.jar = http.cookiejar.CookieJar()
        self.open = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar)).open
        self.csrf = ""
        if login:
            s, d = self.post("/api/login", {"login": login, "password": password})
            assert s == 200, d
            self.csrf = d["csrf"]

    def call(self, path, data=None, headers=None, raw=None):
        h = dict(headers or {})
        body = raw
        if data is not None:
            body = json.dumps(data).encode()
            h["Content-Type"] = "application/json"
        if body is not None and self.csrf:
            h.setdefault("X-CSRF-Token", self.csrf)
        try:
            with self.open(urllib.request.Request(BASE + path, body, h), timeout=60) as r:
                content, status, ct = r.read(), r.status, r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            content, status, ct = e.read(), e.code, e.headers.get("Content-Type", "")
        return status, json.loads(content) if "json" in ct else content

    get = call
    def post(self, path, data=None, **k):
        return self.call(path, {} if data is None else data, **k)

def start():
    env = dict(os.environ, DASTARKHON_DATA=DATA, PORT=str(PORT), DASTARKHON_ASK_PASSWORD="1")
    code = ("from app import db; db.init({r:'%s' for r in ['admin','kitchen','waiter','cashier']}); import runpy; runpy.run_path('run.py', run_name='__main__')" % PW)
    p = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=env, stdout=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(BASE + "/cart", timeout=1); return p
        except Exception:
            time.sleep(.1)
    raise RuntimeError("server did not start")

def order(token, items, key=None, **extra):
    return Client().post(f"/api/menu/{token}/orders", {"idempotency_key": key or uuid.uuid4().hex, "items": items, **extra})

class SystemTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = start()
        cls.admin, cls.kitchen, cls.waiter, cls.cashier = (Client(x) for x in ["admin", "kitchen", "waiter", "cashier"])
        cls.tables = cls.admin.get("/api/admin/tables")[1]["tables"]
        menu = Client().get("/api/menu/" + cls.tables[0]["token"])[1]
        cls.p1, cls.p2 = menu["products"][0], menu["products"][1]

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate(); cls.server.wait(); shutil.rmtree(DATA)

    def ok(self, result, status=200):
        self.assertEqual(result[0], status, result[1]); return result[1]

    def err(self, result, status, code):
        self.assertEqual((result[0], result[1].get("error")), (status, code))

    def cook(self, oid):
        for s in ("accepted", "preparing", "ready"):
            self.ok(self.kitchen.post(f"/api/orders/{oid}/status", {"status": s}))
        self.ok(self.waiter.post(f"/api/orders/{oid}/status", {"status": "served"}))

    def bill(self, number):
        return next(t for t in self.waiter.get("/api/waiter")[1]["tables"] if t["number"] == number)

    def test_01_full_flow(self):
        t = self.tables[0]
        key = uuid.uuid4().hex
        items = [{"product_id": self.p1["id"], "qty": 2, "note": "бе пиёз", "price": 1}]
        o = self.ok(order(t["token"], items, key, total=1), 201)
        again = self.ok(order(t["token"], items, key))
        self.assertEqual((again["number"], again["duplicate"]), (o["number"], True))
        st = self.ok(Client().get("/api/order/" + o["public_id"]))
        self.assertEqual(st["total"], 2 * self.p1["price"])  # нархи муштарӣ нодида гирифта шуд
        k = self.ok(self.kitchen.get("/api/kitchen"))["orders"]
        self.assertNotIn("total", k[0]); self.assertNotIn("price", k[0]["items"][0])
        self.assertEqual(self.bill(1)["state"], "ordered")
        self.err(self.kitchen.post(f"/api/orders/{o['number']}/status", {"status": "ready"}), 409, "status_conflict")
        b = self.bill(1)["bill"]
        self.err(self.cashier.post(f"/api/bills/{b['id']}/pay", {"received": 10**6, "expected_total": b["total"]}), 409, "not_served")
        self.cook(o["number"])
        self.ok(self.waiter.post(f"/api/bills/{b['id']}/request"))
        self.assertEqual(self.bill(1)["state"], "bill")
        self.err(self.cashier.post(f"/api/bills/{b['id']}/pay", {"received": 100, "expected_total": b["total"]}), 400, "not_enough")
        self.err(self.cashier.post(f"/api/bills/{b['id']}/pay", {"received": 10**6, "expected_total": 1}), 409, "total_changed")
        pay = lambda _: self.cashier.post(f"/api/bills/{b['id']}/pay", {"received": b["total"] + 500, "expected_total": b["total"]})
        with ThreadPoolExecutor(5) as ex:
            results = list(ex.map(pay, range(5)))
        self.assertEqual(sorted(r[0] for r in results), [200, 409, 409, 409, 409], results)
        self.assertEqual(next(r[1] for r in results if r[0] == 200)["change"], 500)
        st = Client().get("/api/order/" + o["public_id"])[1]
        self.assertEqual((st["status"], st["payment_status"]), ("completed", "paid"))
        self.assertEqual(self.bill(1)["state"], "paid")
        self.ok(self.waiter.post(f"/api/waiter/tables/{t['id']}/clear"))
        self.assertEqual(self.bill(1)["state"], "free")
        hist = self.admin.get(f"/api/admin/orders/{o['number']}/history")[1]["history"]
        self.assertEqual([h["status"] for h in hist], ["new", "accepted", "preparing", "ready", "served", "completed"])

    def test_01_reviews(self):
        table = self.tables[1]
        o = self.ok(order(table["token"], [{"product_id": self.p1["id"], "qty": 1}]), 201)
        self.err(Client().post(f"/api/order/{o['public_id']}/review", {"rating": 5, "comment": "Аъло"}), 409, "review_not_ready")
        self.cook(o["number"])
        bill = self.bill(table["number"])["bill"]
        self.ok(self.waiter.post(f"/api/bills/{bill['id']}/request"))
        self.ok(self.cashier.post(f"/api/bills/{bill['id']}/pay", {
            "received": bill["total"], "expected_total": bill["total"]
        }))

        status = self.ok(Client().get(f"/api/order/{o['public_id']}"))
        self.assertTrue(status["can_review"])
        self.err(Client().post(f"/api/order/{o['public_id']}/review", {"rating": 6}), 400, "bad_input")
        self.ok(Client().post(f"/api/order/{o['public_id']}/review", {"rating": 5, "comment": "Аъло!"}), 201)
        self.err(Client().post(f"/api/order/{o['public_id']}/review", {"rating": 4}), 409, "review_exists")
        self.assertTrue(self.ok(Client().get(f"/api/order/{o['public_id']}"))["reviewed"])
        menu = self.ok(Client().get(f"/api/menu/{table['token']}"))
        self.assertEqual(menu["reviews"]["count"], 1)
        self.assertEqual(menu["reviews"]["average"], 5)
        self.assertEqual(menu["reviews"]["items"][0]["comment"], "Аъло!")
        self.assertEqual(self.ok(self.admin.get("/api/admin/reviews"))["reviews"][0]["rating"], 5)

    def test_02_price_snapshot_and_availability(self):
        t = self.tables[1]
        o = self.ok(order(t["token"], [{"product_id": self.p2["id"], "qty": 1}]), 201)
        full = next(p for p in self.admin.get("/api/admin/menu")[1]["products"] if p["id"] == self.p2["id"])
        self.ok(self.admin.post("/api/admin/products", {**full, "price": full["price"] + 700}))
        self.assertEqual(Client().get("/api/order/" + o["public_id"])[1]["total"], self.p2["price"])
        self.ok(self.admin.post("/api/admin/products", {**full, "available": False}))
        self.err(order(t["token"], [{"product_id": self.p2["id"], "qty": 1}]), 409, "product_unavailable")
        self.ok(self.admin.post("/api/admin/products", full))
        logs = self.admin.get("/api/admin/settings")[1]["logs"]
        self.assertIn("price_change", [l["action"] for l in logs])

    def test_03_bad_input(self):
        tok = self.tables[2]["token"]
        for items in ([], [{"product_id": self.p1["id"], "qty": 0}], [{"product_id": self.p1["id"], "qty": -3}],
                      [{"product_id": self.p1["id"], "qty": 1.5}], [{"product_id": 99999, "qty": 1}], ["x"]):
            self.assertIn(order(tok, items)[0], (400, 409), items)
        self.err(order("no-such-token", [{"product_id": 1, "qty": 1}]), 404, "table_not_found")
        self.assertEqual(self.admin.get("/api/admin/orders?number=abc")[0], 400)
        self.assertEqual(self.admin.get("/api/admin/report?period=custom&from=x&to=y")[0], 400)
        inj = self.admin.get("/api/admin/orders?status=new'%20OR%201=1--")[1]
        self.assertEqual(inj["orders"], [])

    def test_04_security(self):
        self.err(Client().get("/api/kitchen"), 401, "login_required")
        for client, path in [(self.kitchen, "/api/cashier"), (self.kitchen, "/api/admin/report"), (self.waiter, "/api/admin/menu"),
                             (self.waiter, "/api/cashier"), (self.cashier, "/api/kitchen"), (self.cashier, "/api/admin/backup")]:
            self.err(client.get(path), 403, "forbidden")
        for path in ("/api/bills/1/discount", "/api/bills/1/refund"):
            for c in (self.waiter, self.cashier):
                self.err(c.post(path, {"amount": 1, "reason": "x"}), 403, "forbidden")
        self.err(self.waiter.post("/api/orders/1/status", {"status": "accepted"}), 403, "forbidden")
        self.err(self.admin.post("/api/admin/settings", {"name": "x"}, headers={"X-CSRF-Token": "wrong"}), 403, "csrf")
        self.err(Client().post("/api/login", {"login": "admin", "password": PW}, headers={"Origin": "http://evil.example"}), 403, "bad_origin")
        cookie = urllib.request.urlopen(urllib.request.Request(BASE + "/api/login", json.dumps({"login": "waiter", "password": PW}).encode(),
                                        {"Content-Type": "application/json"})).headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie); self.assertIn("SameSite=Lax", cookie)
        codes = [Client().post("/api/login", {"login": "nobody", "password": "bad-password"})[0] for _ in range(10)]
        self.assertEqual(codes[-1], 429)

    def test_05_qr_and_tables(self):
        self.ok(self.admin.post("/api/admin/tables", {"number": 50, "seats": 2}))
        t = next(x for x in self.admin.get("/api/admin/tables")[1]["tables"] if x["number"] == 50)
        self.err(self.admin.post("/api/admin/tables", {"number": 50, "seats": 2}), 409, "duplicate")
        self.ok(self.admin.post("/api/admin/tables", {**t, "active": False}))
        self.err(order(t["token"], [{"product_id": self.p1["id"], "qty": 1}]), 403, "table_inactive")
        self.ok(self.admin.post("/api/admin/tables", {**t, "active": True}))
        self.ok(self.admin.post(f"/api/admin/tables/{t['id']}/regenerate"))
        self.err(Client().get("/api/menu/" + t["token"]), 404, "table_not_found")
        png = self.ok(self.admin.get(f"/api/admin/tables/{t['id']}/qr.png"))
        self.assertEqual(Image.open(io.BytesIO(png)).format, "PNG")
        self.assertTrue(self.ok(self.admin.get("/api/admin/qr.pdf")).startswith(b"%PDF"))

    def test_06_waiter_confirm_cancel(self):
        base = {"name": "Дастархон", "address": "", "phone": "", "base_url": ""}
        self.ok(self.admin.post("/api/admin/settings", {**base, "confirm_qr_orders": True}))
        o = self.ok(order(self.tables[3]["token"], [{"product_id": self.p1["id"], "qty": 1}]), 201)
        self.assertNotIn(o["number"], [x["id"] for x in self.kitchen.get("/api/kitchen")[1]["orders"]])
        self.ok(self.waiter.post(f"/api/orders/{o['number']}/confirm"))
        self.assertIn(o["number"], [x["id"] for x in self.kitchen.get("/api/kitchen")[1]["orders"]])
        self.err(self.waiter.post(f"/api/orders/{o['number']}/cancel", {"reason": "x"}), 403, "forbidden")
        self.err(self.admin.post(f"/api/orders/{o['number']}/cancel", {"reason": ""}), 400, "bad_input")
        self.ok(self.admin.post(f"/api/orders/{o['number']}/cancel", {"reason": "муштарӣ рафт"}))
        self.assertEqual(self.bill(4)["state"], "free")
        self.ok(self.admin.post("/api/admin/settings", {**base, "confirm_qr_orders": False}))

    def test_07_waiter_order_discount_refund_reports(self):
        t = self.tables[4]
        before = self.admin.get("/api/admin/report?period=day")[1]["revenue"]
        data = {"idempotency_key": uuid.uuid4().hex, "items": [{"product_id": self.p1["id"], "qty": 3}]}
        first = self.ok(self.waiter.post(f"/api/waiter/tables/{t['id']}/orders", data), 201)
        second = self.ok(order(t["token"], [{"product_id": self.p1["id"], "qty": 1}]), 201)
        self.cook(first["number"]); self.cook(second["number"])
        b = self.bill(5)["bill"]
        self.assertEqual((len(b["orders"]), b["total"]), (2, 4 * self.p1["price"]))
        self.err(self.admin.post(f"/api/bills/{b['id']}/discount", {"amount": b["total"] + 1, "reason": "r"}), 409, "status_conflict")
        self.ok(self.admin.post(f"/api/bills/{b['id']}/discount", {"amount": 100, "reason": "меҳмони доимӣ"}))
        total = b["total"] - 100
        self.assertEqual(self.admin.get("/api/admin/report?period=day")[1]["revenue"], before)  # пардохтнашуда даромад нест
        self.ok(self.cashier.post(f"/api/bills/{b['id']}/pay", {"received": total, "expected_total": total}))
        for period in ("day", "week", "month"):
            self.assertGreaterEqual(self.admin.get("/api/admin/report?period=" + period)[1]["revenue"], total)
        self.assertEqual(self.admin.get("/api/admin/report?period=day")[1]["revenue"], before + total)
        dash = self.admin.get("/api/admin/dashboard")[1]
        self.assertEqual(dash["revenue_day"], before + total)
        xlsx = self.ok(self.admin.get("/api/admin/report.xlsx?period=day"))
        self.assertEqual(load_workbook(io.BytesIO(xlsx))["Ҷамъбаст"]["B2"].value, (before + total) / 100)
        self.assertTrue(self.ok(self.admin.get("/api/admin/report.pdf?period=month")).startswith(b"%PDF"))
        self.err(self.admin.post(f"/api/bills/{b['id']}/refund", {"reason": " "}), 400, "bad_input")
        self.ok(self.admin.post(f"/api/bills/{b['id']}/refund", {"reason": "хато"}))
        self.assertEqual(self.admin.get("/api/admin/report?period=day")[1]["revenue"], before)
        self.err(self.admin.post(f"/api/bills/{b['id']}/refund", {"reason": "боз"}), 409, "status_conflict")
        found = self.admin.get(f"/api/admin/orders?table=5&payment_status=refunded")[1]["orders"]
        self.assertEqual(len(found), 2)

    def test_08_admin_crud(self):
        self.ok(self.admin.post("/api/admin/categories", {"name_tg": "Нав", "name_ru": "Новое", "icon": "⭐", "sort": 20}))
        cat = self.admin.get("/api/admin/menu")[1]["categories"][-1]
        pid = self.ok(self.admin.post("/api/admin/products", {"category_id": cat["id"], "price": 1500, "name_tg": "<img src=x>", "name_ru": "тест"}))["id"]
        buf = io.BytesIO(); Image.new("RGB", (2000, 1500), "red").save(buf, "JPEG")
        boundary = "XXBOUND"
        def upload(content):
            body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"a.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
            return self.admin.call(f"/api/admin/products/{pid}/image", raw=body, headers={"Content-Type": "multipart/form-data; boundary=" + boundary})
        name = self.ok(upload(buf.getvalue()))["image"]
        self.assertEqual(Image.open(io.BytesIO(self.ok(Client().get("/uploads/" + name)))).size, (1600, 1200))
        self.err(upload(b"not an image"), 400, "bad_image")
        self.ok(self.admin.post("/api/admin/categories", {**cat, "active": False}))
        self.assertNotIn(pid, [p["id"] for p in Client().get("/api/menu/" + self.tables[0]["token"])[1]["products"]])
        self.ok(self.admin.post("/api/admin/employees", {"login": "ali", "name": "Алӣ", "role": "waiter", "password": "password-ali"}))
        ali = Client("ali", "password-ali")
        self.ok(ali.get("/api/waiter"))
        u = next(x for x in self.admin.get("/api/admin/employees")[1]["users"] if x["login"] == "ali")
        self.ok(self.admin.post("/api/admin/employees", {**u, "password": "password-new"}))
        self.err(ali.get("/api/waiter"), 401, "login_required")
        self.ok(self.admin.post("/api/admin/employees", {**u, "active": False}))
        self.err(Client().post("/api/login", {"login": "ali", "password": "password-new"}), 401, "bad_credentials")
        me = next(x for x in self.admin.get("/api/admin/employees")[1]["users"] if x["login"] == "admin")
        self.err(self.admin.post("/api/admin/employees", {**me, "active": False}), 409, "self_lockout")

    def test_08b_image_url_and_phone(self):
        pid = self.p1["id"]
        for url in ("http://127.0.0.1:8765/cart", "http://192.168.1.1/a.jpg", "file:///etc/passwd", "http://localhost/x.png"):
            self.err(self.admin.post(f"/api/admin/products/{pid}/image-url", {"url": url}), 400, "bad_url")
        self.err(self.waiter.post(f"/api/admin/products/{pid}/image-url", {"url": "https://example.com/a.jpg"}), 403, "forbidden")
        self.ok(self.admin.post("/api/admin/settings", {"name": "Дастархон", "phone": "+992 900 00 00 00"}))
        self.assertEqual(Client().get("/api/info")[1]["phone"], "+992 900 00 00 00")
        self.err(self.admin.post("/api/admin/settings", {"name": "Дастархон", "color": "red;}"}), 400, "bad_input")
        self.ok(self.admin.post("/api/admin/settings", {"name": "Дастархон", "color": "#aa3300"}))
        self.assertEqual(Client().get("/api/info")[1]["color"], "#aa3300")
        self.ok(self.admin.post("/api/admin/settings", {"name": "Дастархон"}))

    def test_08c_delete_and_optional_russian(self):
        cat = self.admin.get("/api/admin/menu")[1]["categories"][0]["id"]
        new = {"category_id": cat, "price": 900, "name_tg": "Санҷиш", "name_ru": ""}
        pid = self.ok(self.admin.post("/api/admin/products", new))["id"]
        o = self.ok(order(self.tables[7]["token"], [{"product_id": pid, "qty": 1}]), 201)
        self.err(self.waiter.post(f"/api/admin/products/{pid}/delete"), 403, "forbidden")
        self.ok(self.admin.post(f"/api/admin/products/{pid}/delete"))
        self.assertNotIn(pid, [p["id"] for p in self.admin.get("/api/admin/menu")[1]["products"]])
        self.assertEqual(Client().get("/api/order/" + o["public_id"])[1]["items"][0]["name_tg"], "Санҷиш")
        self.assertGreater(self.ok(self.admin.post("/api/admin/products", new))["id"], pid)
        self.err(self.admin.post(f"/api/admin/products/{pid}/delete"), 404, "not_found")

    def test_09_load_50_tables_100_orders(self):
        have = {t["number"] for t in self.admin.get("/api/admin/tables")[1]["tables"]}
        for n in range(1, 51):
            if n not in have:
                self.ok(self.admin.post("/api/admin/tables", {"number": n, "seats": 4}))
        tables = self.admin.get("/api/admin/tables")[1]["tables"][:50]
        def one(i):
            start = time.time()
            r = order(tables[i % 50]["token"], [{"product_id": self.p1["id"], "qty": 1}])
            return r[0], r[1].get("number"), time.time() - start
        began = time.time()
        with ThreadPoolExecutor(100) as ex:
            res = list(ex.map(one, range(100)))
        times = sorted(r[2] for r in res)
        t0 = time.time(); self.ok(self.waiter.get("/api/waiter")); t1 = time.time(); self.ok(self.kitchen.get("/api/kitchen"))
        print(f"\n  load: 100 orders in {time.time()-began:.2f}s, p95={times[94]:.2f}s, max={times[-1]:.2f}s; waiter {t1-t0:.2f}s")
        self.assertEqual([r[0] for r in res], [201] * 100)
        self.assertEqual(len({r[1] for r in res}), 100)
        key = uuid.uuid4().hex
        with ThreadPoolExecutor(10) as ex:  # пахши дукарата / ҳамзамон
            dup = list(ex.map(lambda _: order(tables[0]["token"], [{"product_id": self.p1["id"], "qty": 1}], key), range(10)))
        self.assertEqual(len({d[1]["number"] for d in dup}), 1)

    def test_10_backup_restore_and_password(self):
        data = self.ok(self.admin.get("/api/admin/backup"))
        path = os.path.join(DATA, "t.zip")
        with open(path, "wb") as f:
            f.write(data)
        count = lambda: sqlite3.connect(os.path.join(DATA, "dastarkhon.db")).execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        before = count()
        order(self.tables[6]["token"], [{"product_id": self.p1["id"], "qty": 1}])
        self.assertEqual(count(), before + 1)
        subprocess.run([sys.executable, "-m", "app.backup", "restore", path], cwd=ROOT, check=True,
                       env=dict(os.environ, DASTARKHON_DATA=DATA), stdout=subprocess.DEVNULL)
        self.assertEqual(count(), before)
        c = Client("cashier")
        self.err(c.post("/api/password", {"old": "wrong-password", "new": "another-pass-1"}), 403, "bad_credentials")
        self.ok(c.post("/api/password", {"old": PW, "new": "another-pass-1"}))
        Client("cashier", "another-pass-1")
        self.ok(c.post("/api/logout"))
        self.err(c.get("/api/cashier"), 401, "login_required")

if __name__ == "__main__":
    unittest.main(verbosity=2)
