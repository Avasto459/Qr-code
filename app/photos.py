"""Аксҳоро аз папкаи photos/ ба менюи мувофиқ мегузорад. Номи файл = номи хӯрок ё рақами он."""
import hashlib, os, shutil, unicodedata
from PIL import Image, ImageOps
from . import db

FOLDER = os.environ.get("DASTARKHON_PHOTOS", os.path.join(db.ROOT, "photos"))

def key(s):
    return unicodedata.normalize("NFC", s).strip().casefold()  # macOS номҳоро NFD менависад

def default_art():
    """Ба хӯроки бе акс расми тайёрро мегузорад. Акси худӣ бартарӣ дорад."""
    art = os.path.join(db.ROOT, "app", "art")
    files = {key(f[:-5]): os.path.join(art, f) for f in os.listdir(art) if f.endswith(".webp")}
    with db.tx() as c:
        rows = c.execute("""SELECT p.id,p.image,t.name FROM products p
                JOIN product_translations t ON t.product_id=p.id AND t.lang='tg'""").fetchall()
        for r in rows:
            # Аксҳои шахсии дуруст нигоҳ дошта мешаванд; танҳо акси холӣ ё гумшуда таъмир мешавад.
            current = os.path.join(db.UPLOADS, os.path.basename(r["image"] or ""))
            if r["image"] and not r["image"].startswith("art-") and os.path.isfile(current):
                continue
            source = files.get(key(r["name"]))
            if source:
                name = f"art-{r['id']}.webp"
                shutil.copyfile(source, os.path.join(db.UPLOADS, name))
                c.execute("UPDATE products SET image=? WHERE id=?", (name, r["id"]))

def import_photos():
    os.makedirs(FOLDER, exist_ok=True)
    with db.read() as c:
        rows = c.execute("SELECT product_id,name FROM product_translations ORDER BY product_id,lang DESC").fetchall()
    ids = {}
    for r in rows:
        ids[key(r["name"])] = r["product_id"]
        ids[str(r["product_id"])] = r["product_id"]
    with open(os.path.join(FOLDER, "ROYXAT.txt"), "w", encoding="utf-8") as f:
        f.write("Аксро бо яке аз ин номҳо дар ҳамин папка гузоред (масалан: Оши палав.jpg), баъд серверро аз нав оғоз кунед.\n\n")
        f.writelines(f"{r['product_id']:>3}  {r['name']}\n" for r in rows if r["name"])
    done = 0
    for filename in sorted(os.listdir(FOLDER)):
        stem, ext = os.path.splitext(filename)
        if ext.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        pid = ids.get(key(stem))
        if not pid:
            print("  Акс бе хӯрок:", filename)
            continue
        try:
            path = os.path.join(FOLDER, filename)
            with open(path, "rb") as f:
                name = f"p{pid}-{hashlib.sha256(f.read()).hexdigest()[:20]}.webp"
            if os.path.exists(os.path.join(db.UPLOADS, name)):
                continue
            img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            img.thumbnail((1600, 1600))
            img.save(os.path.join(db.UPLOADS, name), "WEBP", quality=82)
        except Exception as e:
            print("  Акс хонда нашуд:", filename, e)
            continue
        with db.tx() as c:
            c.execute("UPDATE products SET image=? WHERE id=?", (name, pid))
        done += 1
    return done
