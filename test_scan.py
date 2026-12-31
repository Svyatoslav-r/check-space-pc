import tempfile
import unittest
from pathlib import Path
from scan import scan


class ScanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        nested = self.root / "папка" / "nested"
        nested.mkdir(parents=True)
        (nested / "a").write_bytes(b"1234")
        (nested.parent / "b").write_bytes(b"123")
        (self.root / "other").mkdir()
        (self.root / "other" / "c").write_bytes(b"12345")

    def test_totals(self):
        r = scan(self.root)
        self.assertEqual((r.total, r.count), (12, 3))
        self.assertEqual([size for size, _ in r.folders], [7, 5, 4])

    def test_threshold_after_summing(self):
        r = scan(self.root, limit=1, minimum=5)
        self.assertEqual(r.folders, [(7, str(self.root / "папка"))])
        self.assertEqual(r.files, [(5, str(self.root / "other" / "c"))])

    def test_cycle(self):
        try:
            (self.root / "loop").symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        r = scan(self.root)
        self.assertEqual((r.links, r.total), (1, 12))

    def test_invalid_root(self):
        with self.assertRaises(OSError):
            scan(self.root / "missing")
