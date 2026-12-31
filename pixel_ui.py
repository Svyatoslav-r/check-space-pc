"""Two-tone pixel glyphs and stepped Thailand action buttons."""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QPushButton

GLYPHS = {
    "overview": "####..++++/####..++++/####..++++/####..++++/........../........../####..####/####..####/####..####/####..####",
    "tree": "+++......./+++......./.#......../.###..####/.#....####/.#......../.#......../.###..####/......####/..........",
    "map": "#####.++++/#####.++++/#####.++++/#####...../#####.####/#####.####/......####/###.#.####/###.#.####/###.#.####",
    "folder": "........../.+++....../+++++...../++++++++++/#........#/##########/##########/##########/.########./..........",
    "file": ".#####..../.#...+#.../.#...++#../.#...+++#./.#......#./.#.++++.#./.#......#./.#.+++..#./.#......#./.########.",
    "copies": "+++++++.../+.....+.../+.#######./+.#.....#./+.#.....#./+.#.....#./++#.....#./..#.....#./..#.....#./..#######.",
    "broom": "........+#/.......+#./......+#../.....+#.../..##+#..../.#####..../.######.../##+#+#..../#++#+#..../####......",
    "code": "........../.....+..../..#..+.#../.#...+..#./#...+....#/.#..+...#./..#.+..#../...+....../...+....../..........",
    "history": "...####.../..#....#../.#...+..#./##...+...#/###..+...#/.....++..#/.......+.#/.#......#./..#....#../...####...",
    "settings": "....##..../.#..##..#./.########./..##++##../###....###/###....###/..##++##../.########./.#..##..#./....##....",
    "scan": "..####..../.#....#.../#......#../#..++..#../#......#../.#....#.../..#####+../......##../.......##./........##",
    "stop": "........../.########./.########./.########./.########./.########./.########./.########./.########./..........",
    "trash": "...++++.../##########/........../.#......#./.#.+..+.#./.#.+..+.#./.#.+..+.#./.#.+..+.#./.#......#./..######..",
    "up": "....##..../...####.../..##..##../.##.++.##./##..++..##/....++..../....++..../....++..../....++..../..........",
}
MENU = ("overview", "tree", "map", "folder", "file", "copies", "broom", "code", "history", "settings")


def sprite(name, base, highlight):
    image = QPixmap(20, 20)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    for y, row in enumerate(GLYPHS[name].split("/")):
        for x, cell in enumerate(row):
            if cell != ".":
                painter.fillRect(2*x, 2*y, 2, 2, QColor(base if cell == "#" else highlight))
    painter.end()
    return image


def decorate(window, key, theme):
    window.nav.setIconSize(QSize(20, 20))
    colors = theme["colors"].split()
    for i, name in enumerate(MENU):
        tone = colors[(0, 1, 3, 0, 3, 4, 1, 2, 5, 6)[i]] if key == "siam" else theme["muted"]
        icon = QIcon()
        icon.addPixmap(sprite(name, tone, theme["accent"]))
        icon.addPixmap(sprite(name, theme["accent"], theme["text"]), QIcon.Selected)
        window.nav.item(i).setIcon(icon)
    for button in window.findChildren(PixelButton):
        button.pixel_theme = theme if key == "siam" else None
        button.updateGeometry()
        button.update()


class PixelButton(QPushButton):
    pixel_theme = None

    def __init__(self, text, glyph):
        super().__init__(text)
        self.glyph = glyph
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        size = super().sizeHint()
        if self.pixel_theme:
            return QSize(size.width()+28, max(40, size.height()))
        return size

    def paintEvent(self, event):
        t = self.pixel_theme
        if not t:
            return super().paintEvent(event)
        primary = self.objectName() == "primary"
        active = self.isEnabled()
        fill = QColor(t["button"] if primary and active else t["field"])
        text = t["ink"] if primary else t["text"]
        if not active:
            text = t["muted"]
        if self.underMouse() and active:
            fill = fill.lighter(112)
        edge = QColor(t["accent"] if primary or self.hasFocus() else t["line"])
        p = QPainter(self)
        w, h = self.width(), self.height()
        shift = 2 if self.isDown() else 0

        def block(y, height, inset, color):
            p.fillRect(inset+6, y, w-2*inset-12, height, color)
            p.fillRect(inset+3, y+3, w-2*inset-6, height-6, color)
            p.fillRect(inset, y+6, w-2*inset, height-12, color)

        block(shift, h-shift, 0, edge.darker(165))
        block(shift, h-3, 0, edge)
        block(shift+2, h-7, 2, fill)
        p.fillRect(8, shift+2, w-16, 2, fill.lighter(127))
        label = self.text().removeprefix("↑  ")
        glyph = "stop" if label == "Остановить" else self.glyph
        x = (w-p.fontMetrics().horizontalAdvance(label)-28)//2
        p.drawPixmap(x, (h-20)//2-1+shift, sprite(glyph, text, text if primary else t["accent"]))
        p.setPen(QColor(text))
        p.drawText(x+28, shift, w-x-28, h-3, Qt.AlignLeft | Qt.AlignVCenter, label)
        if self.hasFocus():
            p.fillRect(w-10, h//2-2, 4, 4, QColor(text))
        p.end()
