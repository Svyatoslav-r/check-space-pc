import sqlite3
from pathlib import Path

from PySide6.QtCore import QDir, QFile, QStorageInfo, Qt, QUrl, QRectF
from PySide6.QtGui import QColor, QPainter, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QHBoxLayout, QHeaderView, QLabel, QMenu, QProgressBar,
    QMessageBox, QPushButton, QScrollArea, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)
from insights import history, changes, identity, delta
from scan import human


def grid(*headers):
    table = QTreeWidget()
    table.setRootIsDecorated(False)
    table.setHeaderLabels(headers)
    table.header().setStretchLastSection(False)
    table.header().setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(headers)):
        table.setColumnWidth(i, 135)
    table.setTextElideMode(Qt.ElideMiddle)
    return table


def context(table):
    def menu(pos):
        item = table.itemAt(pos)
        if not item:
            return
        path = Path(item.data(0, Qt.UserRole) or item.text(0))
        popup = QMenu(table)
        show = popup.addAction("Открыть папку")
        copy = popup.addAction("Копировать путь")
        choice = popup.exec(table.viewport().mapToGlobal(pos))
        if choice == copy:
            QApplication.clipboard().setText(str(path))
        elif choice == show:
            folder = path if path.is_dir() else path.parent
            if folder.is_dir():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
    table.setContextMenuPolicy(Qt.CustomContextMenu)
    table.customContextMenuRequested.connect(menu)


class Ring(QWidget):
    colors = ["#62e1bc", "#71aaff", "#aa91fa", "#ffbd70", "#ed809f", "#70d4ef", "#8894ac"]

    def __init__(self):
        super().__init__()
        self.values = []
        self.setMinimumSize(210, 210)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        d = min(self.width(), self.height()) - 24
        p.translate(self.rect().center())
        p.setPen(Qt.NoPen)
        total = sum(self.values)
        angle = 1440
        for color, n in zip(self.colors if total else ["#29384d"], self.values if total else [1]):
            span = round(5760 * n / (total or 1))
            p.setBrush(QColor(color))
            p.drawPie(QRectF(-d/2, -d/2, d, d), angle, -span)
            angle -= span
        p.setBrush(QColor("#101621"))
        p.drawEllipse(QRectF(-d*.35, -d*.35, d*.7, d*.7))
        p.setPen(Qt.white)
        p.drawText(QRectF(-d/2, -30, d, 60), Qt.AlignCenter, human(total) if total else "Нет данных")
        p.end()


