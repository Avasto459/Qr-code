from . import db
from .core import app
from . import orders, admin  # noqa: F401  (routes)

PAGE = """<!doctype html><html lang="tg"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#123d2e">
<title>Дастархон</title><link rel="stylesheet" href="/static/app.css"></head>
<body data-page="{page}"><div id="app"></div><script src="/static/app.js"></script></body></html>"""

def page(name):
    return PAGE.format(page=name)

app.add_url_rule("/", "home", lambda: page("home"))
app.add_url_rule("/menu/<token>", "menu", lambda token: page("menu"))
app.add_url_rule("/menu/<token>/product/<int:pid>", "product", lambda token, pid: page("menu"))
app.add_url_rule("/cart", "cart", lambda: page("cart"))
app.add_url_rule("/order/<pid>", "order", lambda pid: page("order"))
for n in ("kitchen", "waiter", "cashier"):
    app.add_url_rule(f"/{n}", "page_" + n, (lambda n: lambda: page(n))(n))
app.add_url_rule("/admin", "admin", lambda: page("admin"))
app.add_url_rule("/admin/<section>", "admin_s", lambda section: page("admin"))

db.init()
