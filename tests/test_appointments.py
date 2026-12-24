"""预约看房测试：提交校验、状态流转、组合查询与跨流程回归。

全部用例通过 Repository.at 使用独立临时数据目录，不触碰默认演示数据。
"""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from backend.api import server
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService

DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent / "backend" / "data"


def visit_time(days=3, hour=10, minute=0):
    """生成一个未来看房时间（YYYY-MM-DD HH:mm）。"""
    dt = (datetime.now() + timedelta(days=days)).replace(
        hour=hour, minute=minute, second=0, microsecond=0)
    return dt.strftime("%Y-%m-%d %H:%M")


class AppointmentCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data_dir = Path(tmp.name)
        self.repo = Repository.at(self.data_dir)
        self.svc = HaoFangService(self.repo)
        self.svc.seed()
        self.router = server.Router(self.svc, server.MODULES)
        self.available = self.svc.list_units(
            status="在售", page_size=1)["items"][0]["unit"]

    def call(self, method, path, query=None, body=None):
        return self.router.dispatch(method, "/api/" + path, query or {}, body or {})

    def payload(self, **overrides):
        p = {
            "unit_id": self.available["id"],
            "visitor_name": "测试用户",
            "phone": "13800138000",
            "visit_time": visit_time(),
            "remark": "",
        }
        p.update(overrides)
        return p

    def stored_count(self):
        return len(self.repo.appointments.load_all())

    def raw(self, aid):
        """直接读盘获取预约记录原始字典，用于校验失败时记录未被改写。"""
        rows = json.loads((self.data_dir / "appointments.json").read_text(encoding="utf-8"))
        return next(r for r in rows if r["id"] == aid)


class TestAppointmentCreateValidation(AppointmentCase):
    """#5：在售房源、合法未来时间与重复预约校验。"""

    def test_create_success_and_persisted(self):
        visit = visit_time()
        before = self.stored_count()
        code, p = self.call("POST", "appointments", body=self.payload(visit_time=visit))
        self.assertEqual(code, 200)
        appt = p["data"]["appointment"]
        self.assertEqual(appt["status"], "待确认")
        self.assertEqual(appt["visit_time"], visit)
        self.assertIn("2 小时内", appt["notify"])
        self.assertEqual(self.stored_count(), before + 1)
        reopened = Repository.at(self.data_dir).appointments.find(appt["id"])
        self.assertIsNotNone(reopened)
        self.assertEqual(reopened.visit_time, visit)

    def test_non_available_units_rejected(self):
        visit = visit_time()
        for status in ("已认购", "已签约", "锁定"):
            unit = self.svc.list_units(status=status, page_size=1)["items"][0]["unit"]
            before = self.stored_count()
            code, p = self.call("POST", "appointments", body=self.payload(
                unit_id=unit["id"], visit_time=visit))
            with self.subTest(status=status):
                self.assertEqual(code, 400)
                self.assertIn(status, p["message"])
                self.assertFalse(p["ok"])
                self.assertEqual(self.stored_count(), before)

    def test_missing_unit_rejected(self):
        before = self.stored_count()
        code, p = self.call("POST", "appointments", body=self.payload(unit_id="U99999999"))
        self.assertEqual(code, 400)
        self.assertIn("房源不存在", p["message"])
        self.assertEqual(self.stored_count(), before)

    def test_invalid_and_past_visit_time_rejected(self):
        past = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")
        cases = [
            ("", "请选择看房时间"),
            ("2026/10/08 10:00", "格式"),
            ("2026-02-30 10:00", "格式"),
            ("2099-13-01 10:00", "格式"),
            ("2099-10-08 25:00", "格式"),
            ("2099-10-8 10:00", "格式"),
            (past, "晚于当前时间"),
        ]
        for bad, keyword in cases:
            with self.subTest(visit_time=bad):
                before = self.stored_count()
                code, p = self.call("POST", "appointments", body=self.payload(visit_time=bad))
                self.assertEqual(code, 400)
                self.assertIn(keyword, p["message"])
                self.assertEqual(self.stored_count(), before)

    def test_duplicate_active_booking_rejected_until_cancelled(self):
        visit = visit_time()
        code, p = self.call("POST", "appointments", body=self.payload(visit_time=visit))
        self.assertEqual(code, 200)
        aid = p["data"]["appointment"]["id"]
        after_first = self.stored_count()

        # 同一手机号、同一房源、同一看房时间：再次提交不新增记录
        code, p = self.call("POST", "appointments", body=self.payload(
            visitor_name="重复提交", visit_time=visit))
        self.assertEqual(code, 400)
        self.assertIn("请勿重复提交", p["message"])
        self.assertEqual(self.stored_count(), after_first)

        # 不同手机号同一时段可以预约
        code, p = self.call("POST", "appointments", body=self.payload(
            phone="13900139000", visit_time=visit))
        self.assertEqual(code, 200)
        after_second = self.stored_count()
        self.assertEqual(after_second, after_first + 1)

        # 取消原预约后，同一手机号可重新预约同一场次
        code, _ = self.call("PUT", f"appointments/{aid}", body={"status": "已取消"})
        self.assertEqual(code, 200)
        code, p = self.call("POST", "appointments", body=self.payload(visit_time=visit))
        self.assertEqual(code, 200)
        self.assertEqual(self.stored_count(), after_second + 1)


