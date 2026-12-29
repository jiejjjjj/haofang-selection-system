"""六套户型、旧版兼容、意向和提醒窗口。仅操作独立测试库。"""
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

    def test_room_access(self):
        for layout in build_seed_data()["layouts"]:
            hall = next(r for r in layout.rooms if r.name == "过道")
            living = next(r for r in layout.rooms if r.name == "客厅")
            for r in layout.rooms:
                if r is hall:
                    continue
                if r.name == "阳台":
                    self.assertEqual(r.y, living.y)
                    self.assertAlmostEqual(abs(r.x-living.x), r.w if r.x < living.x else living.w)
                elif r.door_dir == "N":
                    self.assertAlmostEqual(r.y+r.h, hall.y)
                else:
                    self.assertEqual(r.door_dir, "S")
                    self.assertAlmostEqual(r.y, hall.y+hall.h)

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
