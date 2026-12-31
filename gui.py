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

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.result = None
        self.message = "Сканирование отменено"

    def run(self):
        try:
            self.result = scan(self.path, limit=100, collect=True, update=self.progress.emit,
                               cancelled=self.isInterruptionRequested)
        except Cancelled:
            pass
        except Exception as exc:
            self.message = str(exc)


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.closing = False
        self.setWindowTitle("CheckSpace")
        self.resize(980, 660)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 20)
        layout.setSpacing(16)
        title = QLabel("CheckSpace")
        title.setStyleSheet("font-size:26px;font-weight:700")
        layout.addWidget(title)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.path = QComboBox()
        self.path.setEditable(True)
        self.path.addItems([QDir.toNativeSeparators(d.absoluteFilePath()) for d in QDir.drives()])
        self.path.setCurrentText(str(Path.home()))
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
            self.tables.append(table)
        self.map = Map()
        self.tabs.addTab(self.map, "Карта")
        self.tabs.currentChanged.connect(lambda i: self.search.setVisible(i != 2))
        self.tip = QLabel("Двойной щелчок открывает папку. Размеры папок включают вложенные файлы.")
        layout.addWidget(self.tip)
        self.tabs.currentChanged.connect(lambda i: self.tip.setVisible(i != 2))
        self.setStyleSheet("""
            QWidget {background:#101621;color:#e2eaf5;font:14px 'Segoe UI'}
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
        self.map.reset()
        for table in self.tables:
            table.clear()
        self.path.setEnabled(False)
        self.choose.setEnabled(False)
        self.action.setText("Остановить")
        self.summary.setText("Сканирование…")
        self.worker = Worker(os.path.abspath(path))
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
        for widget in (self.action, self.path, self.choose):
            widget.setEnabled(True)
        report = worker.result
        if report is None:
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
        self.tabs.setCurrentIndex(2)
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
        if self.worker:
            self.closing = True
            self.worker.requestInterruption()
            event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Window()
    window.show()
    sys.exit(app.exec())
