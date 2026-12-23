"""户型评估引擎测试：规则正确性、权重归一化、等级划分。"""
import unittest

from backend.models.entities import Layout, Room
from backend.algorithms.evaluator import (
    LayoutEvaluator,
    grade_of,
    normalize_weights,
    rule_metadata,
    score_daylight,
    score_orientation,
)


def make_layout(**overrides):
    base = dict(
        id="L001", project_id="P001", name="测试户型",
        building_area=100.0, inner_area=82.0,
        bedrooms=3, living_rooms=2, bathrooms=2,
        orientation="南", depth=10.0, width=12.0,
        rooms=[
            Room("客厅", 4.5, 4.5, 0, 0, windows=2),
            Room("阳台", 4.5, 1.5, 0, 4.5, windows=1),
            Room("餐厅", 3.0, 3.5, 4.5, 0, windows=1),
            Room("厨房", 2.6, 2.6, 7.5, 0, windows=1),
            Room("主卧", 4.0, 4.0, 0, 6.0, windows=2),
            Room("次卧", 3.2, 3.4, 4.0, 6.6, windows=1),
            Room("书房", 2.8, 3.2, 7.2, 6.8, windows=1),
            Room("卫生间", 2.2, 2.2, 6.0, 2.4, windows=1),
            Room("过道", 5.0, 1.4, 2.0, 5.2, windows=0),
        ],
        features=["南北通透"],
    )
    base.update(overrides)
    return Layout(**base)


class TestWeights(unittest.TestCase):
    def test_default_sums_to_one(self):
        w = normalize_weights()
        self.assertAlmostEqual(sum(w.values()), 1.0, places=5)

    def test_custom_weights_normalized(self):
        w = normalize_weights({"daylight": 3, "ventilation": 1})
        self.assertAlmostEqual(sum(w.values()), 1.0, places=5)
        self.assertGreater(w["daylight"], w["ventilation"])

    def test_all_zero_falls_back(self):
        w = normalize_weights({"daylight": 0, "ventilation": 0})
        self.assertAlmostEqual(sum(w.values()), 1.0, places=5)

    def test_unknown_keys_ignored(self):
        w = normalize_weights({"hacker": 99})
        self.assertNotIn("hacker", w)


class TestGrade(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(grade_of(95)[0], "优")
        self.assertEqual(grade_of(85)[0], "良")
        self.assertEqual(grade_of(75)[0], "中")
        self.assertEqual(grade_of(65)[0], "合格")
        self.assertEqual(grade_of(30)[0], "待改进")


class TestDimensions(unittest.TestCase):
    def test_south_facing_better_than_north(self):
        south = make_layout(orientation="南")
        north = make_layout(orientation="北")
        s_south, _ = score_orientation(south)
        s_north, _ = score_orientation(north)
        self.assertGreater(s_south, s_north)

    def test_dark_kitchen_lowers_daylight(self):
        bright = make_layout()
        dark = make_layout(rooms=[
            Room("客厅", 4.5, 4.5, 0, 0, windows=2),
            Room("厨房", 2.6, 2.6, 7.5, 0, windows=0),   # 暗厨
            Room("卫生间", 2.2, 2.2, 6.0, 2.4, windows=0),  # 暗卫
        ])
        s_bright, _ = score_daylight(bright)
        s_dark, _ = score_daylight(dark)
        self.assertGreater(s_bright, s_dark)

    def test_reason_is_explanatory(self):
        score, reason = score_daylight(make_layout())
        self.assertTrue(reason)
        self.assertIn("外窗", reason)


class TestEvaluate(unittest.TestCase):
    def setUp(self):
        self.ev = LayoutEvaluator()

    def test_total_in_range(self):
        r = self.ev.evaluate(make_layout())
        self.assertGreaterEqual(r["total"], 0)
        self.assertLessEqual(r["total"], 100)

    def test_six_dimensions_present(self):
        r = self.ev.evaluate(make_layout())
        self.assertEqual(len(r["dimensions"]), 6)
        keys = {d["key"] for d in r["dimensions"]}
        self.assertEqual(keys, {"daylight", "ventilation", "circulation",
                                "efficiency", "functionality", "orientation"})

    def test_weighted_total_consistent(self):
        r = self.ev.evaluate(make_layout())
        expect = sum(d["weighted"] for d in r["dimensions"])
        self.assertAlmostEqual(r["total"], round(expect, 1), places=1)

    def test_good_layout_beats_poor_layout(self):
        good = self.ev.evaluate(make_layout())
        poor = self.ev.evaluate(make_layout(
            orientation="西北", building_area=78, inner_area=55,
            bedrooms=1, living_rooms=1, bathrooms=1,
            rooms=[Room("客厅", 3, 4, 0, 0, windows=0),
                   Room("厨房", 2, 2, 3, 0, windows=0)],
        ))
        self.assertGreater(good["total"], poor["total"])
        self.assertIn(poor["grade"], ("中", "合格", "待改进"))

    def test_comment_mentions_score(self):
        r = self.ev.evaluate(make_layout())
        self.assertIn(str(r["total"]), r["comment"])

    def test_compare_two(self):
        a = make_layout(id="LA", name="A")
        b = make_layout(id="LB", name="B", orientation="北")
        res = LayoutEvaluator().compare([a, b])
        self.assertEqual(res["champion"], "LA")
        self.assertEqual(len(res["matrix"]), 6)
        self.assertIn("一、总体结论", res["report_text"])
        best_rows = sum(1 for row in res["matrix"]
                        for s in row["scores"] if s["best"])
        self.assertGreaterEqual(best_rows, len(res["matrix"]))  # 每行至少一个最优

    def test_rule_metadata(self):
        meta = rule_metadata()
        self.assertIn("weights", meta)
        self.assertEqual(len(meta["dimensions"]), 6)


if __name__ == "__main__":
    unittest.main()
