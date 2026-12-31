from review_ui import Review
from PySide6.QtCore import QSettings, QStandardPaths
from PySide6.QtWidgets import QListWidget, QCheckBox
from insights import save, candidates
from panels import Overview, History, Cleanup, Folders, context
from treemap import Map
import os
import sys
from pathlib import Path

from PySide6.QtCore import QDir, QThread, QUrl, Signal, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QProgressBar, QPushButton, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)
from scan import Cancelled, human, scan


class Worker(QThread):
    progress = Signal(int, object)

    def __init__(self, path, database):
        self.database = database
        super().__init__()
        self.path = path
        self.result = None
        self.message = "Сканирование отменено"

    def run(self):
        try:
            self.result = scan(self.path, limit=100, collect=True, update=self.progress.emit,
                               cancelled=self.isInterruptionRequested)
            if self.isInterruptionRequested():
                self.result = None
                return
            self.dev = candidates(Path(self.path), self.result.directories)
            if self.isInterruptionRequested():
                self.result = None
                return
            self.warning = ""
            if self.database:
                try:
                    save(self.database, self.path, self.result)
                except Exception as e:
                    self.warning = f"   Снимок не сохранён — {e}"
        except Cancelled:
            pass
        except Exception as exc:
            self.result = None
            self.message = str(exc)


