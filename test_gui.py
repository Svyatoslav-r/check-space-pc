import tempfile
import unittest
from pathlib import Path

from PySide6.QtCore import QElapsedTimer
from gui import QApplication, Window


class GuiTest(unittest.TestCase):
    def test_scan(self):
        app = QApplication.instance() or QApplication([])
        window = Window()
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
            window.search.setText("test.bin")
            self.assertTrue(window.tables[0].topLevelItem(0).isHidden())
            self.assertFalse(window.tables[1].topLevelItem(0).isHidden())
        window.close()
