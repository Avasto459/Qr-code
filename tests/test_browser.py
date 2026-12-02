"""Санҷиши интерфейс бо Playwright:  python tests/test_browser.py <папка барои скриншотҳо>"""
import os, sys, io, shutil
sys.path.insert(0, os.path.dirname(__file__))
import test_system as s
from playwright.sync_api import sync_playwright, expect

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
server = s.start()
errors = []
try:
    admin = s.Client("admin")
    table = admin.get("/api/admin/tables")[1]["tables"][2]
    png = admin.get(f"/api/admin/tables/{table['id']}/qr.png")[1]
    try:
        import cv2, numpy as np
        decoded = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(np.frombuffer(png, np.uint8), 1))[0]
        assert decoded == table["url"], (decoded, table["url"])
        print("QR decoded OK")
    except ImportError:
        print("cv2 нест: QR санҷида нашуд")
    open(os.path.join(OUT, "qr-sample.png"), "wb").write(png)
    with sync_playwright() as p:
        b = p.chromium.launch()
        def new(w, h, scale=1):
            page = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale).new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: m.type == "error" and "401" not in m.text and errors.append(m.text))
            return page
        def shot(page, name):
            page.wait_for_timeout(250)
            page.screenshot(path=os.path.join(OUT, name + ".png"))
        def staff(role, w=1280, h=800):
            page = new(w, h)
            page.goto(s.BASE + "/" + role)
            page.fill("input[name=login]", role); page.fill("input[name=password]", s.PW)
            page.click("button[type=submit]")
            page.wait_for_selector("header button >> nth=2")
            return page
        kitchen, waiter, cashier, boss = staff("kitchen"), staff("waiter"), staff("cashier"), staff("admin")

        guest = new(390, 844, 2)
        local = s.BASE + "/menu/" + table["token"]
        guest.goto(local)
        expect(guest.locator(".cat")).to_have_count(9)
        shot(guest, "1-menu-categories")
        guest.get_by_role("button", name="Хӯрокҳои дуюм").click()
        guest.locator(".add").first.click(); guest.locator(".add").first.click()
        shot(guest, "2-menu-dishes")
        guest.locator(".tocart").click()
        guest.locator("textarea").fill("Бе қаланфур")
        shot(guest, "3-cart")
        guest.locator(".send").dblclick()
        guest.wait_for_url("**/order/*")
        expect(guest.locator(".steps")).to_be_visible()

        kitchen.locator("[data-col=new] .ticket").wait_for(timeout=8000)
        assert kitchen.locator(".ticket").count() == 1, "double click made 2 orders"
        shot(kitchen, "4-kitchen")
        for cls in ("accepted", "preparing", "ready"):
            kitchen.locator("button." + cls).click()
            kitchen.wait_for_timeout(400)
        expect(guest.locator(".badge.s-ready")).to_be_visible(timeout=8000)

        waiter.locator("[data-table='3'].t-ready").click(timeout=8000)
        shot(waiter, "5-waiter")
        waiter.locator("button.served").click()
        waiter.locator("button.askbill").click()
        expect(waiter.locator("[data-table='3'].t-bill")).to_be_visible(timeout=8000)
        waiter.locator("button.neworder").click()
        expect(waiter.locator("#modal .pick").first).to_be_visible()
        waiter.locator("#modal .pick .face").first.click()
        expect(waiter.locator("#modal .bubble")).to_have_text("1")
        waiter.locator("#modal button[aria-label]").first.click()

        card = cashier.locator("[data-bill='3']")
        card.locator("input.received").fill("100", timeout=8000)
        expect(card.locator(".change")).to_contain_text("35")
        cashier.wait_for_timeout(3000)  # навсозӣ набояд воридро пок кунад
        assert card.locator("input.received").input_value() == "100"
        shot(cashier, "6-cashier")
        card.locator("button.pay").click()
        cashier.locator("button.yes").click()
        expect(guest.locator(".badge.s-paid")).to_be_visible(timeout=8000)
        cashier.evaluate("window.print=()=>{window.printed=true}")
        cashier.get_by_role("button", name="Чопи чек").first.click()
        assert cashier.evaluate("window.printed") and "65" in cashier.locator("#receipt").inner_text()

        boss.reload()
        expect(boss.locator(".stat")).to_have_count(9)
        shot(boss, "7-admin")
        for sec in ("orders", "menu", "tables", "employees", "reports", "settings"):
            boss.click(f"[data-section={sec}]")
            boss.wait_for_timeout(500)
            assert boss.locator("main").inner_text().strip(), sec
            shot(boss, "8-" + sec)
        boss.click("[data-section=menu]"); boss.locator(".addproduct").click()
        for name, value in [("name_tg", "Самбӯса"), ("name_ru", "Самбуса"), ("price", "7.5")]:
            boss.fill(f"#modal [name={name}]", value)
        boss.locator("#modal button[type=submit]").click()
        expect(boss.locator(".pcard", has_text="Самбӯса")).to_be_visible()
        boss.locator(".pcard", has_text="Самбӯса").locator("button.photo").click()
        import io as _io
        from PIL import Image as _I
        big = _io.BytesIO(); _I.effect_noise((4000, 3000), 90).convert("RGB").save(big, "JPEG", quality=95)
        boss.set_input_files("#modal input[name=photo]", files=[{"name": "a.jpg", "mimeType": "image/jpeg", "buffer": big.getvalue()}])
        expect(boss.locator(".pcard", has_text="Самбӯса").locator("img")).to_be_visible(timeout=10000)
        card = boss.locator(".pcard", has_text="Самбӯса")
        card.locator("button.remove").click(); boss.locator("button.yesdel").click()
        expect(boss.locator(".pcard", has_text="Самбӯса")).to_have_count(0)
        boss.click("[data-section=orders]"); boss.get_by_role("button", name="Тафсилот").first.click()
        expect(boss.locator("#modal table")).to_be_visible()

        guest.goto(local); guest.click("[data-lang=ru]")
        expect(guest.get_by_role("button", name="Вторые блюда")).to_be_visible()
        guest.context.set_offline(True)
        expect(guest.locator("#offline")).to_be_visible()
        guest.context.set_offline(False)

        wide = []
        for page in (guest, kitchen, waiter, cashier, boss):
            page.set_viewport_size({"width": 360, "height": 740}); page.wait_for_timeout(200)
            wide.append(page.evaluate("document.documentElement.scrollWidth"))
        print("mobile widths:", wide)
        assert max(wide) <= 360
        b.close()
    assert not errors, errors
    print("BROWSER TESTS OK")
finally:
    if errors: print(errors)
    server.terminate(); server.wait(); shutil.rmtree(s.DATA)
