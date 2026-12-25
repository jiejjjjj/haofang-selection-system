"""评估、对比与推荐一致性回归测试（覆盖 #11 #12 #13 #14）。"""
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from backend import config as C
from backend.algorithms.advisor import (
    Advisor,
    fit_area,
    fit_budget,
    fit_floor,
    fit_orientation,
    normalize_advisor_weights,
)
from backend.algorithms.evaluator import (
    LayoutEvaluator,
    normalize_weights,
    validate_rule_weights,
)
from backend.api.server import serve
from backend.models.entities import Building, Layout, Room, Unit, UserProfile
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService


def make_layout(lid="L1", name="户型A", **overrides):
    base = dict(
        id=lid,
        project_id="P001",
        name=name,
        building_area=100.0,
        inner_area=82.0,
        bedrooms=3,
        living_rooms=2,
        bathrooms=2,
        orientation="南",
        depth=10.0,
        width=12.0,
        rooms=[
            Room("客厅", 4.5, 4.5, 0, 0, windows=2),
            Room("阳台", 4.5, 1.5, 0, 4.5, windows=1),
            Room("餐厅", 3.0, 3.5, 4.5, 0, windows=1),
            Room("厨房", 2.6, 2.6, 7.5, 0, windows=1),
            Room("主卧", 4.0, 4.0, 0, 6.0, windows=2),
            Room("次卧", 3.2, 3.4, 4.0, 6.6, windows=1),
            Room("书房", 2.8, 3.2, 7.2, 6.8, windows=1),
            Room("卫生间", 2.2, 2.2, 6.0, 2.4, windows=1),
            Room("玄关", 2.0, 1.5, 2.0, 4.8, windows=0),
        ],
        features=["南北通透"],
    )
    base.update(overrides)
    return Layout(**base)


def independent_normalize(weights, defaults):
    """独立复算归一化权重，用于交叉校验算法输出。"""
    merged = dict(defaults)
    if weights:
        merged.update(weights)
    total = sum(merged.values())
    return {k: v / total for k, v in merged.items()}


class TestWeightContract(unittest.TestCase):
    """#11 权重归一化规则、缺失补齐与非法值校验。"""

    def test_default_and_empty_weights(self):
        self.assertEqual(validate_rule_weights(None), C.DEFAULT_RULE_WEIGHTS)
        self.assertEqual(validate_rule_weights({}), C.DEFAULT_RULE_WEIGHTS)
        self.assertLess(abs(sum(validate_rule_weights(None).values()) - 1.0), 1e-5)

    def test_partial_weights_filled_with_defaults_and_normalized(self):
        custom = {"daylight": 0.6, "orientation": 0.0}
        got = validate_rule_weights(custom)
        expected = independent_normalize(custom, C.DEFAULT_RULE_WEIGHTS)
        self.assertLess(abs(sum(got.values()) - 1.0), 1e-5)
        self.assertEqual(got["orientation"], 0.0)
        for k, v in expected.items():
            self.assertAlmostEqual(got[k], v, places=5)

    def test_recalculate_report_with_custom_weights(self):
        layout = make_layout()
        custom = {"daylight": 0.45, "ventilation": 0.25, "efficiency": 0.15}
        norm = validate_rule_weights(custom)
        report = LayoutEvaluator(norm).evaluate(layout)
        self.assertLess(abs(sum(report["rule_weights"].values()) - 1.0), 1e-5)
        recalc_weighted = [round(d["score"] * norm[d["key"]], 2) for d in report["dimensions"]]
        self.assertEqual([d["weighted"] for d in report["dimensions"]], recalc_weighted)
        self.assertEqual(report["total"], round(sum(recalc_weighted), 1))

    def test_invalid_weights_rejected(self):
        with self.assertRaisesRegex(ValueError, "负数"):
            validate_rule_weights({"daylight": -0.1})
        with self.assertRaisesRegex(ValueError, "全为 0"):
            validate_rule_weights({"daylight": 0, "ventilation": 0})
        with self.assertRaisesRegex(ValueError, "全为 0"):
            validate_rule_weights({k: 0 for k in C.DEFAULT_RULE_WEIGHTS})
        with self.assertRaisesRegex(ValueError, "未知"):
            validate_rule_weights({"hacker": 0.5})
        with self.assertRaisesRegex(ValueError, "未知"):
            normalize_weights({"unknown_dim": 1.0}, strict=True)


