"""持久化仓储测试：读写、容错、原子更新。"""
import json
import tempfile
import unittest
from pathlib import Path

from backend.models.entities import Unit
from backend.repositories.json_store import JsonStore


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

    def test_load_corrupt_returns_empty(self):
        self.path.write_text("{corrupted!!", encoding="utf-8")
        self.assertEqual(self.store.load_all(), [])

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


if __name__ == "__main__":
    unittest.main()
