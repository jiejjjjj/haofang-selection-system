"""二十套户型、旧版兼容、意向和提醒窗口。仅操作独立测试库。"""
import itertools
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from backend.models.entities import Room
from backend.repositories.json_store import Repository
from backend.seed import build_seed_data
from backend.services.haofang_service import HaoFangService


class LayoutTests(unittest.TestCase):
    def test_geometry_and_areas(self):
        layouts = build_seed_data()["layouts"]
        self.assertEqual(len(layouts), 20)
        self.assertEqual({l.name[0] for l in layouts}, set("ABCDEF"))
        for layout in layouts:
            with self.subTest(layout=layout.name):
                rooms = layout.rooms
                self.assertAlmostEqual(sum(r.w*r.h for r in rooms), layout.inner_area, places=3)
                self.assertEqual(sum(r.name in ("主卧", "次卧", "书房") for r in rooms), layout.bedrooms)
                self.assertEqual(sum(r.name == "卫生间" for r in rooms), layout.bathrooms)
                for r in rooms:
                    self.assertGreater(min(r.w, r.h), 0)
                    self.assertGreaterEqual(min(r.x, r.y), 0)
                    self.assertLessEqual(r.x + r.w, layout.width + 1e-6)
                    self.assertLessEqual(r.y + r.h, layout.depth + 1e-6)
                for a, b in itertools.combinations(rooms, 2):
                    dx = min(a.x+a.w, b.x+b.w) - max(a.x, b.x)
                    dy = min(a.y+a.h, b.y+b.h) - max(a.y, b.y)
                    self.assertLessEqual(min(dx, dy), 1e-6, (a.name, b.name))

    def test_twenty_distinct_plans(self):
        data = build_seed_data()
        layouts = data["layouts"]
        self.assertEqual(len({l.name for l in layouts}), 20)
        self.assertEqual(len({tuple((r.name, r.x, r.y, r.w, r.h) for r in l.rooms) for l in layouts}), 20)
        self.assertEqual(len(data["units"]), 780)
        self.assertEqual({l.id for l in layouts}, {u.layout_id for u in data["units"]})

    def test_room_access(self):
        from backend.floorplans import shared
        for layout in build_seed_data()["layouts"]:
            rooms = layout.rooms
            self.assertEqual(sum(r.access == -1 for r in rooms), 1)
            for i, room in enumerate(rooms):
                self.assertEqual(room.windows, len(room.facades))
                seen = set()
                while i != -1:
                    self.assertNotIn(i, seen)
                    seen.add(i)
                    r = rooms[i]
                    if r.access == -1:
                        self.assertEqual(r.name, "玄关")
                        break
                    self.assertIn(r.access, range(len(rooms)))
                    other = rooms[r.access]
                    length, side = shared(r, other)
                    self.assertGreaterEqual(length, .89)
                    self.assertEqual(side, r.door_dir)
                    if r.name == "阳台":
                        self.assertIn(other.name, ("客厅", "厨房", "餐厅"))
                    i = r.access
            if layout.bathrooms == 2:
                self.assertEqual(sum(r.name == "卫生间" and rooms[r.access].name == "主卧"
                                     for r in rooms), 1)

    def test_legacy_template_only_adapts_on_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Repository.at(Path(tmp)).layouts
            a = next(l for l in build_seed_data()["layouts"] if l.name.startswith("A户型"))
            new_rooms = a.rooms
            a.width, a.depth = 9.6, 9.3
            a.rooms = [Room("客厅", 4.0, 4.2, 0.0, 0.0, 2), Room("阳台", 4.0, 1.4, 0.0, 4.2, 1),
                       Room("餐厅", 2.6, 3.0, 4.0, 0.0, 1), Room("厨房", 2.4, 2.4, 6.6, 0.0, 1),
                       Room("主卧", 3.3, 3.6, 0.0, 5.6, 1), Room("次卧", 2.9, 3.4, 3.3, 5.9, 1),
                       Room("书房", 2.4, 3.0, 6.2, 6.3, 1), Room("卫生间", 2.0, 2.0, 6.6, 2.6),
                       Room("过道", 3.4, 1.2, 2.6, 4.4)]
            store.save_all([a])
            before = store.path.read_bytes()
            self.assertEqual(store.find(a.id).rooms, new_rooms)
            self.assertEqual(store.path.read_bytes(), before)
            a.rooms[0].w = 3.9
            store.save_all([a])
            self.assertEqual(store.find(a.id).rooms, a.rooms)


class ViewingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.service = HaoFangService(Repository.at(self.root))
        self.service.seed()

    def test_one_per_layout_is_sorted_before_pagination(self):
        opts = dict(status="在售", sort_by="price", order="asc")
        rows = self.service.list_units(**opts, page_size=1000)["items"]
        grouped = {}
        for row in rows:
            grouped.setdefault(row["layout"]["id"], []).append(row["unit"]["id"])
        results = []
        for page in range(1, 4):
            result = self.service.list_units(**opts, distinct_layout=True, page=page, page_size=7)
            self.assertEqual(result["total"], 20)
            results.extend((r["unit"]["id"], r["matching_units"]) for r in result["items"])
        self.assertEqual(results, [(ids[0], len(ids)) for ids in grouped.values()])

    def test_unit_scores_use_its_orientation_without_mutating_layout(self):
        layouts = {l.id: l for l in self.service.repo.layouts.load_all()}
        rows = self.service.list_units(page_size=1000)["items"]
        row = next(r for r in rows if r["unit"]["orientation"] != layouts[r["layout"]["id"]].orientation)
        unit = row["unit"]
        detail = self.service.unit_detail(unit["id"])
        report = self.service.evaluate_unit(unit["id"])
        self.assertEqual(row["score"], report["total"])
        self.assertEqual(detail["report"]["dimensions"], report["dimensions"])
        self.assertIn("主朝向" + unit["orientation"], report["comment"])
        self.assertEqual(detail["layout"]["orientation"], unit["orientation"])
        self.assertNotEqual(self.service.evaluate_layout(unit["layout_id"])["layout"]["orientation"],
                            unit["orientation"])

    def test_intention_persistence_no_lock_and_cancel(self):
        unit = self.service.unit
        u = next(u for u in self.service.repo.units.load_all() if u.status == "在售")
        first = unit.set_intent(u.id, True)
        self.assertGreater(first["intent_at"], 0)
        self.assertEqual(first, unit.set_intent(u.id, True))
        reopened = HaoFangService(Repository.at(self.root)).unit
        self.assertEqual([x["id"] for x in reopened.intentions()], [u.id])
        self.assertEqual(reopened.intentions()[0]["status"], "在售")
        reopened.set_intent(u.id, False)
        self.assertEqual(unit.intentions(), [])

    def test_reject_unavailable(self):
        u = next(u for u in self.service.repo.units.load_all() if u.status != "在售")
        for uid in (u.id, "missing"):
            self.assertIn("error", self.service.unit.set_intent(uid, True))
        self.assertEqual(self.service.unit.intentions(), [])

    def test_notification_window_and_privacy(self):
        store = self.service.repo.appointments
        a = store.load_all()[0]
        start = datetime(2030, 2, 1, 12)
        a.visit_time = "2030-02-01 12:00"
        for status in ("待确认", "已确认", "已完成", "已取消"):
            a.status = status
            store.save_all([a])
            for seconds in (-1, 0, 1, 1800, 1801):
                messages = self.service.appointment.notifications(start-timedelta(seconds=seconds))
                expected = 0 < seconds <= 1800 and status in ("待确认", "已确认")
                self.assertEqual(sum(m["reminder"] for m in messages), int(expected))
                for m in messages:
                    self.assertNotIn("phone", m)
                    self.assertNotIn("visitor_name", m)
        self.assertEqual(self.service.appointment.notifications(start+timedelta(days=8)), [])
