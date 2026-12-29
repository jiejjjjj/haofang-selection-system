"""使用临时数据和回环地址验证 HTTP 协议、路由与资源目录。"""
import json
import tempfile
import threading
import unittest
import urllib.parse
from http.client import HTTPConnection
from pathlib import Path

from backend import config
from backend.api.server import serve
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cls.data = root / "data"
        frontend = root / "frontend"
        frontend.mkdir()
        for name in ("index.html", "main.js", "style.css", "logo.svg"):
            (frontend / name).write_text("test", encoding="utf-8")
        (root / "outside.txt").write_text("outside", encoding="utf-8")
        service = HaoFangService(Repository.at(cls.data))
        service.seed()
        cls.http = serve("127.0.0.1", 0, service=service, frontend=frontend)
        thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.http.shutdown)

    def request(self, path, method="GET", body=None, status=200):
        conn = HTTPConnection("127.0.0.1", self.http.server_port, timeout=5)
        try:
            raw = json.dumps(body) if isinstance(body, dict) else body
            conn.request(method, path, raw, {"Content-Type": "application/json"})
            res = conn.getresponse()
            data = res.read()
            self.assertEqual(res.status, status, data[:200])
            if not path.startswith("/api/") and status == 200:
                return data
            doc = json.loads(data)
            self.assertEqual(doc["ok"], doc["success"])
            self.assertEqual(doc["success"], status == 200)
            if status != 200:
                self.assertEqual(doc["code"], status * 100 + 1)
                self.assertTrue(doc["message"])
                self.assertEqual(doc["error"], doc["message"])
                self.assertIsNone(doc["data"])
            return doc["data"]
        finally:
            conn.close()

    def test_intentions_and_notification_routes(self):
        units = self.request("/api/units?status=" + urllib.parse.quote("在售"))
        uid = units["items"][0]["unit"]["id"]
        path = "/api/intentions/" + uid
        self.assertEqual(self.request("/api/intentions"), [])
        first = self.request(path, "PUT", {})
        self.assertEqual(first, self.request(path, "PUT", {}))
        self.assertEqual(self.request("/api/intentions")[0]["id"], uid)
        self.assertEqual(self.request(path, "DELETE")["intent_at"], 0)
        self.assertEqual(self.request("/api/intentions"), [])
        self.request("/api/intentions/missing", "PUT", {}, status=400)
        self.assertIsInstance(self.request("/api/notifications"), list)

    def test_static_boundary(self):
        for path in ("/", "/main.js", "/style.css", "/logo.svg"):
            self.assertEqual(self.request(path), b"test")
        for path in ("/../outside.txt", "/%2e%2e/outside.txt", "/..%5coutside.txt"):
            self.request(path, status=403)
        self.request("/absent.png", status=404)

    def test_pagination(self):
        default = self.request("/api/units")
        self.assertEqual((default["page"], default["page_size"]), (1, config.PAGE_SIZE))
        second = self.request("/api/units?page=2&page_size=7")
        self.assertEqual(second["total"], default["total"])
        self.assertEqual(second["pages"], (default["total"] + 6) // 7)
        self.assertEqual(len(second["items"]), 7)
        self.assertEqual(second["page"], 2)
        for key in ("page", "page_size"):
            for bad in ("", "0", "-1", "1.5", "abc", "1&" + key + "=2"):
                with self.subTest(key=key, value=bad):
                    self.request(f"/api/units?{key}={bad}", status=400)

    def test_filtered_pages_and_ties(self):
        # 打乱存储顺序，在两个价格边界及同分组内切页。
        from dataclasses import replace
        repo = Repository.at(self.data)
        original = repo.units.load_all()
        self.addCleanup(repo.units.save_all, original)
        u = original[0]
        area = repo.layouts.find(u.layout_id).building_area
        rows = [replace(u, id=f"T{i:02}", status="在售", total_price=1000000 + (i % 3) * 10000)
                for i in reversed(range(19))]
        repo.units.save_all(rows + [
            replace(rows[0], id="X", status="锁定"),
            replace(rows[0], id="Y", project_id="other"),
            replace(rows[0], id="Z", total_price=999999),
            replace(rows[0], id="W", total_price=1020001),
        ])
        filters = dict(project_id=u.project_id, status="在售", price_min=100,
                       price_max=102, area_min=area, area_max=area, page_size=8)

        def query(**options):
            return self.request("/api/units?" + urllib.parse.urlencode({**filters, **options}))

        empty = query(area_min=area + 1, area_max=area + 2)
        self.assertEqual((empty["total"], empty["pages"], empty["items"]), (0, 0, []))
        for field in ("price", "score"):
            for order in ("asc", "desc"):
                sign = 1 if order == "asc" else -1
                expected = sorted(rows, key=lambda r: (
                    sign * r.total_price if field == "price" else 0, r.id))
                for algo in ("quick", "heap", "merge", "tim", "bubble", "insertion"):
                    with self.subTest(field=field, order=order, algo=algo):
                        ids = []
                        for page, size in enumerate((8, 8, 3, 0), 1):
                            result = query(algorithm=algo, page=page, order=order, sort_by=field)
                            self.assertEqual((result["total"], result["pages"]), (19, 3))
                            self.assertEqual(len(result["items"]), size)
                            ids.extend(r["unit"]["id"] for r in result["items"])
                        self.assertEqual(ids, [r.id for r in expected])

    def test_invalid_input(self):
        for query in ("price_min=NaN", "area_min=90&area_max=80",
                      "algorithm=other", "order=invalid", "sort_by=other"):
            self.request("/api/units?" + query, status=400)
        for body in ("{", "[]", '{"phone":123}'):
            self.request("/api/appointments", "POST", body, 400)
        self.request("/api/advisor/recommend", "POST", {"profile": [1]}, 400)
        self.request("/api/layouts/compare", "POST", {"layout_ids": [1]}, 400)
        for profile in ({"min_bedrooms": 1.5}, {"budget_min": 200, "budget_max": 100}):
            self.request("/api/advisor/recommend", "POST", {"profile": profile}, 400)
        self.request("/api/units/missing/evaluate", status=404)
        self.request("/api/unknown", status=404)

    def test_catalog_and_assessment(self):
        project = self.request("/api/projects")[0]["id"]
        self.assertEqual(self.request("/api/projects/" + project)["id"], project)
        building = self.request("/api/buildings?project_id=" + project)[0]["id"]
        self.assertTrue(self.request(f"/api/buildings/{building}/grid"))
        ids = [row["id"] for row in self.request("/api/layouts")[:2]]
        self.assertEqual(len(self.request("/api/layouts/rank?top=3")), 3)
        self.assertEqual(self.request("/api/layouts/" + ids[0])["id"], ids[0])
        self.assertTrue(self.request(f"/api/layouts/{ids[0]}/evaluate")["dimensions"])
        comparison = self.request("/api/layouts/compare", "POST", {"layout_ids": ids})
        self.assertEqual(len(comparison["reports"]), 2)
        self.assertTrue(self.request("/api/advisor/recommend", "POST", {"top_n": 2}))

    def test_write_and_reopen(self):
        rows = self.request("/api/units?status=%E5%9C%A8%E5%94%AE")["items"]
        existing = {r["unit"]["id"] for r in self.request("/api/favorites")}
        uid = next(r["unit"]["id"] for r in rows if r["unit"]["id"] not in existing)
        self.assertTrue(self.request("/api/units/" + uid))
        self.assertTrue(self.request(f"/api/units/{uid}/evaluate"))
        self.request("/api/favorites", "POST", {"unit_id": uid})
        repo = Repository.at(self.data)
        self.assertIn(uid, [f.unit_id for f in repo.favorites.for_owner("guest")])
        self.request("/api/favorites/" + uid, "DELETE")
        payload = {"unit_id": uid, "visitor_name": "测试", "phone": "13800000000",
                   "visit_time": "2099-10-10 10:00"}
        aid = self.request("/api/appointments", "POST", payload)["appointment"]["id"]
        path = "/api/appointments/" + aid
        self.request(path, "PUT", {"status": "已确认"})
        self.assertEqual(repo.appointments.find(aid).status, "已确认")
        self.assertIn(aid, [r["id"] for r in self.request("/api/appointments")])
        self.request(path, "DELETE")
        self.assertIsNone(repo.appointments.find(aid))
        self.assertTrue(self.request("/api/admin/dashboard")["overview"])

    def test_bootstrap(self):
        self.assertTrue(self.request("/api/admin/seed", "POST", {})["ok"])
        self.assertEqual(self.request("/api/health")["status"], "up")
        self.assertTrue(self.request("/api/meta")["projects"])
        self.assertTrue(self.request("/api/overview")["unit_count"])

    def test_appointment_queries(self):
        q = urllib.parse.quote
        rows = self.request("/api/appointments")
        self.assertTrue(rows)
        # 单条件：看房日期、姓名（含首尾空白）、状态
        date = rows[0]["visit_time"][:10]
        by_date = self.request("/api/appointments?visit_date=" + date)
        self.assertTrue(by_date)
        self.assertTrue(all(r["visit_time"].startswith(date) for r in by_date))
        name = rows[0]["visitor_name"]
        by_name = self.request("/api/appointments?name=" + q("  " + name + "  "))
        self.assertTrue(by_name)
        self.assertTrue(all(name in r["visitor_name"] for r in by_name))
        status = rows[0]["status"]
        by_status = self.request("/api/appointments?status=" + q(status))
        self.assertTrue(all(r["status"] == status for r in by_status))
        # 组合条件
        combo = self.request(
            "/api/appointments?status=" + q(status) + "&visit_date=" + date
            + "&name=" + q(name))
        self.assertTrue(combo)
        for r in combo:
            self.assertEqual(r["status"], status)
            self.assertTrue(r["visit_time"].startswith(date))
            self.assertIn(name, r["visitor_name"])
        # 空结果仍返回 200 与空数组
        self.assertEqual(self.request("/api/appointments?visit_date=2099-01-01"), [])
        # 清空条件恢复全部倒序列表
        self.assertEqual(len(self.request("/api/appointments?status=&visit_date=&name=")),
                         len(rows))
        # 非法日期返回 400
        for bad in ("2026-13-01", "2026-02-30", "2026/10/02", "20261002", "abc"):
            self.request("/api/appointments?visit_date=" + q(bad), status=400)
