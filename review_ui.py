from pixel_ui import PixelButton
from pathlib import Path

from PySide6.QtCore import QFile, QThread, Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QSpinBox, QTreeWidgetItem, QVBoxLayout, QWidget)

from panels import context, grid
from review import find, inspect, verify, stale
from scan import Cancelled, human


class Task(QThread):
    progress = Signal(int, object)

    def __init__(self, run):
        super().__init__()
        self.job = run
        self.error = ""
        self.result = None

    def run(self):
        try:
            self.result = self.job(self.isInterruptionRequested, self.progress.emit)
        except Cancelled:
            self.error = "Остановлено"
        except Exception as exc:
            self.error = str(exc)


class Review(QWidget):
    def __init__(self, window, temporary=False):
        self.temporary = temporary
        super().__init__()
        self.host = window
        self.task = None
        self.rows = []
        layout = QVBoxLayout(self)
        note = QLabel("Выберите путь сверху и запустите отдельный поиск. Файлы одинакового размера "
                      "сравниваются по SHA-256. Оставьте хотя бы одну копию в каждой группе.")
        if temporary:
            note.setText("Кандидаты по возрасту и расширению — .tmp, .temp, .part и .crdownload. "
                         "Проверьте файлы вручную, особенно незавершённые загрузки.")
        note.setWordWrap(True)
        layout.addWidget(note)
        line = QHBoxLayout()
        layout.addLayout(line)
        self.limit = QSpinBox()
        self.limit.setRange(0, 999999)
        self.limit.setValue(1)
        self.limit.setPrefix("От ")
        self.limit.setSuffix(" МиБ")
        if temporary:
            self.limit.setRange(1, 3650)
            self.limit.setValue(7)
            self.limit.setPrefix("Старше ")
            self.limit.setSuffix(" дн.")
        self.limit.setMinimumWidth(155)
        line.addWidget(self.limit)
        self.title = "Найти временные файлы" if temporary else "Найти дубликаты"
        self.start = PixelButton(self.title, "scan")
        self.start.clicked.connect(self.search)
        line.addWidget(self.start)
        line.addStretch()
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.table = grid("Путь", "Тип" if temporary else "Группа", "Размер")
        context(self.table)
        layout.addWidget(self.table)
        self.trash = PixelButton("Переместить выбранное в корзину", "trash")
        self.trash.clicked.connect(self.confirm)
        layout.addWidget(self.trash)
        self.reset()

    def reset(self):
        self.table.clear()
        self.rows = []
        self.trash.setEnabled(False)
        self.status.clear()

    def launch(self, job, finish):
        self.task = Task(job)
        self.host.review_task = self.task
        for widget in (self.host.action, self.host.path, self.host.choose, self.host.cleanup,
                       self.host.nav, self.limit, self.trash, self.table):
            widget.setEnabled(False)
        self.start.setText("Остановить")
        self.task.progress.connect(self.stats)
        self.done = finish
        self.task.finished.connect(self.finish)
        self.host.skyline.set_driving(True)
        self.task.start()

    def stats(self, count, total):
        self.status.setText(f"Проверка файлов   ·   Просмотрено файлов — {count}")

    def finish(self):
        self.host.skyline.set_driving(False)
        task = self.task
        self.task = self.host.review_task = None
        task.deleteLater()
        if self.host.closing:
            self.host.close()
            return
        for widget in (self.host.action, self.host.path, self.host.choose, self.host.cleanup,
                       self.host.nav, self.limit, self.table):
            widget.setEnabled(True)
        self.start.setText(self.title)
        self.trash.setEnabled(bool(self.rows))
        if task.error or task.isInterruptionRequested():
            self.status.setText(task.error or "Остановлено")
        else:
            self.done(task.result)

    def search(self):
        if self.task:
            self.task.requestInterruption()
            return
        self.reset()
        text = self.host.path.currentText().strip()
        if not text:
            self.status.setText("Укажите путь")
            return
        if len(text) == 2 and text.endswith(":"):
            text += "/"
        self.root = Path(text).absolute()
        self.status.setText("Проверка файлов…")
        value = self.limit.value() * (1 if self.temporary else 1024**2)
        search = stale if self.temporary else find
        self.launch(lambda stop, progress: search(self.root, value, stop, progress), self.display)

    def display(self, result):
        self.rows, errors = result
        groups = {}
        for path, token, group, key in self.rows:
            groups[group] = token[2]
            item = QTreeWidgetItem(self.table, [str(path), group if self.temporary else f"№ {group}", human(token[2])])
            item.setToolTip(0, str(path))
            item.setCheckState(0, Qt.Unchecked)
        extra = sum(row[1][2] for row in self.rows) - sum(groups.values())
        self.status.setText(f"Групп — {len(groups)}    ·    Лишние копии — {human(extra)}    ·    Пропусков и ошибок — {errors}")
        if self.temporary:
            size = human(sum(r[1][2] for r in self.rows))
            self.status.setText(f"Файлов — {len(self.rows)}    ·    Объём — {size}    ·    Пропусков и ошибок — {errors}")
        self.trash.setEnabled(bool(self.rows))

    def confirm(self):
        self.selected = {row[0] for i, row in enumerate(self.rows)
                         if self.table.topLevelItem(i).checkState(0) == Qt.Checked}
        if not self.selected:
            self.status.setText("Сначала отметьте файлы.")
            return
        box = QMessageBox(QMessageBox.Warning, "CheckSpace", "", QMessageBox.Yes | QMessageBox.No, self)
        box.setTextFormat(Qt.PlainText)
        box.setText(f"Переместить в корзину файлов — {len(self.selected)}? Проверьте пути в подробностях.")
        box.setDetailedText("\n".join(map(str, sorted(self.selected))))
        box.setDefaultButton(QMessageBox.No)
        if box.exec() == QMessageBox.Yes:
            if self.temporary:
                self.move(None)
                return
            self.status.setText("Повторная проверка…")
            self.launch(lambda stop, progress: verify(self.root, self.rows, self.selected, stop),
                        self.move)

    def move(self, keep):
        moved = 0
        for path, token, group, key in self.rows:
            if path not in self.selected:
                continue
            try:
                if keep is not None:
                    survivor, saved = keep[group]
                    if inspect(self.root, survivor) != saved:
                        continue
                if inspect(self.root, path) == token and QFile(str(path)).moveToTrash():
                    moved += 1
            except (OSError, ValueError, RuntimeError):
                continue
        QMessageBox.information(self, "CheckSpace", f"Перемещено — {moved}. Пропущено — {len(self.selected)-moved}.")
        self.host.path.setCurrentText(str(self.root))
        self.host.toggle()
