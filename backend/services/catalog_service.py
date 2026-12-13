from typing import Any, Dict, List, Optional
from backend.models.entities import Layout
from backend.repositories.json_store import Repository
from backend.algorithms.evaluator import LayoutEvaluator
from backend.algorithms.sort_bench import sort_by_key


class CatalogService:
    def __init__(self, repo: Repository):
        self.repo = repo

    # ============================================================ 楼盘
    def list_projects(self) -> List[Dict[str, Any]]:
        projects = [p.to_dict() for p in self.repo.projects.load_all()]
        units = self.repo.units.load_all()
        layouts = {l.id: l for l in self.repo.layouts.load_all()}
        for p in projects:
            pu = [u for u in units if u.project_id == p["id"]]
            p["unit_total"] = len(pu)
            p["unit_available"] = len([u for u in pu if u.status == "在售"])
            prices = [u.total_price for u in pu]
            p["price_min"] = round(min(prices) / 10000, 1) if prices else 0
            p["price_max"] = round(max(prices) / 10000, 1) if prices else 0
            lids = {u.layout_id for u in pu}
            p["layout_count"] = len(lids)
            areas = [layouts[i].building_area for i in lids if i in layouts]
            p["area_min"] = round(min(areas), 1) if areas else 0
            p["area_max"] = round(max(areas), 1) if areas else 0
        return projects

    def get_project(self, pid: str) -> Optional[Dict[str, Any]]:
        for p in self.list_projects():
            if p["id"] == pid:
                return p
        return None

    # ============================================================ 楼栋
    def list_buildings(self, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        blds = [b.to_dict() for b in self.repo.buildings.load_all()]
        if project_id:
            blds = [b for b in blds if b["project_id"] == project_id]
        units = self.repo.units.load_all()
        for b in blds:
            bu = [u for u in units if u.building_id == b["id"]]
            b["unit_total"] = len(bu)
            b["unit_available"] = len([u for u in bu if u.status == "在售"])
        return blds

    def building_map(self) -> Dict[str, Dict[str, Any]]:
        return {b.to_dict()["id"]: b.to_dict() for b in self.repo.buildings.load_all()}

    # ============================================================ 户型
    def list_layouts(self, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        layouts = self.repo.layouts.load_all()
        if project_id:
            layouts = [l for l in layouts if l.project_id == project_id]
        ev = LayoutEvaluator()
        out = []
        for l in layouts:
            r = ev.evaluate(l)
            d = l.to_dict()
            d["score"] = r["total"]
            d["grade"] = r["grade"]
            d["grade_color"] = r["color"]
            d["efficiency"] = l.efficiency
            out.append(d)
        return out

    def get_layout(self, lid: str) -> Optional[Dict[str, Any]]:
        return next((l for l in self.list_layouts() if l["id"] == lid), None)

    def layout_map(self) -> Dict[str, Layout]:
        return {l.id: l for l in self.repo.layouts.load_all()}


    def rank_layouts(self, top_n: int = 10, algorithm: str = "quick") -> List[Dict[str, Any]]:
        """户型评分排行榜（使用自研排序算法，从高到低）。"""
        rows = self.list_layouts()
        return sort_by_key(rows, lambda r: r["score"], reverse=True, algorithm=algorithm)[:top_n]
