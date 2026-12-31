import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QElapsedTimer
from gui import QApplication, Window


class GuiTest(unittest.TestCase):
    def test_scan(self):
        app = QApplication.instance() or QApplication([])
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        window = Window(Path(data.name))
        window.show()
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root, "Данные")
            folder.mkdir()
            (folder / "test.bin").write_bytes(bytes(2048))
            window.path.setCurrentText(root)
            window.action.click()
            timer = QElapsedTimer()
            timer.start()
            while window.worker and timer.elapsed() < 10000:
                app.processEvents()
            self.assertIsNone(window.worker)
            for table in window.tables:
                self.assertEqual(table.topLevelItem(0).text(1), "2.00 KiB")
            app.processEvents()
            window.tabs.setCurrentIndex(2)
            app.processEvents()
            panel = window.map
            self.assertEqual(panel.canvas.items, [(2048, "Данные", True)])
            from PySide6.QtTest import QTest
            from PySide6.QtCore import Qt
            QTest.mouseClick(panel.canvas, Qt.LeftButton)
            self.assertEqual(panel.canvas.items, [(2048, "test.bin", False)])
            panel.back.click()
            self.assertEqual(len(panel.history), 1)
            window.tabs.setCurrentIndex(0)
            window.search.setText("test.bin")
            self.assertTrue(window.tables[0].topLevelItem(0).isHidden())
            self.assertFalse(window.tables[1].topLevelItem(0).isHidden())
        window.close()

    def test_area(self):
        from treemap import partition, QRectF
        tiles = list(partition([(n, str(n), False) for n in (6, 3, 1)], QRectF(0, 0, 100, 50)))
        for rect, item in tiles:
            self.assertAlmostEqual(rect.width() * rect.height(), item[0] * 500)
