from typing import Any, Dict, List, Optional
from backend import config as C
from backend.models.entities import UserProfile
from backend.repositories.json_store import Repository
from backend.algorithms.advisor import Advisor, advisor_metadata
from backend.algorithms.evaluator import LayoutEvaluator, rule_metadata
from backend.algorithms.sort_bench import ALGORITHM_LABELS
from backend.services.catalog_service import CatalogService


class EvaluationService:
    def __init__(self, repo: Repository, catalog: CatalogService):
        self.repo = repo
        self.catalog = catalog

    # ============================================================ 评估
    def evaluate_layout(self, layout_id: str, weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        lay = self.repo.layouts.find(layout_id)
        if lay is None:
            return {"error": "户型不存在"}
        report = LayoutEvaluator(weights).evaluate(lay)
        report["layout"] = lay.to_dict()
        return report

    def evaluate_unit(self, unit_id: str, weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        u = self.repo.units.find(unit_id)
        if u is None:
            return {"error": "房源不存在"}
        lay = self.repo.layouts.find(u.layout_id)
        if lay is None:
            return {"error": "户型不存在"}
        lay = lay.oriented(u.orientation)
        r = LayoutEvaluator(weights).evaluate(lay)
        r["layout"] = lay.to_dict()
        r["unit"] = u.to_dict()
        return r

    def compare_layouts(self, layout_ids: List[str], weights: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
        if len(layout_ids) > C.MAX_COMPARE:
            layout_ids = layout_ids[:C.MAX_COMPARE]
        lays = [self.repo.layouts.find(i) for i in layout_ids]
        lays = [l for l in lays if l is not None]
        if not lays:
            return {"error": "请选择要对比的户型"}
        res = LayoutEvaluator(weights).compare(lays)
        # 补充每个户型的房源数
        units = self.repo.units.load_all()
        for l in res["layouts"]:
            same = [u for u in units if u.layout_id == l["id"] and u.status == "在售"]
            l["unit_available"] = len(same)
            l["price_min"] = round(min((u.total_price for u in same), default=0) / 10000, 1)
        return res

    def rule_info(self) -> Dict[str, Any]:
        return {
            "evaluator": rule_metadata(),
            "advisor": advisor_metadata(),
            "sort_algorithms": ALGORITHM_LABELS,
        }

    # ============================================================ 顾问
    def advise(self, profile: Dict[str, Any], top_n: int = 6) -> Dict[str, Any]:
        up = UserProfile.from_dict(profile)
        advisor = Advisor(weights=up.weights or None)
        units = self.repo.units.load_all()
        res = advisor.recommend(
            up, units, self.catalog.layout_map(), self.catalog.building_map(), top_n=top_n
        )
        # 补充楼盘名
        projects = {p.id: p.name for p in self.repo.projects.load_all()}
        for it in res["recommendations"]:
            it["project_name"] = projects.get(it["project_id"], "")
        return res