class TestComparisonGapsAndTies(unittest.TestCase):
    """#12 分维度差值、并列领先与单户型重新评估。"""

    def test_distinct_scores_two_and_four_layouts(self):
        l1 = make_layout("L1", "南向大宅", orientation="南", inner_area=86.0)
        l2 = make_layout("L2", "北向紧凑", orientation="北", inner_area=72.0)
        l3 = make_layout("L3", "东向标准", orientation="东", inner_area=79.0)
        l4 = make_layout("L4", "东南宽厅", orientation="东南", inner_area=84.0)
        weights = validate_rule_weights({"daylight": 0.3, "orientation": 0.3})
        ev = LayoutEvaluator(weights)

        for group in ([l1, l2], [l1, l2, l3, l4]):
            res = ev.compare(group)
            self.assertEqual(res["rule_weights"], weights)
            ori_row = next(r for r in res["matrix"] if r["key"] == "orientation")
            self.assertEqual(ori_row["leaders"], ["L1"])
            self.assertFalse(ori_row["tied"])
            self.assertEqual(ori_row["gap"], round(ori_row["max_score"] - ori_row["min_score"], 1))
            self.assertGreater(ori_row["gap"], 0)
            self.assertIn(f"差值 {ori_row['gap']} 分", res["report_text"])

    def test_tied_scores_list_all_leaders(self):
        # 两套完全一致 -> 全部维度并列，差值 0.0
        a = make_layout("LA", "并列甲")
        b = make_layout("LB", "并列乙")
        res_all_tie = LayoutEvaluator().compare([a, b])
        self.assertEqual(res_all_tie["champions"], ["LA", "LB"])
        self.assertIn("并列第一", res_all_tie["report_text"])
        for row in res_all_tie["matrix"]:
            self.assertTrue(row["tied"])
            self.assertEqual(row["gap"], 0.0)
            self.assertEqual(row["leaders"], ["LA", "LB"])
            self.assertEqual(row["leader_names"], ["并列甲", "并列乙"])
            self.assertIn("「并列甲」、「并列乙」并列领先", res_all_tie["report_text"])

        # 三套中两套并列领先、一套落后 -> 列出全部领先者并给出正确差值
        c = make_layout("LC", "落后丙", orientation="北")
        res_partial_tie = LayoutEvaluator().compare([a, b, c])
        ori_row = next(r for r in res_partial_tie["matrix"] if r["key"] == "orientation")
        self.assertTrue(ori_row["tied"])
        self.assertEqual(ori_row["leaders"], ["LA", "LB"])
        self.assertEqual(ori_row["gap"], 58.0)
        self.assertIn("「并列甲」、「并列乙」并列领先", res_partial_tie["report_text"])
        self.assertIn("差值 58.0 分", res_partial_tie["report_text"])

    def test_single_layout_compare_matches_evaluate(self):
        l1 = make_layout("L1", "单评户型")
        weights = validate_rule_weights({"efficiency": 0.4})
        ev = LayoutEvaluator(weights)
        single = ev.evaluate(l1)
        compared = ev.compare([l1])
        self.assertEqual(len(compared["reports"]), 1)
        self.assertEqual(compared["reports"][0]["total"], single["total"])
        self.assertEqual(compared["reports"][0]["dimensions"], single["dimensions"])


