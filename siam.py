"""Pixel art for the Thailand theme."""
from PySide6.QtCore import QTimer, QElapsedTimer
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPixmap


def lotus():
    image = QPixmap(34, 30)
    image.fill(Qt.transparent)
    p = QPainter(image)
    colors = dict(y="#ffcc72", p="#ff7996", r="#b94670", w="#ffe1bb",
                  g="#51d9b5", t="#248b89")
    for y, half in enumerate((
        "........w", ".......wp", "..w....pp", "..pp..wpp", "...pp.rpp",
        "p..wpp.rp", "ppp.ppprp", ".wpp.rppy", "..rpp.ryy", "...rrppyw",
        ".....rrpp", ".ggg.....", "..ttggg.g", ".....ttgg", "........t"
    )):
        for x, key in enumerate(half + half[-2::-1]):
            if key in colors:
                p.fillRect(x*2, y*2, 2, 2, QColor(colors[key]))
    p.end()
    return image


W, H = 308, 52
INK, PINK, MINT, GOLD = "#100f29", "#ff519a", "#4aefe2", "#ffd279"
STOPS = (75, 153, 254)
RIDERS = (PINK, MINT, GOLD)
PERIOD = 200


def box(p, x, y, w, h, color):
    p.fillRect(x, y, w, h, QColor(color))


# Five rows per letter, encoded as bit masks.
LETTERS = dict(M=(17,27,21,17,17), W=(17,17,21,21,10), A=(2,5,7,5,5), L=(4,4,4,4,7),
               K=(5,5,6,5,5), I=(7,2,2,2,7), N=(9,13,15,11,9),
               G=(7,4,5,5,7), S=(7,4,7,1,7), T=(7,2,2,2,2),
               R=(6,5,6,5,5), E=(7,4,6,4,7), B=(6,5,6,5,6),
               O=(7,5,5,5,7), D=(6,5,5,5,6), F=(7,4,6,4,4))


def sign(p, x, y, label, color):
    widths = [max(LETTERS[c]).bit_length() if c != " " else 2 for c in label]
    width = sum(widths) + len(label) + 3
    box(p, x-1, y-1, width+2, 11, INK)
    box(p, x, y, width, 9, color)
    box(p, x+1, y+1, width-2, 7, "#251435")
    x += 2
    for char, n in zip(label, widths):
        for j, bits in enumerate(LETTERS.get(char, ())):
            for i in range(n):
                if bits & (1 << (n-1-i)):
                    box(p, x+i, y+j+2, 1, 1, color)
        x += n+1


def cart(p, x, goods, color):
    """A pavement stall, with the counter just above the curb."""
    def draw(dx, y, w, h, shade):
        box(p, x+dx, y, w, h, shade)

    cream = "#fff0bb"
    draw(1, 26, 22, 10, INK)
    for dx in (2, 20):
        draw(dx, 27, 1, 8, "#c18a60")
    for dx in range(0, 24, 4):
        stripe = color if dx % 8 == 0 else cream
        draw(dx+1, 25, 3, 1, stripe)
        draw(dx, 26, 4, 2, stripe)
        draw(dx+1, 28, 2, 1, stripe)
    if goods == "fruit":
        for i, fruit in enumerate(("#ff6d59", "#ffce43", "#76d568")):
            dx = 4+i*5
            draw(dx, 33, 5, 2, fruit)
            draw(dx+1, 31, 3, 2, fruit)
            draw(dx+2, 30, 2, 1, "#61df81")
            draw(dx+2, 32, 1, 1, cream)
    elif goods == "grill":
        for dx in (5, 9, 13, 17):
            draw(dx, 30, 1, 5, cream)
            for y in (31, 33):
                draw(dx-1, y, 3, 1, "#ff8443")
        draw(4, 34, 16, 1, "#ff4436")
    else:
        for i, drink in enumerate((MINT, "#ff9847", PINK)):
            dx = 4+i*5
            draw(dx+2, 29, 1, 3, cream)
            draw(dx+3, 29, 1, 1, cream)
            draw(dx, 31, 4, 1, "#f4fafa")
            draw(dx, 32, 4, 3, drink)
            draw(dx+1, 32, 1, 2, cream)
    draw(0, 35, 24, 4, INK)
    draw(0, 35, 24, 1, cream)
    draw(1, 36, 22, 2, color)
    draw(9, 36, 6, 1, cream)
    for dx in (3, 17):
        draw(dx, 38, 4, 3, INK)
        draw(dx+1, 39, 2, 1, "#9baccc")


