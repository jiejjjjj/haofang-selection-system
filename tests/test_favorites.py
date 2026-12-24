"""收藏测试：多 owner 隔离、取消收藏、失效房源识别与接口返回。"""
import tempfile
import unittest
from pathlib import Path

from backend.api import server
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService


class FavoriteCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data_dir = Path(tmp.name)
        self.repo = Repository.at(self.data_dir)
        self.svc = HaoFangService(self.repo)
        self.svc.seed()
        self.router = server.Router(self.svc, server.MODULES)
        self.unit = self.svc.list_units(
            status="在售", page_size=1)["items"][0]["unit"]

    def call(self, method, path, query=None, body=None):
        return self.router.dispatch(method, "/api/" + path, query or {}, body or {})


class TestFavoriteOwners(FavoriteCase):
    """#10：两个 owner 收藏同一房源、取消其中一个，重新加载另一方仍保留。"""

    def test_two_owners_same_unit_cancel_one_keeps_other(self):
        uid = self.unit["id"]
        guest_before = len(self.repo.favorites.for_owner("guest"))
        a = self.svc.add_favorite(uid, "alice")
        b = self.svc.add_favorite(uid, "bob")
        self.assertTrue(a["ok"] and b["ok"])
        self.assertNotEqual(a["favorite_id"], b["favorite_id"])

        # 同一 owner 重复收藏不新增记录
        dup = self.svc.add_favorite(uid, "alice")
        self.assertTrue(dup["duplicated"])
        self.assertEqual(dup["favorite_id"], a["favorite_id"])

        reopened = Repository.at(self.data_dir)
        self.assertEqual([f.unit_id for f in reopened.favorites.for_owner("alice")], [uid])
        self.assertEqual([f.unit_id for f in reopened.favorites.for_owner("bob")], [uid])

        # 取消 alice 的收藏
        self.assertTrue(self.svc.remove_favorite(uid, "alice")["ok"])
        self.assertIn("error", self.svc.remove_favorite(uid, "alice"))

        reopened = Repository.at(self.data_dir)
        self.assertEqual(reopened.favorites.for_owner("alice"), [])
        bob_rows = reopened.favorites.for_owner("bob")
        self.assertEqual(len(bob_rows), 1)
        self.assertEqual(bob_rows[0].unit_id, uid)
        # 其他会话（演示数据 guest）的收藏不受影响
        self.assertEqual(len(reopened.favorites.for_owner("guest")), guest_before)

        # bob 重新加载收藏列表仍能看到该房源
        favs = self.svc.list_favorites("bob")
        self.assertEqual(len(favs), 1)
        self.assertEqual(favs[0]["unit"]["id"], uid)
        self.assertEqual(favs[0]["unit"]["status"], "在售")


class TestFavoriteAvailability(FavoriteCase):
    """#8：收藏后房源状态变化，重新加载仍能识别失效并取消该收藏。"""

    def test_unavailable_favorite_identified_and_removed_others_kept(self):
        guest_rows = self.svc.list_favorites("guest")
        guest_ids = {r["unit"]["id"] for r in guest_rows}
        # 选一套当前在售且尚未被演示会话收藏的房源
        candidate = next(
            it["unit"] for it in self.svc.list_units(status="在售", page_size=50)["items"]
            if it["unit"]["id"] not in guest_ids)
        uid = candidate["id"]
        self.assertTrue(self.svc.add_favorite(uid, "guest")["ok"])
        self.assertEqual(len(self.svc.list_favorites("guest")), len(guest_ids) + 1)

        # 使该房源失效（模拟收藏后状态变化）
        u = self.repo.units.find(uid)
        u.status = "已认购"
        self.repo.units.upsert(u)

        # 重新打开仓储后仍能识别失效状态
        reopened = Repository.at(self.data_dir)
        rows = self.svc.list_favorites("guest")
        row = next(r for r in rows if r["unit"]["id"] == uid)
        self.assertEqual(row["unit"]["status"], "已认购")
        self.assertIn(uid, [f.unit_id for f in reopened.favorites.for_owner("guest")])

        # 取消失效收藏后，其他收藏完好
        self.assertTrue(self.svc.remove_favorite(uid, "guest")["ok"])
        after = self.svc.list_favorites("guest")
        self.assertEqual(len(after), len(guest_ids))
        self.assertTrue(guest_ids.issubset({r["unit"]["id"] for r in after}))
        reopened = Repository.at(self.data_dir)
        self.assertEqual(len(reopened.favorites.for_owner("guest")), len(guest_ids))
        self.assertNotIn(uid, [f.unit_id for f in reopened.favorites.for_owner("guest")])


class TestFavoriteApi(FavoriteCase):
    """收藏接口返回房源状态，取消收藏后列表同步。"""

    def test_api_returns_status_and_removes(self):
        uid = self.unit["id"]
        code, p = self.call("POST", "favorites", body={"unit_id": uid})
        self.assertEqual(code, 200)
        self.assertEqual(p["data"]["favorite_id"][0], "F")

        code, p = self.call("GET", "favorites")
        self.assertEqual(code, 200)
        row = next(r for r in p["data"] if r["unit"]["id"] == uid)
        self.assertEqual(row["unit"]["status"], "在售")

        # 房源失效后，接口返回的状态同步变化
        u = self.repo.units.find(uid)
        u.status = "锁定"
        self.repo.units.upsert(u)
        code, p = self.call("GET", "favorites")
        row = next(r for r in p["data"] if r["unit"]["id"] == uid)
        self.assertEqual(row["unit"]["status"], "锁定")

        code, _ = self.call("DELETE", f"favorites/{uid}")
        self.assertEqual(code, 200)
        code, p = self.call("GET", "favorites")
        self.assertFalse(any(r["unit"]["id"] == uid for r in p["data"]))

    def test_missing_unit_and_missing_favorite(self):
        code, p = self.call("POST", "favorites", body={"unit_id": "U99999999"})
        self.assertEqual(code, 400)
        self.assertIn("房源不存在", p["message"])
        code, p = self.call("DELETE", "favorites/U99999999")
        self.assertEqual(code, 400)
        self.assertIn("未收藏", p["message"])


if __name__ == "__main__":
    unittest.main()
