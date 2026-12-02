"""Расмҳои хӯрок (SVG -> WebP). Расми худӣ аст, акс нест.  python tools/draw_dishes.py"""
import io, math, os, random
from PIL import Image
from playwright.sync_api import sync_playwright

R = random.Random(7)
def rnd(a, b): return R.uniform(a, b)
def inside(rx, ry, cx=400, cy=300):
    a, d = rnd(0, 6.283), math.sqrt(R.random())
    return cx + math.cos(a) * d * rx, cy + math.sin(a) * d * ry
def el(cx, cy, rx, ry, fill, rot=0, extra=""):
    return f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" transform="rotate({rot:.0f} {cx:.1f} {cy:.1f})" {extra}/>'
def piece(cx, cy, w, h, fill, rot=None, r=.3):
    rot = rnd(0, 180) if rot is None else rot
    s = f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({rot:.0f})" filter="url(#sh)">'
    s += f'<rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" rx="{min(w,h)*r}" fill="{fill}"/>'
    return s + f'<rect x="{-w/2+3}" y="{-h/2+3}" width="{w*.55}" height="{h*.3}" rx="{h*.15}" fill="#fff" opacity=".18"/></g>'
def many(n, rx, ry, fn, cx=400, cy=300):
    return "".join(fn(*inside(rx, ry, cx, cy)) for _ in range(n))
def herbs(n, rx, ry, cx=400, cy=300, color=("#2f7d32", "#4c9a2a", "#6ab04c")):
    return many(n, rx, ry, lambda x, y: el(x, y, rnd(4, 9), rnd(2, 4), R.choice(color), rnd(0, 180)), cx, cy)
def tomato(x, y, r=28): return el(x, y, r, r, "url(#tom)", 0, 'filter="url(#sh)"') + el(x, y, r*.62, r*.62, "#f2705a") + "".join(el(x+math.cos(a)*r*.34, y+math.sin(a)*r*.34, 4, 2.5, "#ffe0a3", math.degrees(a)) for a in (0, 1.6, 3.2, 4.7))
def cucumber(x, y, r=26): return el(x, y, r, r, "#3f8f3a", 0, 'filter="url(#sh)"') + el(x, y, r*.82, r*.82, "#d9efb4") + el(x, y, r*.4, r*.4, "#c3e08f")
def ring(x, y, r=24, c="#e7d6ee"): return f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="none" stroke="{c}" stroke-width="5" filter="url(#sh)"/>'
def plate(rx=290, ry=262, inner="#fdfbf6"):
    return (el(400, 312, rx, ry, "#000", 0, 'opacity=".38" filter="url(#blur)"') + el(400, 298, rx, ry, "url(#plate)")
            + el(400, 298, rx*.8, ry*.8, "#e9e3d6") + el(400, 301, rx*.78, ry*.775, inner))
def bowl(liquid, rim="#1f4f8f"):
    return (plate(285, 262) + el(400, 298, 232, 214, rim, 0, 'filter="url(#sh)"') + el(400, 298, 214, 197, "#fbf7ee")
            + el(400, 300, 196, 180, liquid) + el(345, 235, 80, 35, "#fff", -25, 'opacity=".16"'))
def steam(x=400): return "".join(f'<path d="M{x+d} 150 q-30 -40 0 -75 t0 -70" stroke="#fff" stroke-width="14" fill="none" stroke-linecap="round" opacity=".16" filter="url(#blur2)"/>' for d in (-60, 10, 75))

def eggs():
    s = el(400, 316, 262, 245, "#000", 0, 'opacity=".4" filter="url(#blur)"') + '<rect x="610" y="275" width="170" height="46" rx="23" fill="#222"/>' + el(400, 300, 255, 238, "#2b2b2d") + el(400, 300, 228, 212, "#47464a")
    for x, y in ((335, 245), (470, 290), (355, 380)):
        s += el(x, y, 92, 80, "#fffaf0", rnd(0, 180), 'filter="url(#sh)"') + el(x+rnd(-12, 12), y+rnd(-10, 10), 34, 33, "url(#yolk)")
    s += many(9, 185, 170, lambda x, y: piece(x, y, 36, 28, "#d8432f"))
    return s + herbs(80, 190, 175)
def porridge():
    return bowl("#f6ecd2", "#a5442f") + many(420, 180, 165, lambda x, y: el(x, y, 7, 4, R.choice(["#fff8e6", "#efe2bd", "#fdf3da"]), rnd(0, 180))) + el(405, 295, 58, 46, "url(#yolk)", 15, 'opacity=".9" filter="url(#sh)"') + el(390, 282, 20, 10, "#fff", -20, 'opacity=".5"')
def shakarob():
    s = bowl("#f3e3cf", "#12604a") + many(26, 160, 145, lambda x, y: tomato(x, y, rnd(24, 36)))
    return s + many(18, 160, 145, ring) + herbs(130, 175, 160)
def greek():
    s = bowl("#e6efd2", "#274b7a") + many(40, 165, 150, lambda x, y: el(x, y, rnd(28, 50), rnd(18, 30), R.choice(["#79b94a", "#5aa13a", "#9bcf63"]), rnd(0, 180), 'filter="url(#sh)"'))
    s += many(8, 145, 130, tomato) + many(7, 145, 130, cucumber) + many(11, 150, 135, lambda x, y: piece(x, y, 42, 40, "#fbf6e8", r=.12))
    return s + many(10, 150, 135, lambda x, y: el(x, y, 17, 14, "#2c1b2e", rnd(0, 180), 'filter="url(#sh)"') + el(x, y, 5, 4, "#7a5a6a")) + many(6, 130, 115, ring)
def shurbo():
    s = bowl("url(#broth)") + many(5, 125, 110, lambda x, y: piece(x, y, rnd(70, 95), rnd(55, 70), "#8a4b2d", r=.4))
    s += many(5, 135, 120, lambda x, y: piece(x, y, 62, 52, "#f2cf6b", r=.45)) + many(9, 150, 135, lambda x, y: piece(x, y, 38, 30, "#ee7c25", r=.4))
    s += many(18, 160, 145, lambda x, y: el(x, y, 11, 10, "#e6c27a", 0, 'filter="url(#sh)"'))
    return s + herbs(120, 175, 160) + steam()
def ugro():
    s = bowl("#e9c783", "#7a2f2a")
    s += many(110, 160, 145, lambda x, y: f'<path d="M{x:.0f} {y:.0f} q{rnd(-45,45):.0f} {rnd(-45,45):.0f} {rnd(-55,55):.0f} {rnd(-30,30):.0f}" stroke="{R.choice(["#fbe7ad","#f6d98c","#fff0c4"])}" stroke-width="9" fill="none" stroke-linecap="round"/>')
    s += many(16, 140, 125, lambda x, y: el(x, y, 15, 10, "#8f2f27", rnd(0, 180), 'filter="url(#sh)"'))
    return s + el(425, 275, 72, 58, "#fffdf6", 20, 'filter="url(#sh)"') + herbs(90, 150, 135) + steam()
def plov():
    s = plate() + el(400, 305, 200, 172, "url(#rice)", 0, 'filter="url(#sh)"')
    s += many(750, 192, 165, lambda x, y: el(x, y, 9, 3.4, R.choice(["#f6c254", "#eaa93b", "#ffd878", "#d99130"]), rnd(0, 180)), cy=305)
    s += many(60, 160, 135, lambda x, y: piece(x, y, rnd(30, 55), 9, "#ee7a1f"))
    s += many(22, 160, 135, lambda x, y: el(x, y, 11, 10, "#e8c47e", 0, 'filter="url(#sh)"'))
    s += many(9, 105, 85, lambda x, y: piece(x, y, rnd(55, 80), rnd(45, 60), R.choice(["#7b3f22", "#8e4a27", "#6c351d"]), r=.35), cy=285)
    return s + el(400, 285, 36, 32, "#f1e2c4", 0, 'filter="url(#sh)"') + el(400, 285, 20, 18, "#d9bd8f") + herbs(40, 150, 120) + steam()
def qurutob():
    s = plate(300, 268) + el(400, 300, 215, 196, "#e8d4a8")
    s += many(45, 180, 160, lambda x, y: piece(x, y, rnd(50, 75), rnd(38, 55), R.choice(["#e2b56b", "#d49d50", "#edca85"]), r=.2))
    s += many(28, 170, 150, lambda x, y: el(x, y, rnd(25, 48), rnd(15, 26), "#fffcf2", rnd(0, 180), 'opacity=".82"'))
    return s + many(8, 150, 130, tomato) + many(7, 150, 130, cucumber) + many(14, 160, 140, ring) + herbs(220, 180, 160)
def manty():
    s = plate()
    for x, y in ((310, 235), (465, 220), (275, 365), (505, 350), (390, 315)):
        s += el(x, y+10, 76, 66, "url(#dough)", 0, 'filter="url(#sh)"')
        for i in range(9):
            a = i * 6.283 / 9
            s += f'<path d="M{x+math.cos(a)*62:.0f} {y+8+math.sin(a)*52:.0f} Q{x+math.cos(a+.5)*30:.0f} {y+math.sin(a+.5)*26:.0f} {x} {y-4}" stroke="#c9a56b" stroke-width="4" fill="none" stroke-linecap="round"/>'
        s += el(x, y-4, 13, 11, "#e9cf9c")
    return s + herbs(60, 190, 160) + steam()
def skewers(meat, dark):
    def f():
        s = plate(320, 255) + el(400, 360, 190, 80, "#f1dcb0", -8, 'filter="url(#sh)"')
        for k, dy in enumerate((-75, 10, 95)):
            s += f'<g transform="rotate({-14} 400 {300+dy})"><rect x="105" y="{296+dy}" width="610" height="9" rx="4" fill="#b9bcc2"/>'
            for i in range(6):
                x = 235 + i * 70
                s += piece(x, 300+dy, 66, 62, R.choice(meat), rnd(-12, 12), .32) + f'<path d="M{x-22} {282+dy} l30 36 M{x} {278+dy} l22 28" stroke="{dark}" stroke-width="6" stroke-linecap="round" opacity=".75"/>'
            s += '</g>'
        return s + many(10, 70, 50, lambda x, y: ring(x, y, 22), 560, 395) + herbs(70, 200, 150)
    return f
def pizza(mushroom):
    def f():
        s = el(400, 318, 262, 245, "#000", 0, 'opacity=".4" filter="url(#blur)"') + el(400, 300, 262, 246, "#8a5a32") + el(400, 296, 238, 224, "url(#crust)", 0, 'filter="url(#sh)"') + el(400, 296, 205, 193, "#c93a24") + el(400, 296, 198, 186, "#f6d27a")
        s += many(60, 180, 168, lambda x, y: el(x, y, rnd(10, 30), rnd(8, 22), R.choice(["#fbe3a0", "#e9b44f", "#fff0c2"]), rnd(0, 180)), cy=296)
        if mushroom:
            s += many(22, 165, 155, lambda x, y: f'<g transform="translate({x:.0f} {y:.0f}) rotate({rnd(0,360):.0f})" filter="url(#sh)"><path d="M-26 0 a26 22 0 0 1 52 0 q-14 8 -17 0 v22 h-18 v-22 q-3 8 -17 0z" fill="#d8b98f" stroke="#8d6a47" stroke-width="3"/></g>')
        else:
            s += many(12, 160, 150, lambda x, y: el(x, y, 33, 30, "url(#tom)", 0, 'filter="url(#sh)"') + el(x, y, 17, 15, "#ef6a4f"))
            s += many(13, 165, 155, lambda x, y: el(x, y, 25, 13, "#2f7d32", rnd(0, 180), 'filter="url(#sh)"') + el(x, y, 20, 1.5, "#8fce6a", 0))
        s += "".join(f'<path d="M400 296 L{400+math.cos(a)*236:.0f} {296+math.sin(a)*222:.0f}" stroke="#a96b2c" stroke-width="3" opacity=".6"/>' for a in [i*1.047+.3 for i in range(6)])
        return s + herbs(35, 170, 160)
    return f
def burger():
    s = el(400, 505, 290, 45, "#000", 0, 'opacity=".5" filter="url(#blur)"') + '<rect x="110" y="478" width="580" height="34" rx="17" fill="#8a5a32"/>'
    s += '<path d="M190 418 h420 q10 65 -70 68 h-280 q-80 -3 -70 -68z" fill="url(#bun)" filter="url(#sh)"/>'
    s += '<path d="M175 398 ' + "q22 38 45 3 " * 10 + 'v-30 h-450z" fill="#68ad3f" filter="url(#sh)"/>'
    s += '<rect x="185" y="338" width="430" height="64" rx="30" fill="#5c2f1b" filter="url(#sh)"/>' + many(130, 200, 24, lambda x, y: el(x, y, 6, 4, R.choice(["#7c4527", "#3f1f12"])), 400, 370)
    s += '<path d="M190 325 h420 l6 22 -60 6 -22 42 -26 -40 -170 0 -20 30 -26 -32 -108 -4z" fill="#ffc21f" filter="url(#sh)"/>'
    s += "".join(f'<rect x="{x}" y="298" width="125" height="30" rx="14" fill="url(#tom)" filter="url(#sh)"/>' for x in (200, 335, 470))
    s += '<path d="M180 298 C185 130 300 105 400 105 S615 130 620 298 q-220 22 -440 0z" fill="url(#bun)" filter="url(#sh)"/>' + el(330, 160, 80, 28, "#fff", -20, 'opacity=".22"')
    return s + many(42, 175, 70, lambda x, y: el(x, y, 9, 5, "#fff1cb", rnd(-40, 40)), 400, 195)
def teapot(tea, lemon=False):
    def f():
        s = el(400, 480, 270, 55, "#000", 0, 'opacity=".45" filter="url(#blur)"')
        s += '<path d="M250 305 C150 300 160 200 95 185 l18 -28 C210 170 190 255 280 245z" fill="url(#china)"/><path d="M500 235 C640 200 640 395 500 385 l5 -32 C585 360 590 240 495 268z" fill="url(#china)"/>'
        s += el(380, 320, 165, 150, "url(#china)", 0, 'filter="url(#sh)"') + el(380, 178, 92, 28, "#17457f") + el(380, 165, 78, 22, "url(#china)") + el(380, 135, 24, 20, "#17457f")
        s += '<path d="M222 300 q158 55 316 0" stroke="#d6a93c" stroke-width="12" fill="none"/>'
        s += "".join(el(260+i*40, 355+math.sin(i)*8, 13, 22, "#17457f", i*30) + el(260+i*40, 355+math.sin(i)*8, 5, 8, "#fff") for i in range(7))
        s += el(600, 475, 95, 28, "#e9e3d6", 0, 'filter="url(#sh)"') + '<path d="M535 400 h130 q-8 75 -65 75 t-65 -75z" fill="url(#china)" filter="url(#sh)"/>' + el(600, 400, 65, 18, "#fbf7ee") + el(600, 402, 55, 13, tea)
        if lemon:
            s += el(170, 455, 62, 55, "#f6c915", 0, 'filter="url(#sh)"') + el(170, 455, 52, 46, "#fff3a8") + "".join(f'<path d="M170 455 L{170+math.cos(i*.785)*48:.0f} {455+math.sin(i*.785)*42:.0f}" stroke="#f1d33a" stroke-width="5"/>' for i in range(8))
        else:
            s += herbs(22, 55, 30, 165, 460)
        return s + steam(600)
    return f
def kompot():
    s = el(400, 520, 190, 38, "#000", 0, 'opacity=".45" filter="url(#blur)"')
    s += '<path d="M270 110 h260 l-35 390 q-95 28 -190 0z" fill="#fff" opacity=".2"/><path d="M280 170 h240 l-30 322 q-90 24 -180 0z" fill="url(#juice)" filter="url(#sh)"/>' + el(400, 170, 120, 24, "#e0653a")
    s += many(9, 70, 110, lambda x, y: el(x, y, rnd(24, 36), rnd(18, 28), R.choice(["#f29a2e", "#8e2340", "#f7c15a"]), rnd(0, 180), 'filter="url(#sh)" opacity=".92"'), 400, 335)
    return s + el(400, 110, 130, 26, "none", 0, 'stroke="#fff" stroke-width="7" opacity=".8"') + '<path d="M305 150 l22 320" stroke="#fff" stroke-width="16" opacity=".35" stroke-linecap="round"/><rect x="455" y="55" width="17" height="300" rx="8" fill="#c9a14a" transform="rotate(16 463 200)"/>' + herbs(18, 40, 16, 340, 160)
def chakchak():
    s = plate()
    for row, (n, y) in enumerate(((9, 405), (8, 370), (7, 335), (5, 300), (4, 265), (2, 232), (1, 205))):
        for i in range(n * 4):
            s += piece(400 + rnd(-n*22, n*22), y + rnd(-18, 18), rnd(44, 58), 20, R.choice(["#eaa636", "#f5bd4f", "#d98f25", "#f9cb66"]), rnd(-60, 60), .5)
    s += many(60, 140, 100, lambda x, y: el(x, y, 5, 4, R.choice(["#8a5a32", "#b02a3a", "#fff1cb"])), 400, 320)
    return s + '<path d="M300 300 q60 -60 100 -90 q45 55 110 110" stroke="#ffd25a" stroke-width="9" fill="none" opacity=".65" stroke-linecap="round"/>'
def icecream():
    s = el(400, 515, 200, 36, "#000", 0, 'opacity=".45" filter="url(#blur)"') + '<rect x="383" y="420" width="34" height="75" fill="url(#china)"/>' + el(400, 500, 110, 20, "url(#china)")
    for x, y, c in ((320, 270, "#fff0c9"), (480, 270, "#e9738d"), (400, 190, "#7a4a2e")):
        s += el(x, y, 98, 92, c, 0, 'filter="url(#sh)"') + el(x-30, y-35, 34, 20, "#fff", -30, 'opacity=".35"') + many(25, 75, 50, lambda a, b: el(a, b, 4, 3, "#fff", 0, 'opacity=".4"'), x, y+25)
    s += '<path d="M175 300 h450 q-20 140 -225 140 t-225 -140z" fill="url(#china)" filter="url(#sh)"/>'
    return s + '<rect x="480" y="70" width="46" height="190" rx="8" fill="#d99a45" transform="rotate(28 503 165)" filter="url(#sh)"/>' + herbs(16, 35, 18, 330, 165)

def grad(i, stops, cx="38%", cy="32%"):
    return f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="75%">' + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + '</radialGradient>'
DEFS = ('<defs><filter id="sh" x="-30%" y="-30%" width="160%" height="170%"><feDropShadow dx="3" dy="7" stdDeviation="5" flood-opacity=".38"/></filter>'
 '<filter id="blur" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="18"/></filter><filter id="blur2" x="-80%" y="-30%" width="260%" height="160%"><feGaussianBlur stdDeviation="6"/></filter>'
 '<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".8" numOctaves="3"/><feColorMatrix type="saturate" values="0"/></filter>'
 + grad("bg", [(0, "#4b3425"), (1, "#150e0a")], "45%", "38%") + grad("plate", [(0, "#ffffff"), (.75, "#f6f1e6"), (1, "#c9c0ae")]) + grad("tom", [(0, "#ff7a5c"), (1, "#c92a1c")])
 + grad("yolk", [(0, "#ffe36b"), (1, "#f09a0e")]) + grad("rice", [(0, "#ffd46a"), (1, "#c98524")]) + grad("broth", [(0, "#f1b443"), (1, "#b9691c")]) + grad("dough", [(0, "#fff6df"), (1, "#d9b97f")])
 + grad("crust", [(.7, "#e9a94f"), (1, "#a8601f")]) + grad("bun", [(0, "#f7bd5c"), (1, "#a75d1c")]) + grad("china", [(0, "#ffffff"), (1, "#b9c4d6")]) + grad("juice", [(0, "#f27a3d"), (1, "#8f1f2c")]) + '</defs>')

DISHES = {"Тухмбирён": eggs, "Ширбиринҷ": porridge, "Шакароб": shakarob, "Салати юнонӣ": greek, "Шӯрбо": shurbo, "Угро": ugro, "Оши палав": plov, "Қурутоб": qurutob, "Мантӯ": manty,
 "Кабоби гӯсфанд": skewers(["#7b3b22", "#93482a", "#66301c"], "#2c120a"), "Кабоби мурғ": skewers(["#e39a3c", "#d4832a", "#eeb155"], "#7a3d12"),
 "Пиццаи Маргарита": pizza(False), "Пицца бо занбӯруғ": pizza(True), "Бургери классикӣ": burger, "Чойи кабуд": teapot("#a9b83f"), "Чойи сиёҳ бо лимӯ": teapot("#a4461c", True),
 "Компот": kompot, "Чак-чак": chakchak, "Яхмос": icecream}

out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "art")
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 800, "height": 600})
    for name, fn in DISHES.items():
        page.set_content(f'<body style="margin:0"><svg xmlns="http://www.w3.org/2000/svg" width="800" height="600">{DEFS}<rect width="800" height="600" fill="url(#bg)"/>{fn()}<rect width="800" height="600" filter="url(#grain)" opacity=".09" style="mix-blend-mode:overlay"/></svg>')
        Image.open(io.BytesIO(page.screenshot())).convert("RGB").save(os.path.join(out, name + ".webp"), "WEBP", quality=82)
    b.close()
print(len(DISHES), "расм")