class DriveCard(QPushButton):
    def __init__(self, root, free, total):
        super().__init__()
        ratio = max(0, min(1, 1 - free / total))
        accent = "#ff9299" if ratio >= .9 else "#ffc070" if ratio >= .8 else "#62e1bc"
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {background:#19263a; border:1px solid #314159;
                         border-radius:10px; padding:0}
            QPushButton:hover, QPushButton:focus {background:#203149;border-color:#7192b9}
            QPushButton:pressed {background:#263e50}
            QLabel {background:transparent; color:#beccdf; font-size:13px}
            QProgressBar {background:#35465d;border:none;border-radius:3px;margin:0}
            QProgressBar::chunk {background:%s;border-radius:3px}
        """ % accent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 8, 13, 9)
        layout.setSpacing(6)
        top = QHBoxLayout()
        title = QLabel(root.rstrip("/") or root)
        title.setStyleSheet("font-size:17px;font-weight:700;color:#f1f6ff")
        top.addWidget(title)
        top.addStretch()
        usage = QLabel(f"Занято {ratio:.0%}")
        usage.setStyleSheet(f"color:{accent};font-weight:600")
        top.addWidget(usage)
        layout.addLayout(top)
        bar = QProgressBar()
        bar.setTextVisible(False)
        bar.setRange(0, 1000)
        bar.setValue(round(ratio * 1000))
        bar.setFixedHeight(6)
        layout.addWidget(bar)
        details = f"Свободно {human(free)} из {human(total)}"
        layout.addWidget(QLabel(details))
        self.setAccessibleName(f"{root} {usage.text()} {details}")
        for widget in self.findChildren(QWidget):
            widget.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setMinimumWidth(max(245, layout.minimumSize().width()))
        self.setFixedHeight(layout.sizeHint().height())


class DriveStrip(QScrollArea):
    def __init__(self, window):
        super().__init__()
        self.setFrameShape(QScrollArea.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        cards = QWidget()
        row = QHBoxLayout(cards)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        for drive in QDir.drives():
            volume = QStorageInfo(drive.absoluteFilePath())
            if not volume.isReady() or volume.bytesTotal() <= 0:
                continue
            root = volume.rootPath()
            card = DriveCard(root, volume.bytesAvailable(), volume.bytesTotal())
            card.clicked.connect(lambda checked, path=root: window.path.setCurrentText(path))
            row.addWidget(card, 1)
        self.setWidget(cards)
        self.horizontalScrollBar().rangeChanged.connect(self.fit)
        self.fit(0, 0)

    def fit(self, low, high):
        extra = self.horizontalScrollBar().sizeHint().height() if high > low else 0
        self.setFixedHeight(self.widget().layout().sizeHint().height() + extra)


class Overview(QWidget):
    def __init__(self, window):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(QLabel("Диски"))
        self.drives = DriveStrip(window)
        layout.addWidget(self.drives)
        self.caption = QLabel("Типы файлов    /    Запустите сканирование")
        self.caption.setTextFormat(Qt.PlainText)
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        chart = QHBoxLayout()
        layout.addLayout(chart, 1)
        self.ring = Ring()
        chart.addWidget(self.ring, 2)
        self.legend = grid("Расширение", "Размер", "Доля")
        self.legend.setColumnWidth(2, 90)
        chart.addWidget(self.legend, 3)

    def display(self, root, types):
        self.caption.setText("Типы файлов    /    " + root)
        self.legend.clear()
        rows = sorted(types.items(), key=lambda item: -item[1])
        if len(rows) > 7:
            rows = rows[:6] + [("Остальные", sum(n for _, n in rows[6:]))]
        self.ring.values = [n for _, n in rows]
        self.ring.update()
        for color, (name, n) in zip(self.ring.colors, rows):
            item = QTreeWidgetItem(self.legend, ["●   " + name, human(n), f"{n/max(1,sum(self.ring.values)):.1%}"])
            item.setForeground(0, QColor(color))


class Folders(QTreeWidget):
    def __init__(self):
        super().__init__()
        self.setHeaderLabels(["Каталог", "Размер", "От родителя"])
        self.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.header().setStretchLastSection(False)
        self.setColumnWidth(1, 140)
        self.setColumnWidth(2, 145)
        self.itemExpanded.connect(self.populate)
        context(self)

    def display(self, root, report):
        self.clear()
        self.children_by_path = {}
        for path, size in report.directories.items():
            self.children_by_path.setdefault(str(Path(path).parent), []).append((size, path))
        self.add_row(self, root, report.total, report.total)
        self.topLevelItem(0).setExpanded(True)

    def add_row(self, parent, path, size, total):
        title = path if parent is self else Path(path).name
        row = QTreeWidgetItem(parent, [title, human(size), f"{size/max(1,total):.1%}"])
        row.setData(0, Qt.UserRole, path)
        row.setData(1, Qt.UserRole, size)
        row.setToolTip(0, path)
        if path in self.children_by_path:
            row.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)

    def populate(self, item):
        if not item.childCount():
            for size, path in sorted(self.children_by_path.get(item.data(0, Qt.UserRole), []), reverse=True):
                self.add_row(item, path, size, item.data(1, Qt.UserRole))


class History(QWidget):
    def __init__(self, file):
        super().__init__()
        self.file = file
        layout = QVBoxLayout(self)
        self.selector = QComboBox()
        self.selector.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(self.selector)
        self.note = QLabel()
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.table = grid("Папка", "Было", "Стало", "Изменение")
        context(self.table)
        layout.addWidget(self.table)
        self.selector.currentIndexChanged.connect(self.compare)
        self.reload()

    def reload(self):
        try:
            self.rows = history(self.file)
        except sqlite3.Error as e:
            self.note.setText(str(e))
            return
        self.selector.clear()
        for key, root, stamp, total, errors in self.rows:
            self.selector.addItem(f"#{key}    {stamp}    ·    {human(total)}    ·    {root}")
        if not self.rows:
            self.note.setText("После сканирования здесь появится первый снимок.")

    def compare(self, index):
        self.table.clear()
        if index < 0:
            return
        key, root, stamp, total, errors = self.rows[index]
        previous = next((r for r in self.rows[index+1:] if r[1] == root), None)
        warning = "  Есть ошибки доступа. Сравнение неполное." if errors or (previous and previous[4]) else ""
        if not previous:
            self.note.setText("Первый снимок этого пути. Повторите сканирование для сравнения." + warning)
            return
        self.note.setText(f"С {previous[2]}   ·   Всего {delta(total-previous[3])}   ·   До 500 изменений папок, включая вложенные." + warning)
        try:
            rows = changes(self.file, key, previous[0])
        except sqlite3.Error as e:
            self.note.setText(str(e))
            return
        for name, old, new in rows:
            diff = (new or 0)-(old or 0)
            item = QTreeWidgetItem(self.table, [name, human(old) if old is not None else "—",
                                               human(new) if new is not None else "—", delta(diff)])
            item.setToolTip(0, name)
            item.setForeground(3, QColor("#ff9299" if diff > 0 else "#62e1bc"))


class Cleanup(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        note = QLabel("Отметьте папки для перемещения в корзину. Без флажка — только просмотр. "
                      "Размеры вложенных папок могут пересекаться.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.table = grid("Путь", "Тип", "Размер")
        context(self.table)
        layout.addWidget(self.table)
        self.button = QPushButton("Переместить выбранное в корзину")
        self.button.clicked.connect(self.trash)
        layout.addWidget(self.button)
        self.display(None, [])

    def display(self, root, entries):
        self.root = root
        self.table.clear()
        self.entries = []
        for size, path, label, token in entries:
            row = QTreeWidgetItem(self.table, [str(path), label, human(size)])
            row.setToolTip(0, str(path))
            if token:
                row.setCheckState(0, Qt.Unchecked)
                self.entries.append((row, path, token))
        self.button.setEnabled(bool(self.entries))
        self.summary.setText(f"Найдено папок — {len(entries)}    ·    Доступно для выбора — {len(self.entries)}")

    def trash(self):
        selected = {p: token for row, p, token in self.entries if row.checkState(0) == Qt.Checked}
        if not selected:
            QMessageBox.information(self, "Dev Cleanup", "Сначала отметьте папки.")
            return
        paths = [p for p in selected if not any(parent in selected for parent in p.parents)]
        box = QMessageBox(QMessageBox.Warning, "Dev Cleanup", "", QMessageBox.Yes | QMessageBox.No, self)
        box.setTextFormat(Qt.PlainText)
        box.setText(f"Переместить в корзину папок — {len(paths)}?\nВсё содержимое будет перемещено. "
                    "Может потребоваться переустановка зависимостей. Проверьте список путей в подробностях.")
        box.setDetailedText("\n".join(map(str, paths)))
        box.setDefaultButton(QMessageBox.No)
        if box.exec() != QMessageBox.Yes:
            return
        failed = []
        for path in paths:
            if identity(self.root, path) != selected[path] or not QFile(str(path)).moveToTrash():
                failed.append(str(path))
        QMessageBox.information(self, "Dev Cleanup", f"Перемещено — {len(paths)-len(failed)}. "
                                f"Пропущено — {len(failed)}.\n" + "\n".join(failed[:5]))
        self.window.path.setCurrentText(str(self.root))
        self.window.toggle()
