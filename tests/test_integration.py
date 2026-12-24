"""业务服务与 HTTP 接口集成测试（不实际监听端口，直接调用处理函数）。"""
import unittest

from backend.api import server
from backend.seed import build_seed_data


class ServiceFixture(unittest.TestCase):
    """基于内存数据的端到端业务流测试。"""

    @classmethod
    def setUpClass(cls):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from backend.repositories.json_store import Repository
        from backend.services.haofang_service import HaoFangService
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.svc = HaoFangService(Repository.at(Path(tmp.name)))
        cls.svc.seed()


class TestServiceIntegration(ServiceFixture):
    def test_seed_scale(self):
        self.assertGreater(len(self.svc.list_projects()), 0)
        res = self.svc.list_units(page_size=50)
        self.assertGreater(res["total"], 100)

    def test_unit_query_filters(self):
        res = self.svc.list_units(status="在售", bedrooms=4, page_size=20)
        for it in res["items"]:
            self.assertEqual(it["layout"]["bedrooms"], 4)
            self.assertEqual(it["unit"]["status"], "在售")

    def test_sort_orders(self):
        asc = self.svc.list_units(sort_by="price", order="asc", page_size=10)
        desc = self.svc.list_units(sort_by="price", order="desc", page_size=10)
        pa = [it["unit"]["total_price"] for it in asc["items"]]
        pd = [it["unit"]["total_price"] for it in desc["items"]]
        self.assertEqual(pa, sorted(pa))
        self.assertEqual(pd, sorted(pd, reverse=True))

    def test_rank_desc(self):
        rows = self.svc.rank_layouts(10)
        scores = [r["score"] for r in rows]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_evaluation_via_service(self):
        lay = self.svc.list_layouts()[0]
        r = self.svc.evaluate_layout(lay["id"])
        self.assertIn("total", r)
        self.assertEqual(len(r["dimensions"]), 6)

    def test_compare_via_service(self):
        lays = self.svc.list_layouts()[:3]
        res = self.svc.compare_layouts([l["id"] for l in lays])
        self.assertEqual(len(res["layouts"]), 3)
        self.assertIn("选房建议", res["report_text"])

    def test_advisor_flow(self):
        res = self.svc.advise({"family": "二孩家庭", "budget_min": 80,
                               "budget_max": 200, "prefer_orientation": "南",
                               "floor_pref": "不限"}, top_n=6)
        self.assertGreater(len(res["recommendations"]), 0)

    def test_favorite_flow(self):
        unit = self.svc.list_units(status="在售", page_size=1)["items"][0]["unit"]
        r1 = self.svc.add_favorite(unit["id"], "tester")
        self.assertTrue(r1["ok"])
        r2 = self.svc.add_favorite(unit["id"], "tester")
        self.assertTrue(r2["duplicated"])
        favs = self.svc.list_favorites("tester")
        self.assertTrue(any(f["unit"]["id"] == unit["id"] for f in favs))
        self.svc.remove_favorite(unit["id"], "tester")
        favs = self.svc.list_favorites("tester")
        self.assertFalse(any(f["unit"]["id"] == unit["id"] for f in favs))

    @staticmethod
    def _future_visit_time(days=3):
        from datetime import datetime, timedelta
        dt = (datetime.now() + timedelta(days=days)).replace(
            hour=10, minute=0, second=0, microsecond=0)
        return dt.strftime("%Y-%m-%d %H:%M")

    def test_appointment_flow(self):
        unit = self.svc.list_units(status="在售", page_size=1)["items"][0]["unit"]
        visit = self._future_visit_time()
        r = self.svc.create_appointment({
            "unit_id": unit["id"], "visitor_name": "测试用户",
            "phone": "13800138000", "visit_time": visit,
            "remark": "集成测试",
        })
        self.assertTrue(r["ok"])
        aid = r["appointment"]["id"]
        self.assertIn("2 小时内", r["appointment"]["notify"])
        up = self.svc.update_appointment(aid, "已确认")
        self.assertEqual(up["appointment"]["status"], "已确认")
        # 非法手机号
        bad = self.svc.create_appointment({
            "unit_id": unit["id"], "visitor_name": "测试",
            "phone": "12345", "visit_time": visit,
        })
        self.assertIn("error", bad)

    def test_overview_consistency(self):
        ov = self.svc.overview()
        self.assertEqual(ov["unit_count"],
                         sum(ov["by_status"].values()))


class TestApiRouting(ServiceFixture):
    """直接调用 HTTP 处理函数，验证路由与响应结构。"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.router = server.Router(cls.svc, server.MODULES)

    def call(self, path, query=None, body=None):
        return self.router.dispatch("POST" if body is not None else "GET",
                                    "/api/" + path, query or {}, body or {})

    def test_health(self):
        code, p = self.call("health")
        self.assertEqual(code, 200)
        self.assertTrue(p["ok"])

    def test_meta(self):
        code, p = self.call("meta")
        self.assertEqual(code, 200)
        d = p["data"]
        self.assertIn("projects", d)
        self.assertIn("rules", d)
        self.assertEqual(len(d["rules"]["evaluator"]["dimensions"]), 6)

    def test_units_pagination(self):
        code, p = self.call("units", query={"page": "2", "page_size": "5"})
        d = p["data"]
        self.assertEqual(code, 200)
        self.assertLessEqual(len(d["items"]), 5)
        self.assertEqual(d["page"], 2)

    def test_compare_requires_ids(self):
        code, p = self.call("layouts/compare", body={"layout_ids": []})
        self.assertEqual(code, 400)

    def test_appointment_bad_phone(self):
        unit = self.svc.list_units(
            status="在售", page_size=1)["items"][0]["unit"]
        code, p = self.call("appointments", body={
            "unit_id": unit["id"], "visitor_name": "路由测试",
            "phone": "abc", "visit_time": "2026-10-09 09:00",
        })
        self.assertEqual(code, 400)

    def test_404_unit(self):
        code, p = self.call("units/NOPE")
        self.assertEqual(code, 404)


if __name__ == "__main__":
    unittest.main()
