"""数据模型测试：序列化往返、计算属性。"""
import unittest

from backend.models.entities import Appointment, Layout, Room, Unit, UserProfile


class TestRoom(unittest.TestCase):
    def test_area(self):
        r = Room("客厅", 4.0, 5.0, 0, 0, windows=2)
        self.assertEqual(r.area, 20.0)

    def test_roundtrip(self):
        r = Room("主卧", 3.3, 3.6, 0.0, 5.6, windows=1, door_dir="S")
        r2 = Room.from_dict(r.to_dict())
        self.assertEqual(r2.name, r.name)
        self.assertEqual(r2.windows, r.windows)
        self.assertEqual(r2.area, r.area)


class TestLayout(unittest.TestCase):
    def _layout(self):
        return Layout(
            id="L001", project_id="P001", name="测试户型",
            building_area=100.0, inner_area=80.0,
            bedrooms=3, living_rooms=2, bathrooms=2,
            orientation="南", depth=10, width=10,
            rooms=[Room("客厅", 4, 4, 0, 0, windows=2)],
            features=["南北通透"],
        )

    def test_efficiency(self):
        l = self._layout()
        self.assertAlmostEqual(l.efficiency, 0.8, places=4)

    def test_efficiency_zero_area(self):
        l = self._layout()
        l.building_area = 0
        self.assertEqual(l.efficiency, 0.0)

    def test_roundtrip_keeps_rooms(self):
        l = self._layout()
        l2 = Layout.from_dict(l.to_dict())
        self.assertEqual(len(l2.rooms), 1)
        self.assertEqual(l2.rooms[0].name, "客厅")
        self.assertEqual(l2.bedrooms, 3)

    def test_total_rooms(self):
        self.assertEqual(self._layout().total_rooms, 5)


class TestUnitAndAppointment(unittest.TestCase):
    def test_unit_roundtrip(self):
        u = Unit("U001", "P001", "B1", "L001", "1栋", 3, "301",
                 "南", 11000, 1100000, "在售", False, ["南北通透"])
        u2 = Unit.from_dict(u.to_dict())
        self.assertEqual(u2.room_no, "301")
        self.assertEqual(u2.total_price, 1100000)

    def test_appointment_roundtrip(self):
        a = Appointment("A001", "U001", "星湖湾", "1栋", "101",
                        "张三", "13800138000", "2026-10-05 10:00",
                        remark="看看采光", status="待确认", create_time=1.0)
        a2 = Appointment.from_dict(a.to_dict())
        self.assertEqual(a2.visitor_name, "张三")
        self.assertEqual(a2.status, "待确认")


class TestUserProfile(unittest.TestCase):
    def test_from_none(self):
        p = UserProfile.from_dict(None)
        self.assertEqual(p.family, "三口之家")

    def test_from_dict_ignores_unknown(self):
        p = UserProfile.from_dict({"family": "单身", "hack": 1})
        self.assertEqual(p.family, "单身")
        self.assertFalse(hasattr(p, "hack"))


if __name__ == "__main__":
    unittest.main()