def street():
    scene = QPixmap(W, H)
    scene.fill(QColor("#221842"))
    p = QPainter(scene)
    for y, color in enumerate(("#452461", "#7c3777", "#cf5285", "#ff917c")):
        box(p, 0, y*4+4, W, 4, color)
    for x in range(0, W, 8):
        box(p, x, 10+x*7%8, 7, 13, "#402659")
        box(p, x+1, 2+x%9, 1, 1, "#ffbdd5")
    for i, x in enumerate(range(-5, W, 32)):
        y = 10+i*5%9
        color = (PINK, MINT, GOLD, "#a082ff")[i%4]
        box(p, x, y, 32, 40-y, INK)
        box(p, x+1, y+1, 29, 38-y, ("#502450", "#243560", "#632948")[i%3])
        box(p, x, y, 30, 1, color)
        for dx in (4, 13, 22):
            box(p, x+dx, y+3, 6, 6, INK)
            box(p, x+dx+1, y+4, 3, 4, color if dx != 13 else "#ad497b")
        box(p, x+4, 29, 23, 11, INK)
        for dx in (5, 9, 21, 25):
            box(p, x+dx, 30, 2, 8, color)
        for dx in range(0, 30, 5):
            box(p, x+dx, 26, 5, 4, color if dx%2 else "#733967")
        box(p, x, 30, 30, 1, INK)
    sign(p, 13, 18, "BAR", GOLD)
    sign(p, 72, 15, "FOOD", MINT)
    sign(p, 119, 14, "WALKING STREET", PINK)
    sign(p, 207, 17, "BAR", GOLD)
    sign(p, 274, 15, "SIAM", MINT)
    for x in (117, 184):
        box(p, x, 22, 3, 18, INK)
        box(p, x+1, 22, 1, 17, PINK)
    for x in range(W):
        u = ((x-40) % 222)/222
        for start, sag in ((2, 7), (4, 5), (5, 7), (7, 6)):
            box(p, x, start+round(4*sag*u*(1-u)), 1, 1, INK)
    for x in (40, 262):
        box(p, x, 0, 3, 41, INK)
        box(p, x+1, 3, 1, 36, "#70516f")
        for y in (3, 7, 17):
            box(p, x-6, y, 15, 2, INK)
        for dx in (-5, 4):
            box(p, x+dx, 8, 6, 10, INK)
            box(p, x+dx+1, 9, 4, 7, "#64749c")
            box(p, x+dx+1, 10, 1, 6, "#9bcbd5")
            for y in (9, 14):
                box(p, x+dx, y, 6, 1, "#a3a4c3")
    box(p, 0, 40, W, 12, "#181c35")
    box(p, 0, 40, W, 2, "#67547f")
    for x in range(3, W, 13):
        for i in range(3):
            box(p, x+i*2, 43+(x+i*3)%9, 2+x%6, 1, ("#77305e","#30577c","#966153")[x%3])
    cart(p, 84, "fruit", "#22bd91")
    cart(p, 189, "grill", "#fa5840")
    cart(p, 278, "drinks", "#339dff")
    p.end()
    return scene


def journey(t):
    # Stop at the curb, let the passenger board, then accelerate away.
    first_trip = t < PERIOD
    t %= PERIOD
    start, last = 0, 10 if first_trip else -35
    for i, target in enumerate((*STOPS, W+4)):
        end = start + 38
        if t < end:
            u = (t-start)/38
            return round(last+(target-last)*u*u*(3-2*u)), i, 0
        if t < end+16:
            return target, i, t-end
        start, last = end+16, target
    return W, 3, 0


def person(p, x, y, color, seated=False, step=0):
    box(p, x, y, 4, 4, INK)
    if not seated:
        box(p, x-1, y+3, 6, 7, INK)
    box(p, x+1, y+1, 3, 3, "#ffbb89")
    box(p, x+3, y+2, 1, 1, INK)
    box(p, x, y+4, 4, 3, color)
    if not seated:
        box(p, x-1, y+5, 1, 2, "#ffbb89")
        for dx in (0, 3):
            box(p, x+dx, y+7, 1, 3, INK)
            box(p, x+dx+step, y+10, 2, 1, "#fff1d9")


