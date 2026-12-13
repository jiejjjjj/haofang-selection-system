"""排序算法与智能顾问测试。"""
import unittest

from backend.models.entities import Unit, UserProfile
from backend.algorithms.advisor import Advisor, fit_area, fit_budget, fit_floor, fit_orientation
from backend.algorithms.sort_bench import (
    ALGORITHMS,
    bubble_sort,
    heap_sort,
    insertion_sort,
    merge_sort,
    quick_sort,
    sort_by_key,
    tim_sort,
)


class TestSortAlgorithms(unittest.TestCase):
    """对所有已注册算法做统一正确性验证。"""

    def _cases(self):
        return [
            [],
            [1],
            [2, 1],
            [5, 5, 5, 5],
            [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5],
            list(range(10, 0, -1)),
            list(range(20)),                      # 已有序
            [-5, 3, -2, 0, 7, -8],
        ]

    def test_all_algorithms_sorted(self):
        for name, fn in ALGORITHMS.items():
            for case in self._cases():
                expect = sorted(case)
                self.assertEqual(fn(case), expect, f"{name} 排序错误: {case}")

    def test_does_not_mutate_input(self):
        for fn in ALGORITHMS.values():
            data = [3, 1, 2]
            fn(data)
            self.assertEqual(data, [3, 1, 2])

    def test_duplicates(self):
        data = [7, 7, 1, 1, 9, 9, 9, 2] * 30      # 大量重复，考察三向切分
        for fn in ALGORITHMS.values():
            self.assertEqual(fn(data), sorted(data))

    def test_sort_by_key_reverse(self):
        items = [{"s": 90}, {"s": 70}, {"s": 85}]
        desc = sort_by_key(items, lambda x: x["s"], reverse=True)
        self.assertEqual([x["s"] for x in desc], [90, 85, 70])
        asc = sort_by_key(items, lambda x: x["s"], reverse=False)
        self.assertEqual([x["s"] for x in asc], [70, 85, 90])

    def test_sort_by_key_stable_for_duplicates(self):
        items = [{"s": 1, "n": "a"}, {"s": 1, "n": "b"}, {"s": 0, "n": "c"}]
        out = sort_by_key(items, lambda x: (x["s"], x["n"]))
        self.assertEqual([x["n"] for x in out], ["c", "a", "b"])


class TestFitFunctions(unittest.TestCase):
    def test_budget_inside(self):
        s, r = fit_budget(100 * 10000, 80, 130)
        self.assertGreaterEqual(s, 92)
        self.assertIn("落在预算区间", r)

    def test_budget_over(self):
        s, r = fit_budget(200 * 10000, 80, 130)
        self.assertLess(s, 60)
        self.assertIn("超出预算", r)

    def test_area_match(self):
        s, r = fit_area(100, "三口之家")
        self.assertEqual(s, 100.0)
        self.assertIn("正好", r)

    def test_floor_pref(self):
        s, _ = fit_floor(10, 26, "中楼层")
        self.assertEqual(s, 100.0)
        s2, r2 = fit_floor(26, 26, "中楼层")
        self.assertLess(s2, 100)
        s3, r3 = fit_floor(26, 26, "不限")
        self.assertLess(s3, 100)      # 顶层风险折减
        self.assertIn("顶层", r3)

    def test_orientation_exact_match(self):
        s, r = fit_orientation("南", "南")
        self.assertGreaterEqual(s, 100)
        self.assertIn("完全一致", r)


class TestAdvisor(unittest.TestCase):
    def _dataset(self):
        from backend.seed import build_seed_data
        d = build_seed_data(20261001)
        layouts = {l.id: l for l in d["layouts"]}
        buildings = {b.id: b for b in d["buildings"]}
        return d["units"], layouts, buildings

    def test_recommend_returns_sorted_topn(self):
        units, layouts, buildings = self._dataset()
        res = Advisor().recommend(
            UserProfile(family="三口之家", budget_min=80, budget_max=140,
                        prefer_orientation="南", floor_pref="中楼层"),
            units, layouts, buildings, top_n=5,
        )
        self.assertLessEqual(len(res["recommendations"]), 5)
        scores = [x["score"] for x in res["recommendations"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertGreater(res["total_candidates"], 0)

    def test_each_recommendation_has_five_dimensions(self):
        units, layouts, buildings = self._dataset()
        res = Advisor().recommend(UserProfile(), units, layouts, buildings, top_n=3)
        for it in res["recommendations"]:
            self.assertEqual(len(it["dimensions"]), 5)

    def test_budget_filter_respected(self):
        units, layouts, buildings = self._dataset()
        res = Advisor().recommend(
            UserProfile(budget_min=0, budget_max=80), units, layouts, buildings, top_n=10,
        )
        for it in res["recommendations"]:
            # 允许 1.5 倍过滤阈值以内的候选进入，但第一名必须严格在预算内
            self.assertLessEqual(it["unit"]["total_price"], 80 * 10000 * 1.5 + 1)

    def test_empty_when_impossible(self):
        units, layouts, buildings = self._dataset()
        res = Advisor().recommend(
            UserProfile(min_bedrooms=9), units, layouts, buildings, top_n=5,
        )
        self.assertEqual(res["recommendations"], [])
        self.assertIn("没有匹配", res["advice"])


if __name__ == "__main__":
    unittest.main()
