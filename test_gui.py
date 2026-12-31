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

    def test_review_confirmation(self):
        from unittest.mock import patch
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "sample"
            folder.mkdir()
            for name in ("first", "second"):
                (folder / name).write_bytes(b"copy")
            window = Window(root / "settings")
            window.path.setCurrentText(str(folder))
            panel = window.duplicates
            window.tabs.setCurrentWidget(panel)
            panel.limit.setValue(0)

            def wait():
                timer = QElapsedTimer()
                timer.start()
                while (panel.task or window.worker) and timer.elapsed() < 10000:
                    app.processEvents()
                self.assertIsNone(panel.task)
                self.assertIsNone(window.worker)

            panel.search()
            wait()
            self.assertEqual(len(panel.rows), 2)
            panel.table.topLevelItem(0).setCheckState(0, Qt.Checked)
            with patch("review_ui.QFile") as trash, patch.object(QMessageBox, "information"):
                with patch.object(QMessageBox, "exec", return_value=QMessageBox.No):
                    panel.confirm()
                trash.assert_not_called()
                with patch.object(QMessageBox, "exec", return_value=QMessageBox.Yes):
                    panel.confirm()
                    wait()
                trash.assert_called_once_with(str(folder / "first"))
                trash.return_value.moveToTrash.assert_called_once()
            window.close()

    def test_drive_cards(self):
        from unittest.mock import Mock, patch
        from PySide6.QtCore import QFileInfo, Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QComboBox, QProgressBar
        from panels import DriveCard, DriveStrip
        app = QApplication.instance() or QApplication([])
        host = Mock()
        host.path = QComboBox()
        host.path.setEditable(True)
        drives = [QFileInfo(letter + ":/") for letter in "CDE"]
        volumes = []
        for letter in "CDE":
            volume = Mock()
            volume.rootPath.return_value = letter + ":/"
            volume.bytesAvailable.return_value = 45
            volume.bytesTotal.return_value = 100
            volumes.append(volume)
        with patch("panels.QDir.drives", return_value=drives), patch("panels.QStorageInfo", side_effect=volumes):
            strip = DriveStrip(host)
        strip.resize(1100, strip.height())
        strip.show()
        app.processEvents()
        card = strip.findChildren(DriveCard)[1]
        bar = card.findChild(QProgressBar)
        self.assertEqual(bar.value(), 550)
        self.assertEqual(strip.height(), card.height())
        QTest.mouseClick(card, Qt.LeftButton, pos=bar.geometry().center())
        self.assertEqual(host.path.currentText(), "D:/")
        strip.resize(430, strip.height())
        app.processEvents()
        self.assertTrue(strip.horizontalScrollBar().isVisible())
        self.assertGreaterEqual(strip.viewport().height(), card.height())
        strip.close()

    def test_theme_switch_and_restore(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            window = Window(Path(tmp))
            window.overview.display("test", {".txt": 42})
            for key in ("graphite", "siam", "amber", "light"):
                window.theme.setCurrentIndex(window.theme.findData(key))
                app.processEvents()
                self.assertEqual(window.settings.value("theme"), key)
                self.assertEqual(window.skyline.isHidden(), key != "siam")
                self.assertEqual(window.flower.isHidden(), key != "siam")
                self.assertEqual(window.action.pixel_theme is not None, key == "siam")
                self.assertTrue(all(not window.nav.item(i).icon().isNull() for i in range(window.nav.count())))
                self.assertEqual(window.overview.legend.topLevelItem(0).foreground(0).color().name(),
                                 window.overview.ring.colors[0])
                self.assertEqual(window.overview.ring.values, [42])
            window.close()
            restored = Window(Path(tmp))
            self.assertEqual(restored.theme.currentData(), "light")
            restored.close()

    def test_thailand_animation(self):
        from siam import PERIOD, journey
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            window = Window(Path(tmp))
            window.theme.setCurrentIndex(window.theme.findData("siam"))
            window.show()
            app.processEvents()
            street = window.skyline
            self.assertTrue(street.timer.isActive())
            window.path.setCurrentText(tmp)
            window.toggle()
            self.assertTrue(street.driving)
            window.worker.wait(5000)
            app.processEvents()
            self.assertFalse(street.driving)
            self.assertEqual([journey(t)[1] for t in (0, 54, 108, 162, PERIOD)], [0, 1, 2, 3, 0])
            window.theme.setCurrentIndex(window.theme.findData("graphite"))
            self.assertFalse(street.timer.isActive())
            window.close()

    def test_alternating_rides(self):
        from siam import PERIOD, passenger_state, WalkingStreet
        app = QApplication.instance() or QApplication([])
        self.assertEqual(passenger_state(49), "waiting")
        self.assertEqual(passenger_state(77), "late")
        self.assertEqual(passenger_state(PERIOD + 77), "standing")
        self.assertEqual(passenger_state(2 * PERIOD + 77), "late")
        street = WalkingStreet()
        street.set_driving(True)
        street.set_driving(False)
        street.set_driving(True)
        self.assertEqual(passenger_state(77, street.first_trip), "standing")
        street.close()
