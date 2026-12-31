import os
import tempfile
import unittest
from pathlib import Path

from review import find, verify, stale
from scan import Cancelled


def running():
    return False


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.a = self.root / "пример.tmp"
        self.b = self.root / "copy"
        for path in (self.a, self.b):
            path.write_bytes(b"hello")
        (self.root / "different").write_bytes(b"world")

    def matches(self):
        return find(self.root, 0, running, None)[0]

    def test_duplicates(self):
        rows = self.matches()
        self.assertEqual({row[0] for row in rows}, {self.a, self.b})
        self.assertEqual(verify(self.root, rows, {self.a}, running)[1][0], self.b)
        with self.assertRaises(ValueError):
            verify(self.root, rows, {self.a, self.b}, running)
        self.b.write_bytes(b"other")
        with self.assertRaises(ValueError):
            verify(self.root, rows, {self.a}, running)

    def test_hard_links(self):
        os.link(self.a, self.root / "alias")
        self.assertFalse(self.matches())

    def test_age(self):
        self.assertFalse(stale(self.root, 7, running, None)[0])
        for path in (self.a, self.b):
            os.utime(path, (1600000000, 1600000000))
        self.assertEqual([row[0] for row in stale(self.root, 7, running, None)[0]], [self.a])

    def test_cancel(self):
        with self.assertRaises(Cancelled):
            find(self.root, 0, lambda: True, None)