class TestAppointmentTransitions(AppointmentCase):
    """#7：状态严格迁移，非法迁移返回 400 且记录与通知保持原样。"""

    def create(self, **overrides):
        code, p = self.call("POST", "appointments", body=self.payload(**overrides))
        self.assertEqual(code, 200)
        return p["data"]["appointment"]["id"]

    def update(self, aid, status):
        return self.call("PUT", f"appointments/{aid}", body={"status": status})

    def test_legal_transitions_persist_status_and_notify(self):
        aid = self.create()
        self.assertEqual(self.raw(aid)["status"], "待确认")

        code, p = self.update(aid, "已确认")
        self.assertEqual(code, 200)
        confirmed_notify = p["data"]["appointment"]["notify"]
        self.assertIn("已确认", confirmed_notify)
        stored = Repository.at(self.data_dir).appointments.find(aid)
        self.assertEqual((stored.status, stored.notify), ("已确认", confirmed_notify))

        code, p = self.update(aid, "已完成")
        self.assertEqual(code, 200)
        done_notify = p["data"]["appointment"]["notify"]
        self.assertIn("感谢您的到访", done_notify)
        stored = Repository.at(self.data_dir).appointments.find(aid)
        self.assertEqual((stored.status, stored.notify), ("已完成", done_notify))

    def test_cancel_branches(self):
        # 待确认 -> 已取消
        aid1 = self.create()
        code, p = self.update(aid1, "已取消")
        self.assertEqual(code, 200)
        self.assertIn("已取消", p["data"]["appointment"]["notify"])
        # 已确认 -> 已取消
        aid2 = self.create(phone="13900139000")
        self.assertEqual(self.update(aid2, "已确认")[0], 200)
        code, p = self.update(aid2, "已取消")
        self.assertEqual(code, 200)
        reopened = Repository.at(self.data_dir).appointments
        self.assertEqual(reopened.find(aid1).status, "已取消")
        self.assertEqual(reopened.find(aid2).status, "已取消")
        self.assertEqual(reopened.find(aid1).notify, p["data"]["appointment"]["notify"])

    def test_illegal_transitions_rejected_without_side_effects(self):
        aid = self.create()
        before = self.raw(aid)
        for target in ("待确认", "已完成"):
            code, p = self.update(aid, target)
            self.assertEqual(code, 400)
            self.assertIn("不能变更为", p["message"])
            self.assertEqual(self.raw(aid), before)

        self.assertEqual(self.update(aid, "已确认")[0], 200)
        before = self.raw(aid)
        code, p = self.update(aid, "待确认")
        self.assertEqual(code, 400)
        self.assertEqual(self.raw(aid), before)

        self.assertEqual(self.update(aid, "已完成")[0], 200)
        before = self.raw(aid)
        for target in ("已确认", "已取消", "待确认"):
            code, p = self.update(aid, target)
            self.assertEqual(code, 400)
            self.assertEqual(self.raw(aid), before)

        # 已取消后不可再变更
        aid2 = self.create(phone="13900139000")
        self.assertEqual(self.update(aid2, "已取消")[0], 200)
        before2 = self.raw(aid2)
        for target in ("待确认", "已确认", "已完成"):
            code, p = self.update(aid2, target)
            self.assertEqual(code, 400)
            self.assertEqual(self.raw(aid2), before2)

    def test_unknown_status_and_missing_record(self):
        aid = self.create()
        before = self.raw(aid)
        code, p = self.update(aid, "已爽约")
        self.assertEqual(code, 400)
        self.assertIn("非法状态", p["message"])
        self.assertEqual(self.raw(aid), before)
        code, p = self.update("A9999", "已确认")
        self.assertEqual(code, 400)
        self.assertIn("不存在", p["message"])