class Window(QWidget):
    def __init__(self, data=None):
        super().__init__()
        self.worker = None
        self.closing = False
        self.setWindowTitle("CheckSpace")
        self.resize(1170, 740)
        data = data or Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)) / "CheckSpace"
        data.mkdir(parents=True, exist_ok=True)
        self.database = data / "history.db"
        self.settings = QSettings(str(data / "preferences.ini"), QSettings.IniFormat)
        if self.settings.contains("geometry"):
            self.restoreGeometry(self.settings.value("geometry"))
        outer = QHBoxLayout(self)
        side = QVBoxLayout()
        outer.addLayout(side)
        layout = QVBoxLayout()
        outer.addLayout(layout, 1)
        layout.setContentsMargins(26, 24, 26, 20)
        layout.setSpacing(16)
        title = QLabel("CheckSpace")
        title.setStyleSheet("font-size:26px;font-weight:700")
        side.addWidget(title)
        self.nav = QListWidget()
        self.nav.setFixedWidth(196)
        side.addWidget(self.nav)
        side.addWidget(QLabel("   CheckSpace   /   0.3"))
        self.heading = QLabel()
        self.heading.setStyleSheet("font-size:24px;font-weight:600")
        layout.addWidget(self.heading)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.path = QComboBox()
        self.path.setEditable(True)
        self.path.addItems([QDir.toNativeSeparators(d.absoluteFilePath()) for d in QDir.drives()])
        self.path.setCurrentText(self.settings.value("path", str(Path.home())))
        row.addWidget(self.path, 1)
        self.choose = QPushButton("Обзор…")
        self.choose.clicked.connect(self.browse)
        row.addWidget(self.choose)
        self.action = QPushButton("Сканировать")
        self.action.setObjectName("primary")
        self.action.clicked.connect(self.toggle)
        row.addWidget(self.action)
        self.summary = QLabel("Выберите диск из списка или укажите папку")
        self.summary.setTextFormat(Qt.PlainText)
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по пути среди 100 крупнейших объектов каждой категории")
        self.search.textChanged.connect(self.filter_rows)
        layout.addWidget(self.search)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.tables = []
        for name in ("Папки", "Файлы"):
            table = QTreeWidget()
            table.setRootIsDecorated(False)
            table.setHeaderLabels(["Путь", "Размер", "Доля от общего объёма"])
            table.header().setStretchLastSection(False)
            table.header().setSectionResizeMode(0, QHeaderView.Stretch)
            table.setColumnWidth(1, 130)
            table.setColumnWidth(2, 220)
            table.setTextElideMode(Qt.ElideMiddle)
            table.itemDoubleClicked.connect(self.open_folder)
            self.tabs.addTab(table, name)
            context(table)
            self.tables.append(table)
        self.map = Map()
        self.tabs.addTab(self.map, "Карта")
        self.tabs.currentChanged.connect(lambda i: self.search.setVisible(i < 2))
        self.tip = QLabel("Двойной щелчок открывает папку. Размеры папок включают вложенные файлы.")
        layout.addWidget(self.tip)
        self.tabs.currentChanged.connect(lambda i: self.tip.setVisible(i < 2))
        self.overview = Overview(self)
        self.folders = Folders()
        self.history = History(self.database)
        self.cleanup = Cleanup(self)
        prefs = QWidget()
        controls = QVBoxLayout(prefs)
        self.record = QCheckBox("Сохранять историю сканирований на этом компьютере")
        self.record.setChecked(self.settings.value("record", True, type=bool))
        self.record.toggled.connect(lambda enabled: self.settings.setValue("record", enabled))
        controls.addWidget(self.record)
        info = QLabel(f"Снимки содержат пути и размеры папок. База данных хранится локально.\n{self.database}")
        info.setWordWrap(True)
        info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        controls.addWidget(info)
        controls.addStretch()
        for panel, name in [(self.overview, "Обзор"), (self.folders, "Дерево папок"),
                            (self.cleanup, "Dev Cleanup"), (self.history, "История"), (prefs, "Настройки")]:
            self.tabs.addTab(panel, name)
        self.tabs.tabBar().hide()
        self.review_task = None
        self.duplicates = Review(self)
        self.tabs.addTab(self.duplicates, "Дубликаты")
        self.temporary = Review(self, temporary=True)
        self.tabs.addTab(self.temporary, "Очистка")
        order = [3, 4, 2, 0, 1, 8, 9, 5, 6, 7]
        self.nav.addItems([self.tabs.tabText(i) for i in order])
        self.nav.currentRowChanged.connect(lambda i: self.tabs.setCurrentIndex(order[i]))
        self.tabs.currentChanged.connect(lambda i: self.nav.setCurrentRow(order.index(i)))
        self.tabs.currentChanged.connect(lambda i: self.heading.setText(self.tabs.tabText(i)))
        self.nav.setCurrentRow(0)
        self.setStyleSheet("""
            QWidget {background:#101621;color:#e2eaf5;font:14px 'Segoe UI'}
            QListWidget {background:#161f30;border:none;border-radius:10px;padding:7px}
            QListWidget::item {padding:14px;border-radius:7px}
            QListWidget::item:selected {background:#20463f;color:#62e1bc}
            QListWidget::item:hover {background:#26374f}
            QMenu::item:selected {background:#34435b}
            QPushButton,QComboBox,QLineEdit {background:#202d41;border:1px solid #34435b;
                border-radius:7px;padding:9px 14px}
            QComboBox QLineEdit {padding:0;border:none}
            QPushButton:hover {background:#324663}
            QPushButton#primary {background:#62e1bc;color:#09241e;font-weight:bold}
            QPushButton:disabled {color:#8191aa}
            QTabBar::tab {padding:10px 24px;color:#a4b6cf}
            QTabBar::tab:selected {color:#62e1bc;border-bottom:3px solid #62e1bc}
            QTabWidget::pane,QTreeWidget {border:none;background:#161f30}
            QHeaderView::section {background:#202d41;color:#bed0e5;border:none;
                padding:9px;text-align:left}
            QTreeWidget::indicator {width:15px;height:15px;border:1px solid #879db5;border-radius:4px;background:#162236}
            QTreeWidget::indicator:checked {background:#62e1bc;border:2px solid #286c60}
            QSpinBox {padding:8px;background:#202d41;border:1px solid #34435b;border-radius:6px}
            QTreeWidget::item {height:38px;padding-left:7px;border-bottom:1px solid #233047}
            QTreeWidget::item:selected {background:#304766}
            QProgressBar {margin:9px 15px;background:#25364e;border:none;
                border-radius:4px;text-align:center;color:white}
            QProgressBar::chunk {background:#167e70;border-radius:4px}
        """)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, "Выберите папку")
        if path:
            self.path.setCurrentText(QDir.toNativeSeparators(path))

    def toggle(self):
        if self.worker:
            self.worker.requestInterruption()
            self.action.setEnabled(False)
            self.summary.setText("Остановка…")
            return
        path = self.path.currentText().strip()
        if not path:
            self.summary.setText("Укажите путь")
            return
        if os.name == "nt" and len(path) == 2 and path.endswith(":"):
            path += os.sep
        self.search.clear()
        path = os.path.abspath(path)
        self.settings.setValue("path", path)
        self.duplicates.reset()
        self.temporary.reset()
        self.temporary.setEnabled(False)
        self.duplicates.setEnabled(False)
        self.cleanup.display(None, [])
        self.folders.clear()
        self.overview.display("Сканирование…", {})
        self.map.reset()
        for table in self.tables:
            table.clear()
        self.record.setEnabled(False)
        self.path.setEnabled(False)
        self.choose.setEnabled(False)
        self.action.setText("Остановить")
        self.summary.setText("Сканирование…")
        self.worker = Worker(path, self.database if self.record.isChecked() else None)
        self.worker.progress.connect(self.stats)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def stats(self, count, total, extra=""):
        self.summary.setText(f"Файлов — {count:,}     •     Объём — {human(total)}{extra}")

    def finish(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        if self.closing:
            self.close()
            return
        self.action.setText("Сканировать")
        for widget in (self.action, self.path, self.choose, self.record):
            widget.setEnabled(True)
        self.duplicates.setEnabled(True)
        self.temporary.setEnabled(True)
        report = worker.result
        if report is None:
            self.overview.display("Нет результатов", {})
            self.summary.setText(worker.message)
            return
        self.stats(report.count, report.total,
                   f"     •     Ошибок — {report.errors}     •     Пропущено ссылок и точек обработки — {report.links}")
        for table, rows in zip(self.tables, (report.folders, report.files)):
            for size, path in rows:
                item = QTreeWidgetItem(table, [path, human(size)])
                item.setToolTip(0, path)
                bar = QProgressBar()
                bar.setRange(0, 1000)
                share = size * 100 / max(1, report.total)
                bar.setValue(round(share * 10))
                bar.setFormat(f"{share:.1f}%")
                table.setItemWidget(item, 2, bar)
        self.map.reset(worker.path, report.tree, report.total)
        self.overview.display(worker.path, report.types)
        self.folders.display(worker.path, report)
        self.cleanup.display(Path(worker.path), worker.dev)
        self.history.reload()
        self.summary.setText(self.summary.text() + worker.warning)
        self.tabs.setCurrentIndex(3)
        self.filter_rows()

    def filter_rows(self):
        query = self.search.text().casefold()
        for table in self.tables:
            for i in range(table.topLevelItemCount()):
                item = table.topLevelItem(i)
                item.setHidden(query not in item.text(0).casefold())

    def open_folder(self, item, column):
        path = Path(item.text(0))
        if self.tabs.currentIndex() == 1:
            path = path.parent
        if path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def closeEvent(self, event):
        if self.review_task:
            self.closing = True
            self.review_task.requestInterruption()
            event.ignore()
            return
        if self.worker:
            self.closing = True
            self.worker.requestInterruption()
            event.ignore()
        else:
            self.settings.setValue("geometry", self.saveGeometry())
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Window()
    window.show()
    sys.exit(app.exec())
