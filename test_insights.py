import tempfile
import unittest
from pathlib import Path

from insights import candidates, changes, history, identity, save
from scan import scan


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.db = self.root / "db"
        self.project = self.root / "project"
        self.modules = self.project / "node_modules"
        self.modules.mkdir(parents=True)
        (self.modules / "one.JS").write_bytes(b"123")

    def test_comparison(self):
        first = scan(self.project, collect=True)
        self.assertEqual(first.types, {".js": 3})
        before = save(self.db, str(self.project), first)
        (self.modules / "two.js").write_bytes(b"4567")
        after = save(self.db, str(self.project), scan(self.project, collect=True))
        self.assertEqual(history(self.db)[0][3], 7)
        self.assertEqual(changes(self.db, after, before), [(str(self.modules), 3, 7)])
        self.modules.rename(self.project / "build")
        last = save(self.db, str(self.project), scan(self.project, collect=True))
        self.assertCountEqual(changes(self.db, last, after),
                              [(str(self.modules), 7, None), (str(self.project / "build"), None, 7)])

    def test_cleanup_boundaries(self):
        found = candidates(self.project, scan(self.project, collect=True).directories)
        self.assertEqual(found[0][:3], (3, self.modules, "node_modules"))
        self.assertIsNotNone(found[0][-1])
        self.assertIsNone(identity(self.modules, self.modules))
        self.assertIsNone(identity(self.root / "other", self.modules))
        self.modules.rename(self.project / "bin")
        self.assertIsNone(identity(self.project, self.project / "bin"))
        self.assertIsNone(identity(self.project, self.modules))