class TestAppointmentQuery(AppointmentCase):
    """#9：状态、看房日期、看房人姓名单条件与组合条件查询。"""

    def expected(self, status=None, visit_date=None, name=None):
        rows = []
        keyword = (name or "").strip()
        for a in self.repo.appointments.load_all():
            if status and a.status != status:
                continue
            if visit_date and (a.visit_time or "")[:10] != visit_date:
                continue
            if keyword and keyword not in (a.visitor_name or "").strip():
                continue
            rows.append(a)
        rows.sort(key=lambda a: -a.create_time)
        return [a.id for a in rows]

    def query(self, **params):
        code, p = self.call("GET", "appointments", query=params)
        self.assertEqual(code, 200)
        return [a["id"] for a in p["data"]]

    def test_single_conditions(self):
        self.assertEqual(self.query(status="待确认"), self.expected(status="待确认"))
        self.assertEqual(self.query(status="已确认"), self.expected(status="已确认"))
        self.assertTrue(self.query(status="待确认"))

        by_date = self.query(visit_date="2026-10-02")
        self.assertEqual(by_date, self.expected(visit_date="2026-10-02"))
        self.assertTrue(by_date)

        # 姓名去除首尾空白后做子串匹配
        self.assertEqual(self.query(name=" 陈志明 "), self.expected(name="陈志明"))
        self.assertEqual(self.query(name="婉"), self.expected(name="婉"))
        self.assertTrue(self.query(name="婉"))

    def test_combined_conditions(self):
        expected = self.expected(status="已确认", visit_date="2026-10-02")
        self.assertEqual(self.query(status="已确认", visit_date="2026-10-02"), expected)
        self.assertTrue(expected)

        expected = self.expected(visit_date="2026-10-02", name="陈志明")
        self.assertEqual(self.query(visit_date="2026-10-02", name="陈志明"), expected)
        self.assertTrue(expected)

        expected = self.expected(status="待确认", visit_date="2026-10-02", name="陈志明")
        self.assertEqual(
            self.query(status="待确认", visit_date="2026-10-02", name="陈志明"), expected)

        # 组合后无匹配，返回空列表
        self.assertEqual(self.query(status="已完成", visit_date="2026-10-02"), [])

    def test_clear_conditions_restores_default_desc_order(self):
        default = self.query()
        self.assertEqual(default, self.expected())
        create_times = [self.raw(aid)["create_time"] for aid in default]
        self.assertEqual(create_times, sorted(create_times, reverse=True))
        # 传入空条件等价于清空筛选
        cleared = self.query(status="", visit_date="", name="   ")
        self.assertEqual(cleared, default)

    def test_invalid_visit_date_returns_400(self):
        for bad in ("2026-13-01", "2026-02-30", "2026/10/02", "20261002", "abc", "2026-1-2"):
            with self.subTest(visit_date=bad):
                code, p = self.call("GET", "appointments", query={"visit_date": bad})
                self.assertEqual(code, 400)
                self.assertIn("visit_date", p["message"])
        code, p = self.call("GET", "appointments", query={"status": "未知状态"})
        self.assertEqual(code, 400)
        self.assertIn("status", p["message"])

    def test_empty_result_returns_200_empty_list(self):
        for params in ({"visit_date": "2099-01-01"}, {"name": "不存在的看房人"},
                       {"status": "已完成", "name": "不存在的看房人"}):
            with self.subTest(params=params):
                code, p = self.call("GET", "appointments", query=params)
                self.assertEqual(code, 200)
                self.assertTrue(p["ok"])
                self.assertEqual(p["data"], [])


