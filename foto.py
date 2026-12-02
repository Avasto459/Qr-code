"""Аксҳои литсензияи озодро аз Wikipedia / Wikimedia Commons мегирад ва ФАВРАН ба меню мегузорад.
    .venv/bin/python foto.py"""
import html, json, os, re, shutil, ssl, subprocess, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.environ.get("DASTARKHON_PHOTOS", os.path.join(ROOT, "photos"))
COMMONS = "https://commons.wikimedia.org/w/api.php"
AGENT = "Dastarkhon-menu/1.1 (restaurant menu photo helper)"

# хӯрок: (мақолаҳои Wikipedia, калимаҳои ҷустуҷӯ дар Commons)
DISHES = {
 "Тухмбирён": (["en:Fried egg"], ["fried eggs pan", "fried eggs"]),
 "Ширбиринҷ": (["en:Rice pudding"], ["rice porridge butter"]),
 "Шакароб": ([], ["achichuk salad", "tomato onion salad"]),
 "Салати юнонӣ": (["en:Greek salad"], ["greek salad"]),
 "Шӯрбо": (["en:Shorba", "ru:Шурпа"], ["shurpa", "shorpa soup"]),
 "Угро": ([], ["ugro soup", "noodle soup beans"]),
 "Оши палав": (["ru:Узбекский плов", "en:Pilaf"], ["uzbek plov"]),
 "Қурутоб": (["en:Qurutob"], ["qurutob", "kurutob"]),
 "Мантӯ": (["en:Manti (food)"], ["manti dumplings"]),
 "Кабоби гӯсфанд": (["en:Shashlik"], ["lamb shashlik"]),
 "Кабоби мурғ": ([], ["chicken shashlik", "chicken kebab skewers"]),
 "Пиццаи Маргарита": (["en:Pizza Margherita"], ["pizza margherita"]),
 "Пицца бо занбӯруғ": ([], ["mushroom pizza", "pizza funghi"]),
 "Бургери классикӣ": (["en:Cheeseburger"], ["cheeseburger"]),
 "Чойи кабуд": (["en:Green tea"], ["green tea cup"]),
 "Чойи сиёҳ бо лимӯ": (["en:Lemon tea"], ["tea with lemon"]),
 "Компот": (["en:Kompot"], ["kompot"]),
 "Чак-чак": (["en:Chak-chak"], ["chak-chak"]),
 "Яхмос": (["en:Ice cream"], ["ice cream scoops"]),
}

def fetch(url):
    """Агар Python сертификатро наёбад, curl-и macOS истифода мешавад (санҷиши сертификат фаъол мемонад)."""
    error = None
    for attempt in range(3):
        try:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except ImportError:
                ctx = ssl.create_default_context()
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=40, context=ctx) as r:
                return r.read()
        except OSError as e:
            error = e
        if shutil.which("curl"):
            done = subprocess.run(["curl", "-fsSL", "--max-time", "60", "-A", AGENT, url], capture_output=True)
            if done.returncode == 0:
                return done.stdout
        time.sleep(3 * (attempt + 1))
    raise error

def query(api, **params):
    params.update(action="query", format="json")
    return list(json.loads(fetch(api + "?" + urllib.parse.urlencode(params))).get("query", {}).get("pages", {}).values())

def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

def usable(page, minimum=800):
    """Танҳо JPEG-и калон бо литсензияи озод."""
    i = (page.get("imageinfo") or [{}])[0]
    meta = i.get("extmetadata", {})
    lic = clean(meta.get("LicenseShortName", {}).get("value"))
    if not re.match(r"(?i)^(cc0|public domain|cc by( |-sa )\d)", lic) or i.get("mime") != "image/jpeg" or i.get("width", 0) < minimum:
        return None
    return {"url": i.get("thumburl") or i["url"], "page": i.get("descriptionurl", ""), "license": lic,
            "author": clean(meta.get("Artist", {}).get("value")) or "?"}

INFO = dict(prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=1280)

def find(articles, searches):
    for article in articles:  # акси асосии мақола одатан дақиқтарин аст
        lang, title = article.split(":", 1)
        for p in query(f"https://{lang}.wikipedia.org/w/api.php", titles=title, redirects=1, prop="pageimages", piprop="name"):
            if p.get("pageimage"):
                for f in query(COMMONS, titles="File:" + p["pageimage"], **INFO):
                    if usable(f):
                        return usable(f)
    for words in searches:
        pages = query(COMMONS, generator="search", gsrsearch=words + " filetype:bitmap", gsrnamespace=6, gsrlimit=20, **INFO)
        for p in sorted(pages, key=lambda p: p.get("index", 999)):
            if usable(p, 1200):
                return usable(p, 1200)
    return None

def main():
    print("Аксҳо боргирӣ мешаванд...", flush=True)
    from app import db
    from app.photos import import_photos, key
    if not os.path.exists(db.DB_PATH):
        raise SystemExit("Аввал серверро як бор оғоз кунед: sh start.sh")
    os.makedirs(FOLDER, exist_ok=True)
    with db.read() as c:  # танҳо хӯрокҳое, ки акси ҳақиқӣ надоранд
        need = {key(r["name"]) for r in c.execute("""SELECT t.name FROM products p JOIN product_translations t
                ON t.product_id=p.id AND t.lang='tg' WHERE p.image='' OR p.image LIKE 'art-%'""")}
    missing = []
    for name, (articles, searches) in DISHES.items():
        if key(name) not in need:
            continue
        path = os.path.join(FOLDER, name + ".jpg")
        if os.path.exists(path):
            continue
        try:
            found = find(articles, searches)
            if not found:
                missing.append(name); print("ёфт нашуд ", name); continue
            data = fetch(found["url"])
            if data[:3] != b"\xff\xd8\xff":
                raise ValueError("ин акс нест")
            with open(path, "wb") as f:
                f.write(data)
            with open(os.path.join(FOLDER, "MANBA.txt"), "a", encoding="utf-8") as f:
                f.write(f"{name}: {found['author']} | {found['license']} | {found['page']}\n")
            print("боргирӣ  ", name, flush=True)
            import_photos()  # ҳар акс фавран дар меню пайдо мешавад
        except Exception as e:
            missing.append(name); print("хато      ", name, "-", e)
        time.sleep(1)
    import_photos()
    print("\nБоргирии аксҳо тамом шуд. Саҳифаро нав кунед.")
    if missing:
        print("Бе акс монд:", ", ".join(missing), "\nҲамин фармонро баъдтар такрор кунед ё аз админ гузоред.")

if __name__ == "__main__":
    main()