class TestAdvisorRationaleAndRegression(unittest.TestCase):
    """#13 & #14 固定样本独立复算、推荐理由对齐与并列顺序。"""

    def _fixture(self):
        l1 = make_layout("L1", "南向三房", building_area=105.0, inner_area=88.0, orientation="南")
        l2 = make_layout("L2", "北向三房", building_area=105.0, inner_area=88.0, orientation="北")
        b1 = Building(id="B1", project_id="P001", name="1栋", floors=20, units_per_floor=4)
        u1 = Unit(
            id="U001", project_id="P001", building_id="B1", building_name="1栋",
            layout_id="L1", floor=10, room_no="1001", unit_price=10000,
            total_price=1050000, orientation="南", status="在售",
        )
        # 与 U001 完全同参数、仅 ID 不同，用于验证并列顺序稳定（按 unit.id 升序）
        u2 = Unit(
            id="U002", project_id="P001", building_id="B1", building_name="1栋",
            layout_id="L1", floor=10, room_no="1002", unit_price=10000,
            total_price=1050000, orientation="南", status="在售",
        )
        u3 = Unit(
            id="U003", project_id="P001", building_id="B1", building_name="1栋",
            layout_id="L2", floor=20, room_no="2001", unit_price=14000,
            total_price=1470000, orientation="北", status="在售",
        )
        return [u2, u3, u1], {"L1": l1, "L2": l2}, {"B1": b1}

    def test_fixed_sample_independent_recalc_and_tie_order(self):
        units, layouts, buildings = self._fixture()
        profile = UserProfile(
            family="三口之家", budget_min=90, budget_max=120,
            prefer_orientation="南", floor_pref="中楼层", min_bedrooms=2,
        )
        custom_w = {"quality": 0.4, "budget": 0.3, "area": 0.1, "floor": 0.1, "orientation": 0.1}
        res = Advisor(weights=custom_w).recommend(profile, units, layouts, buildings, top_n=5)
        recs = res["recommendations"]
        self.assertEqual([r["unit"]["id"] for r in recs], ["U001", "U002", "U003"])
        self.assertEqual(recs[0]["score"], recs[1]["score"])

        # 独立复算首项总分与各项得分
        nw = normalize_advisor_weights(custom_w)
        q = LayoutEvaluator().evaluate(layouts["L1"])["total"]
        sb, _ = fit_budget(1050000, 90, 120)
        sa, _ = fit_area(105.0, "三口之家")
        sf, _ = fit_floor(10, 20, "中楼层")
        so, _ = fit_orientation("南", "南")
        expect = round(
            q * nw["quality"] + sb * nw["budget"] + sa * nw["area"]
            + sf * nw["floor"] + so * nw["orientation"], 1,
        )
        self.assertEqual(recs[0]["score"], expect)

        # 理由包含至少两项主要贡献与一项相对不足，并引用预算/面积/朝向数据
        for it in recs:
            self.assertGreaterEqual(len(it["match_reasons"]), 2)
            self.assertGreaterEqual(len(it["tradeoffs"]), 1)
            combined = it["reason_summary"]
            self.assertTrue(
                any(k in combined for k in ("万元", "㎡", "朝向")),
                f"理由应引用实际预算、面积或朝向数据: {combined}",
            )

    def test_preference_change_updates_reasons_without_changing_layout_quality(self):
        units, layouts, buildings = self._fixture()
        p_south = UserProfile(
            family="三口之家", budget_min=90, budget_max=120,
            prefer_orientation="南", floor_pref="中楼层", min_bedrooms=2,
        )
        p_north_high = UserProfile(
            family="三口之家", budget_min=135, budget_max=160,
            prefer_orientation="北", floor_pref="高楼层", min_bedrooms=2,
        )
        r1 = Advisor().recommend(p_south, units, layouts, buildings, top_n=5)
        r2 = Advisor().recommend(p_north_high, units, layouts, buildings, top_n=5)

        q1 = {it["unit"]["id"]: it["quality"] for it in r1["recommendations"]}
        q2 = {it["unit"]["id"]: it["quality"] for it in r2["recommendations"]}
        self.assertEqual(q1, q2)  # 改变偏好不改变无关的户型评估质量分

        u3_first = next(it for it in r1["recommendations"] if it["unit"]["id"] == "U003")
        u3_second = next(it for it in r2["recommendations"] if it["unit"]["id"] == "U003")
        b1 = next(d for d in u3_first["dimensions"] if d["key"] == "budget")
        b2 = next(d for d in u3_second["dimensions"] if d["key"] == "budget")
        self.assertGreater(b2["score"], b1["score"])
        self.assertIn("超出预算上限", b1["reason"])
        self.assertIn("落在预算区间", b2["reason"])
        self.assertNotEqual(u3_first["reason_summary"], u3_second["reason_summary"])

    def test_empty_recommendations_state(self):
        units, layouts, buildings = self._fixture()
        profile = UserProfile(family="三口之家", budget_min=10, budget_max=20, min_bedrooms=4)
        res = Advisor().recommend(profile, units, layouts, buildings, top_n=5)
        self.assertEqual(res["total_candidates"], 0)
        self.assertEqual(res["recommendations"], [])
        self.assertIn("没有匹配", res["advice"])