def vehicle(p, x, seated, tick):
    y = 32
    box(p, x, 48, 34, 2, INK)
    box(p, x+1, y+1, 24, 13, INK)
    box(p, x+3, y+3, 16, 7, "#57315a")
    for i in seated:
        person(p, x+4+i*5, y+3, RIDERS[i], True)
    person(p, x+21, y+3, "#ff8157", True)
    for i in range(6):
        box(p, x+25+i//2, y+3+i, 2, 1, MINT)
    box(p, x+2, y, 23, 1, GOLD)
    box(p, x, y+1, 27, 2, "#ff8549")
    box(p, x, y+10, 21, 5, "#208aca")
    box(p, x, y+10, 21, 1, MINT)
    box(p, x+1, y+12, 18, 1, GOLD)
    box(p, x, y+11, 2, 2, PINK)
    box(p, x+19, y+14, 11, 1, "#b5c9ce")
    box(p, x+26, y+9, 5, 5, "#0ab6ab")
    box(p, x+30, y+9, 2, 2, "#fff6ad")
    for dx in (5, 27):
        box(p, x+dx-2, y+13, 5, 5, INK)
        box(p, x+dx-1, y+14, 3, 3, "#7693b7")
        box(p, x+dx+tick%2, y+15, 1, 1, "#e3ebff")


def passenger_state(tick, first_trip=0):
    lap, phase = divmod(tick, PERIOD)
    if phase < 50:
        return "waiting"
    return "standing" if (first_trip + lap) % 2 else "late"


def late_passenger(p, phase):
    # Hesitate, run after the departing cab, then wave from the curb.
    elapsed = phase - 54
    run = max(0, min(23, elapsed))
    x = STOPS[0] - 17 + run
    stride = run // 2 % 2 if 0 < run < 23 else 0
    person(p, x, 30-stride, PINK, step=stride)
    if 0 <= elapsed < 42:
        box(p, x-1, 21, 6, 8, INK)
        box(p, x+1, 22, 2, 3, GOLD)
        box(p, x+1, 26, 2, 1, GOLD)
    if 4 < elapsed < 57:
        box(p, x+4, 32-stride, 2, 3, PINK)
        box(p, x+5+elapsed//4%2, 30-stride, 1, 2, "#ffbb89")


def standing_passenger(p, rear):
    box(p, rear-7, 46, 8, 2, INK)
    box(p, rear-7, 46, 8, 1, GOLD)
    box(p, rear-1, 34, 1, 12, MINT)
    person(p, rear-6, 35, PINK)
    box(p, rear-2, 38, 2, 2, PINK)
    box(p, rear-1, 36, 1, 3, "#ffbb89")


def frame(scene, tick, driving, first_trip=0):
    image = scene.copy()
    p = QPainter(image)
    # Wisps rise at different times above the grill.
    for dx, delay in ((195, 0), (201, 7), (206, 14)):
        phase = (tick + delay) % 22
        for j in range(3):
            y = phase // 3 + j
            box(p, dx + (y//2)%2, 24-y, 1, 1, QColor(255, 239, 212, 165-16*y))
    x, arrived, wait = journey(tick) if driving else (10, 0, 0)
    state = passenger_state(tick, first_trip) if driving else "waiting"
    count = arrived + int(wait >= 12)
    for i in range(count, 3):
        walk = wait if i == arrived else 0
        if i == 0:
            walk = 0 if first_trip % 2 == (tick // PERIOD) % 2 else walk // 2
        person(p, STOPS[i]-17+walk, 30+walk//3, RIDERS[i], step=walk//3%2)
    if state == "late":
        late_passenger(p, tick % PERIOD)
    vehicle(p, x-5, range(1, count), tick if driving and not wait else 0)
    if state == "standing":
        standing_passenger(p, x-5)
    for pole, offset in ((40, 14), (262, 69)):
        phase = (tick-offset) % 100
        if phase in (0, 1, 4, 5):
            for dx, dy in ((-1,-1), (0,-2), (1,0), (2,-1)):
                box(p, pole+9+dx*(1+phase%2), 8+dy-phase//3, 1, 1, "#fffbd1")
            box(p, pole+10, 9+phase, 1, 1, GOLD)
    p.end()
    return image


class WalkingStreet(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(H*2)
        self.scene = street()
        self.driving = False
        self.first_trip = 0
        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)

    def set_driving(self, active):
        if self.driving and not active:
            self.first_trip = (self.first_trip + self.clock.elapsed() // (50 * PERIOD) + 1) % 2
        self.driving = active
        self.clock.restart()
        self.timer.setInterval(50 if active else 100)
        self.update()

    def showEvent(self, event):
        self.timer.start(50 if self.driving else 100)

    def hideEvent(self, event):
        self.timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        scale = min(2, self.width()/W)
        p.translate(self.width()-W*scale, (self.height()-H*scale)/2)
        p.scale(scale, scale)
        p.drawPixmap(0, 0, frame(self.scene, self.clock.elapsed()//50, self.driving, self.first_trip))
        p.end()
