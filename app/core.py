"""Flask app, сессия, нақшҳо, CSRF, маҳдудияти дархостҳо."""
import hashlib, secrets, time, threading, os
from collections import defaultdict, deque
from datetime import datetime, timezone, timedelta
from functools import wraps
from urllib.parse import urlsplit
from flask import Flask, request, jsonify, g
from itsdangerous import URLSafeSerializer, BadSignature
from werkzeug.exceptions import HTTPException
from . import db

app = Flask(__name__, static_folder="../static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
COOKIE = "dk_session"
SESSION_SECRET = os.environ.get("DASTARKHON_SESSION_SECRET", "dastarkhon-vercel-stable-session-secret")
session_serializer = URLSafeSerializer(SESSION_SECRET, salt="dastarkhon-session")

class Err(Exception):
    def __init__(self, code, status=400):
        self.code, self.status = code, status

@app.errorhandler(Err)
def on_err(e):
    return jsonify(error=e.code), e.status

@app.errorhandler(Exception)
def on_any(e):
    if isinstance(e, HTTPException):
        return jsonify(error="http_%d" % e.code), e.code
    app.logger.exception("unhandled")
    return jsonify(error="server"), 500

_hits, _lock = defaultdict(deque), threading.Lock()
def limit(key, n, seconds):
    with _lock:
        q, t = _hits[key], time.monotonic()
        while q and q[0] < t - seconds:
            q.popleft()
        if len(q) >= n:
            raise Err("rate_limit", 429)
        q.append(t)

@app.before_request
def guard():
    limit("ip:" + (request.remote_addr or ""), 3000, 60)
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).netloc != request.host:
            raise Err("bad_origin", 403)

@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["X-Frame-Options"] = "DENY"
    r.headers["Referrer-Policy"] = "same-origin"
    r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'"
    if request.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    return r

def th(token):
    return hashlib.sha256(token.encode()).hexdigest()

def current_user():
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    try:
        payload = session_serializer.loads(token)
    except BadSignature:
        return None
    if not isinstance(payload, dict) or payload.get("expires", "") <= db.now():
        return None
    with db.read() as c:
        u = c.execute("""SELECT u.id,u.login,u.name,r.name role FROM users u
            JOIN roles r ON r.id=u.role_id WHERE u.id=? AND u.active=1""", (payload.get("user_id"),)).fetchone()
    if not u:
        return None
    return {
        "id": u["id"],
        "login": u["login"],
        "name": u["name"],
        "role": u["role"],
        "csrf": payload["csrf"],
    }

def roles(*allowed):
    """Санҷиши ҳуқуқ дар сервер. admin ҳамеша иҷозат дорад."""
    def deco(fn):
        @wraps(fn)
        def inner(*a, **k):
            u = current_user()
            if not u:
                raise Err("login_required", 401)
            if u["role"] != "admin" and u["role"] not in allowed:
                raise Err("forbidden", 403)
            if request.method not in ("GET", "HEAD") and not secrets.compare_digest(request.headers.get("X-CSRF-Token", "").encode(), u["csrf"].encode()):
                raise Err("csrf", 403)
            g.user = u
            return fn(*a, **k)
        return inner
    return deco

def start_session(u):
    csrf = secrets.token_urlsafe(24)
    exp = (datetime.now(timezone.utc) + timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db.tx() as c:
        c.execute("DELETE FROM sessions WHERE expires<?", (db.now(),))
        db.audit(c, u["id"], "login")
    signed = session_serializer.dumps({"user_id": u["id"], "csrf": csrf, "expires": exp})
    r = jsonify(role=u["role"], name=u["name"], csrf=csrf)
    r.set_cookie(COOKIE, signed, httponly=True, samesite="Lax", secure=request.is_secure, max_age=14 * 3600)
    return r

def body():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise Err("bad_json")
    return d

def text(v, maxlen=200, required=False):
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise Err("bad_input")
    v = v.strip()
    if len(v) > maxlen or (required and not v):
        raise Err("bad_input")
    return v

def integer(v, lo=0, hi=10**9):
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Err("bad_input")
    return v

def settings(c):
    return {r["key"]: r["value"] for r in c.execute("SELECT * FROM restaurant_settings")}

@app.post("/api/login")
def login():
    d = body()
    name, pw = text(d.get("login"), 40, True).lower(), text(d.get("password"), 100, True)
    limit(f"login:{request.remote_addr}:{name}", 8, 300)
    with db.read() as c:
        u = c.execute("SELECT u.*,r.name role FROM users u JOIN roles r ON r.id=u.role_id WHERE login=?", (name,)).fetchone()
    if not u or not u["active"] or not db.check_password(pw, u["password_hash"]):
        raise Err("bad_credentials", 401)
    expected = text(d.get("expected_role"), 20)
    if expected and expected != u["role"]:
        raise Err("role_mismatch", 403)
    return start_session(u)

@app.get("/api/me")
def me():
    u = current_user()
    if not u:
        raise Err("login_required", 401)
    return jsonify(role=u["role"], name=u["name"], csrf=u["csrf"])

@app.post("/api/logout")
@roles("admin", "kitchen", "waiter", "cashier")
def logout():
    with db.tx() as c:
        c.execute("DELETE FROM sessions WHERE token_hash=?", (th(request.cookies.get(COOKIE, "")),))
    r = jsonify(ok=True)
    r.delete_cookie(COOKIE)
    return r

@app.post("/api/password")
@roles("admin", "kitchen", "waiter", "cashier")
def change_password():
    d = body()
    old, new = text(d.get("old"), 100, True), text(d.get("new"), 100, True)
    if len(new) < 8:
        raise Err("weak_password")
    limit(f"pw:{g.user['id']}", 8, 300)
    with db.tx() as c:
        row = c.execute("SELECT password_hash FROM users WHERE id=?", (g.user["id"],)).fetchone()
        if not db.check_password(old, row[0]):
            raise Err("bad_credentials", 403)
        c.execute("UPDATE users SET password_hash=? WHERE id=?", (db.hash_password(new), g.user["id"]))
        c.execute("DELETE FROM sessions WHERE user_id=? AND token_hash<>?", (g.user["id"], th(request.cookies[COOKIE])))
        db.audit(c, g.user["id"], "password_change")
    return jsonify(ok=True)
