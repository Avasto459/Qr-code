"""Нусхаи эҳтиётӣ: zip-и база + расмҳо. Барқарорсозӣ:  python -m app.backup restore <файл.zip>"""
import os, sqlite3, sys, tempfile, threading, time, zipfile, glob, shutil
from datetime import datetime
from . import db

def make_backup(keep=30):
    folder = os.path.join(db.DATA, "backups")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"backup-{datetime.now(db.TZ):%Y%m%d-%H%M%S-%f}.zip")
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "dastarkhon.db")
        src, dst = sqlite3.connect(db.DB_PATH), sqlite3.connect(copy)
        src.backup(dst)
        src.close(); dst.close()
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copy, "dastarkhon.db")
            for f in glob.glob(os.path.join(db.UPLOADS, "*.webp")):
                z.write(f, "uploads/" + os.path.basename(f))
    for old in sorted(glob.glob(os.path.join(folder, "backup-*.zip")))[:-keep]:
        os.remove(old)
    return path

def restore(path):
    """Серверро аввал қатъ кунед."""
    with zipfile.ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        z.extract("dastarkhon.db", tmp)
        new = os.path.join(tmp, "dastarkhon.db")
        c = sqlite3.connect(new)
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "backup вайрон аст"
        c.close()
        os.makedirs(db.UPLOADS, exist_ok=True)
        src, dst = sqlite3.connect(new), sqlite3.connect(db.DB_PATH)
        src.backup(dst)
        src.close(); dst.close()
        for n in z.namelist():
            if n.startswith("uploads/") and os.path.basename(n):
                with z.open(n) as s, open(os.path.join(db.UPLOADS, os.path.basename(n)), "wb") as d:
                    shutil.copyfileobj(s, d)

def start_daily():
    def loop():
        while True:
            try:
                make_backup()
            except Exception as e:
                print("backup error:", e)
            time.sleep(24 * 3600)
    threading.Thread(target=loop, daemon=True).start()

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "restore":
        restore(sys.argv[2]); print("Барқарор шуд.")
    else:
        print(make_backup())
