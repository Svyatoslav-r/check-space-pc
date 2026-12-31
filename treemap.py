from pixel_ui import PixelButton
from themes import THEMES
import os

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QToolTip,
                               QVBoxLayout, QWidget)

from scan import human


def partition(items, rect):
    """Split near half the byte count along the longer axis."""
    if not items:
        return
    if len(items) == 1:
        yield rect, items[0]
        return
    total = sum(i[0] for i in items)
    left = items[0][0]
    k = 1
    while k < len(items) - 1 and 2 * left + items[k][0] < total:
        left += items[k][0]
        k += 1
    a, b = QRectF(rect), QRectF(rect)
    if rect.width() >= rect.height():
        a.setWidth(rect.width() * left / total)
        b.setLeft(a.right())
    else:
        a.setHeight(rect.height() * left / total)
        b.setTop(a.bottom())
    yield from partition(items[:k], a)
    yield from partition(items[k:], b)


class Map(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.back = PixelButton("↑  Вверх", "up")
        self.back.clicked.connect(self.up)
        row.addWidget(self.back)
        self.location = QLabel()
        self.location.setTextFormat(Qt.PlainText)
        self.location.setMinimumWidth(0)
        row.addWidget(self.location, 1)
        self.canvas = Canvas(self)
        layout.addWidget(self.canvas, 1)
        self.legend = QLabel()
        self.legend.setWordWrap(True)
        layout.addWidget(self.legend)
        self.apply_theme(THEMES["graphite"])
        self.reset()

    def apply_theme(self, theme):
        self.canvas.theme = theme
        self.legend.setText(
            f'<font color="{theme["accent"]}">■ Папки</font> — перейти внутрь'
            f'　　　 <font color="{theme["blue"]}">■ Файлы</font> — открыть папку'
            f'　　　 <font color="{theme["muted"]}">■ Остальное</font>')
        self.canvas.update()

    def reset(self, root="", tree=None, total=0):
        self.tree = tree or {}
        self.history = [(root, total)]
        self.refresh()

    def up(self):
        if len(self.history) > 1:
            self.history.pop()
            self.refresh()

    def refresh(self):
        path, total = self.history[-1]
        self.back.setEnabled(len(self.history) > 1)
        self.location.setText((path if len(path) <= 60 else "…" + path[-59:]) +
                              "   ·   " + human(total) if path else "")
        self.location.setToolTip(path)
        items = sorted(self.tree.get(path, []), reverse=True)
        rest = total - sum(i[0] for i in items)
        if rest:
            items.append((rest, "Остальное", None))
            items.sort(reverse=True)
        self.canvas.items = items
        self.canvas.hover = None
        self.canvas.update()


class Canvas(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.setMouseTracking(True)
        self.setMinimumSize(300, 160)
        self.tiles = []

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.tiles = list(partition(self.items, QRectF(self.rect())))
        path, total = self.panel.history[-1]
        if not self.tiles:
            p.setPen(QColor(self.theme["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "Нет данных для карты" if path else "Запустите сканирование")
        for index, (rect, item) in enumerate(self.tiles):
            size, name, folder = item
            r = rect.adjusted(2, 2, -2, -2)
            if not r.isValid():
                continue
            tone = "muted" if folder is None else "accent" if folder else "blue"
            hue = QColor(self.theme[tone]).hue()
            color = QColor.fromHsv(hue, 171 if folder is not None else 42, 99 + index * 23 % 43)
            p.setBrush(color.lighter(125) if item == self.hover else color)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(r, 6, 6)
            if r.width() < 48 or r.height() < 29:
                continue
            p.setPen(Qt.white)
            font = self.font()
            font.setBold(True)
            font.setPixelSize(18 if r.width() > 230 and r.height() > 95 else 13)
            p.setFont(font)
            label = p.fontMetrics().elidedText(name, Qt.ElideMiddle, int(r.width()) - 18)
            p.drawText(r.adjusted(9, 5, -6, 0), Qt.AlignLeft | Qt.AlignTop, label)
            if r.height() > 55:
                font.setBold(False)
                font.setPixelSize(13)
                p.setFont(font)
                info = human(size) + f"  ·  {100*size/total:.1f}%"
                if p.fontMetrics().horizontalAdvance(info) > r.width() - 18:
                    info = human(size)
                if p.fontMetrics().horizontalAdvance(info) <= r.width() - 18:
                    p.drawText(r.adjusted(9, 30, -6, 0), Qt.AlignLeft | Qt.AlignTop, info)
        p.end()

    def hit(self, event):
        return next((i for r, i in self.tiles if r.contains(event.position())), None)

    def mouseMoveEvent(self, event):
        self.hover = self.hit(event)
        self.setCursor(Qt.PointingHandCursor if self.hover and self.hover[2] is not None else Qt.ArrowCursor)
        if self.hover:
            size, name, folder = self.hover
            path, total = self.panel.history[-1]
            text = os.path.join(path, name) if folder is not None else "Объекты за пределами первых 80"
            QToolTip.showText(event.globalPosition().toPoint(), f"{text}\n{human(size)} · {size/total:.2%}", self)
        self.update()

    def leaveEvent(self, event):
        self.hover = None
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.panel.up()
            return
        item = self.hit(event)
        if not item or event.button() != Qt.LeftButton:
            return
        size, name, folder = item
        path = self.panel.history[-1][0]
        QToolTip.hideText()
        if folder:
            self.panel.history.append((os.path.join(path, name), size))
            self.panel.refresh()
        elif folder is False and os.path.isdir(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
