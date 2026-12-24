"""持久化仓储测试：读写、容错、原子更新。"""
import json
import tempfile
import unittest
import os
from unittest.mock import patch
from zipfile import ZipFile

import main
from backend.services.haofang_service import HaoFangService
from pathlib import Path

from backend.models.entities import Unit
from backend.repositories.json_store import JsonStore, DataError, Repository


class TestJsonStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "units.json"
        self.store = JsonStore(self.path, Unit)

    def tearDown(self):
        self.tmp.cleanup()

    def _unit(self, uid="U001"):
        return Unit(uid, "P001", "B1", "L001", "1栋", 3, "301",
                    "南", 11000, 1100000)

    def test_load_missing_returns_empty(self):
        self.assertEqual(self.store.load_all(), [])

    def test_save_and_load(self):
        u = self._unit()
        self.store.save_all([u])
        rows = self.store.load_all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].room_no, "301")

    def test_corrupt_never_becomes_empty_or_overwritten(self):
        for raw in (b"", b"[{", b"{}", b"[null]", b"[{}]", bytes([255])):
            with self.subTest(raw=raw):
                self.path.write_bytes(raw)
                with self.assertRaises(DataError):
                    self.store.upsert(self._unit())
                self.assertEqual(self.path.read_bytes(), raw)

    def test_replace_failure_preserves_original(self):
        self.store.save_all([self._unit()])
        before = self.path.read_bytes()
        with patch("os.replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            self.store.save_all([])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.path.parent.glob(".tmp_*")), [])

    def test_find(self):
        self.store.save_all([self._unit(), self._unit("U002")])
        self.assertIsNotNone(self.store.find("U002"))
        self.assertIsNone(self.store.find("U999"))

    def test_upsert_insert_and_update(self):
        u = self._unit()
        self.store.upsert(u)
        u.status = "已认购"
        u.sold = True
        self.store.upsert(u)
        rows = self.store.load_all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].status, "已认购")
        self.assertTrue(rows[0].sold)

    def test_remove(self):
        self.store.save_all([self._unit(), self._unit("U002")])
        self.assertTrue(self.store.remove("U001"))
        self.assertFalse(self.store.remove("U001"))  # 第二次删除应返回 False
        self.assertEqual(len(self.store.load_all()), 1)

    def test_save_is_valid_json(self):
        self.store.save_all([self._unit()])
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertIsInstance(data, list)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = Repository.at(self.root / "data")
        self.service = HaoFangService(self.repo)
        self.zip = self.root / "snapshot.zip"

    def contents(self):
        return {s.path.name: s.path.read_bytes() for s in self.repo.stores if s.path.exists()}

    def test_startup(self):
        with patch.object(main, "HaoFangService", return_value=self.service), patch.object(main, "serve") as serve:
            self.assertTrue(self.repo.is_new())
            self.assertEqual(main.main(["--no-browser"]), 0)
            self.assertGreater(self.repo.warm_up()["units"], 0)
            for s in self.repo.stores:
                s.save_all([])
            self.assertEqual(main.main(["--no-browser"]), 0)
            self.assertFalse(any(self.repo.warm_up().values()))
            self.repo.units.path.unlink()
            before = self.contents()
            self.assertEqual(main.main(["--no-browser"]), 1)
            self.assertEqual(self.contents(), before)
            self.repo.units.path.write_bytes(b"[")
            self.assertEqual(main.main(["--no-browser"]), 1)
            self.assertEqual(self.repo.units.path.read_bytes(), b"[")
            self.assertEqual(serve.call_count, 2)

    def test_restore_works_with_missing_and_truncated_files(self):
        self.service.seed()
        before = self.contents()
        counts = self.repo.backup(self.zip)
        self.assertEqual(counts, self.repo.verify(self.zip))
        with self.assertRaises(FileExistsError):
            self.repo.backup(self.zip)
        self.repo.projects.path.write_bytes(b"[")
        self.repo.appointments.path.unlink()
        reopened = Repository.at(self.root / "data")
        with self.assertRaises(DataError):
            reopened.appointments.load_all()
        self.assertEqual(reopened.restore(self.zip), counts)
        self.assertEqual(reopened.warm_up(), counts)
        self.assertEqual(self.contents(), before)

    def test_invalid_backup_rejected_before_first_write(self):
        self.service.seed()
        snapshot = self.contents()
        self.repo.projects.save_all([])
        before = self.contents()
        for bad in (None, b"[", b"{}", b'[{"id": 1, "unit_id": null, "owner": "x"}]'):
            with ZipFile(self.zip, "w") as archive:
                for name, raw in snapshot.items():
                    if name != "favorites.json":
                        archive.writestr(name, raw)
                if bad is not None:
                    archive.writestr("favorites.json", bad)
            with self.assertRaises(DataError):
                self.repo.restore(self.zip)
            self.assertEqual(self.contents(), before)
        self.zip.write_bytes(self.zip.read_bytes()[:-20])
        with self.assertRaises(DataError):
            self.repo.restore(self.zip)
        self.assertEqual(self.contents(), before)

    def test_restore_rolls_back_prior_replacements(self):
        self.service.seed()
        self.repo.backup(self.zip)
        self.repo.projects.path.unlink()
        self.repo.buildings.save_all([])
        self.repo.units.save_all([])
        before = self.contents()
        replace = os.replace

        def fail_units(src, dst):
            if dst == self.repo.units.path:
                raise PermissionError
            replace(src, dst)

        with patch("os.replace", side_effect=fail_units), self.assertRaises(PermissionError):
            self.repo.restore(self.zip)
        self.assertEqual(self.contents(), before)


if __name__ == "__main__":
    unittest.main()