class TestBookingFlowRegression(AppointmentCase):
    """#10：预约创建、确认、完成、取消跨流程与重新打开仓储校验。"""

    def create(self, **overrides):
        code, p = self.call("POST", "appointments", body=self.payload(**overrides))
        self.assertEqual(code, 200)
        return p["data"]["appointment"]["id"]

    def update(self, aid, status):
        return self.call("PUT", f"appointments/{aid}", body={"status": status})

    def test_lifecycle_branches_persist_after_reopen(self):
        visit = visit_time()
        # 分支一：创建 -> 已确认 -> 已完成
        aid_done = self.create(visit_time=visit)
        code, p = self.update(aid_done, "已确认")
        self.assertEqual(code, 200)
        code, p = self.update(aid_done, "已完成")
        self.assertEqual(code, 200)
        done = p["data"]["appointment"]

        # 分支二：创建 -> 已取消
        aid_cancel = self.create(phone="13900139000", visit_time=visit)
        code, p = self.update(aid_cancel, "已取消")
        self.assertEqual(code, 200)
        cancelled = p["data"]["appointment"]

        # 分支三：创建 -> 已确认 -> 已取消
        aid_confirmed_cancel = self.create(phone="13700137000", visit_time=visit)
        self.assertEqual(self.update(aid_confirmed_cancel, "已确认")[0], 200)
        code, p = self.update(aid_confirmed_cancel, "已取消")
        self.assertEqual(code, 200)
        confirmed_cancel = p["data"]["appointment"]

        reopened = Repository.at(self.data_dir).appointments
        a1 = reopened.find(aid_done)
        a2 = reopened.find(aid_cancel)
        a3 = reopened.find(aid_confirmed_cancel)
        self.assertEqual((a1.status, a1.notify), ("已完成", done["notify"]))
        self.assertEqual((a2.status, a2.notify), ("已取消", cancelled["notify"]))
        self.assertEqual((a3.status, a3.notify), ("已取消", confirmed_cancel["notify"]))
        self.assertNotEqual(a1.notify, a2.notify)
        self.assertIn("感谢您的到访", a1.notify)
        self.assertIn("已取消", a2.notify)

        # 重新加载后的组合查询能看到最终状态
        code, p = self.call("GET", "appointments", query={
            "status": "已完成", "visit_date": visit[:10], "name": "测试用户"})
        self.assertEqual(code, 200)
        self.assertEqual([a["id"] for a in p["data"]], [aid_done])


class TestDefaultDataIsolation(unittest.TestCase):
    """测试夹具只写临时目录，重复运行不改变默认演示数据。"""

    def test_isolated_flows_do_not_touch_default_data(self):
        before = {p.name: p.read_bytes() for p in sorted(DEFAULT_DATA_DIR.glob("*.json"))}
        with tempfile.TemporaryDirectory() as tmp:
            svc = HaoFangService(Repository.at(Path(tmp)))
            svc.seed()
            unit = svc.list_units(status="在售", page_size=1)["items"][0]["unit"]
            r = svc.create_appointment({
                "unit_id": unit["id"], "visitor_name": "隔离测试",
                "phone": "13800138000", "visit_time": visit_time(),
            })
            self.assertTrue(r["ok"])
            svc.update_appointment(r["appointment"]["id"], "已确认")
            svc.add_favorite(unit["id"], "guest")
        after = {p.name: p.read_bytes() for p in sorted(DEFAULT_DATA_DIR.glob("*.json"))}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