class TestDecisionHttpConsistency(unittest.TestCase):
    """#11 #12 #13 #14 跨接口 HTTP 一致性回归。"""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        service = HaoFangService(Repository.at(Path(tmp.name) / "data"))
        service.seed()
        cls.http = serve("127.0.0.1", 0, service=service)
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
            doc = json.loads(data)
            self.assertEqual(doc["ok"], status == 200)
            self.assertEqual(doc["success"], status == 200)
            return doc["data"] if status == 200 else doc
        finally:
            conn.close()

    def test_single_evaluate_matches_compare_default_weights(self):
        layouts = self.request("/api/layouts")
        ids = [l["id"] for l in layouts[:4]]
        cmp_two = self.request("/api/layouts/compare", "POST", {"layout_ids": ids[:2]})
        cmp_four = self.request("/api/layouts/compare", "POST", {"layout_ids": ids})

        for lid in ids[:2]:
            single = self.request(f"/api/layouts/{lid}/evaluate")
            r_two = next(r for r in cmp_two["reports"] if r["layout_id"] == lid)
            r_four = next(r for r in cmp_four["reports"] if r["layout_id"] == lid)
            self.assertAlmostEqual(single["total"], r_two["total"], places=1)
            self.assertAlmostEqual(single["total"], r_four["total"], places=1)
            self.assertEqual(single["dimensions"], r_two["dimensions"])
            self.assertEqual(single["dimensions"], r_four["dimensions"])

    def test_compare_weight_validation_and_recalculation(self):
        ids = [l["id"] for l in self.request("/api/layouts")[:2]]
        # 非法权重均返回 400
        for bad in (
            {"daylight": -0.2},
            {"daylight": 0, "ventilation": 0},
            {k: 0 for k in C.DEFAULT_RULE_WEIGHTS},
            {"unknown_key": 0.5},
            {"daylight": "abc"},
        ):
            with self.subTest(bad=bad):
                err = self.request("/api/layouts/compare", "POST", {"layout_ids": ids, "weights": bad}, status=400)
                self.assertTrue(err["message"])

        # 有效部分权重：补齐缺失维度并归一化，总和误差 < 1e-5，且单评与双评一致
        custom = {"daylight": 0.5, "ventilation": 0.3}
        single_cmp = self.request("/api/layouts/compare", "POST", {"layout_ids": [ids[0]], "weights": custom})
        pair_cmp = self.request("/api/layouts/compare", "POST", {"layout_ids": ids, "weights": custom})
        self.assertEqual(single_cmp["rule_weights"], pair_cmp["rule_weights"])
        self.assertLess(abs(sum(pair_cmp["rule_weights"].values()) - 1.0), 1e-5)
        self.assertEqual(single_cmp["reports"][0]["total"], pair_cmp["reports"][0]["total"])

        # 独立复算每个户型的加权总分
        nw = pair_cmp["rule_weights"]
        for rep in pair_cmp["reports"]:
            expected_total = round(sum(round(d["score"] * nw[d["key"]], 2) for d in rep["dimensions"]), 1)
            self.assertEqual(rep["total"], expected_total)

        # 每个维度均有差值与领先户型
        for row in pair_cmp["matrix"]:
            self.assertIn("gap", row)
            self.assertIn("leaders", row)
            self.assertTrue(row["leaders"])
            self.assertEqual(row["gap"], round(row["max_score"] - row["min_score"], 1))

    def test_advisor_http_reasons_and_empty(self):
        res = self.request("/api/advisor/recommend", "POST", {
            "profile": {
                "family": "三口之家", "budget_min": 80, "budget_max": 130,
                "prefer_orientation": "南", "floor_pref": "中楼层", "min_bedrooms": 2,
            },
            "top_n": 3,
        })
        self.assertTrue(res["recommendations"])
        for it in res["recommendations"]:
            self.assertGreaterEqual(len(it["match_reasons"]), 2)
            self.assertGreaterEqual(len(it["tradeoffs"]), 1)
            self.assertTrue(all("weighted" in d for d in it["dimensions"]))

        empty = self.request("/api/advisor/recommend", "POST", {
            "profile": {"min_bedrooms": 9, "budget_min": 10, "budget_max": 20},
            "top_n": 3,
        })
        self.assertEqual(empty["recommendations"], [])
        self.assertEqual(empty["total_candidates"], 0)


if __name__ == "__main__":
    unittest.main()
