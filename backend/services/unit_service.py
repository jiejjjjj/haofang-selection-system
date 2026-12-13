from typing import Any, Dict, List, Optional
from backend import config as C
from backend.repositories.json_store import Repository
from backend.algorithms.evaluator import LayoutEvaluator
from backend.algorithms.sort_bench import ALGORITHM_LABELS, sort_by_key
from backend.services.catalog_service import CatalogService


class UnitService:
    def __init__(self, repo: Repository, catalog: CatalogService):
        self.repo = repo
        self.catalog = catalog

    # ============================================================ 房源
    def list_units(
        self,
        project_id: Optional[str] = None,
        building_id: Optional[str] = None,
        layout_id: Optional[str] = None,
        status: Optional[str] = None,
        orientation: Optional[str] = None,
        price_min: Optional[float] = None,
        price_max: Optional[float] = None,
        area_min: Optional[float] = None,
        area_max: Optional[float] = None,
        bedrooms: Optional[int] = None,
        keyword: Optional[str] = None,
        sort_by: str = "score",
        order: str = "desc",
        algorithm: str = C.DEFAULT_SORT_ALGORITHM,
        page: int = 1,
        page_size: int = C.PAGE_SIZE,
        with_score: bool = True,
    ) -> Dict[str, Any]:
        """房源查询。筛选 + 自研算法排序 + 分页。"""
        units = self.repo.units.load_all()
        layouts = self.catalog.layout_map()
        projects = {p.id: p for p in self.repo.projects.load_all()}
        buildings = self.catalog.building_map()

        # 质量分缓存，避免重复评估
        score_cache: Dict[str, Dict[str, Any]] = {}
        if with_score:
            ev = LayoutEvaluator()
            for lid, lay in layouts.items():
                score_cache[lid] = ev.evaluate(lay)

        rows: List[Dict[str, Any]] = []
        for u in units:
            lay = layouts.get(u.layout_id)
            if lay is None:
                continue
            if project_id and u.project_id != project_id:
                continue
            if building_id and u.building_id != building_id:
                continue
            if layout_id and u.layout_id != layout_id:
                continue
            if status and u.status != status:
                continue
            if orientation and u.orientation != orientation:
                continue
            if price_min is not None and u.total_price / 10000 < price_min:
                continue
            if price_max is not None and u.total_price / 10000 > price_max:
                continue
            if area_min is not None and lay.building_area < area_min:
                continue
            if area_max is not None and lay.building_area > area_max:
                continue
            if bedrooms is not None and lay.bedrooms != bedrooms:
                continue
            if keyword:
                pool = (u.id + u.building_name + u.room_no + lay.name
                        + projects[u.project_id].name if u.project_id in projects else u.id)
                if keyword not in pool:
                    continue

            sc = score_cache.get(u.layout_id, {})
            rows.append({
                "unit": u.to_dict(),
                "layout": {
                    "id": lay.id, "name": lay.name, "building_area": lay.building_area,
                    "inner_area": lay.inner_area, "bedrooms": lay.bedrooms,
                    "living_rooms": lay.living_rooms, "bathrooms": lay.bathrooms,
                    "orientation": lay.orientation, "features": list(lay.features),
                    "efficiency": lay.efficiency,
                },
                "project_name": projects[u.project_id].name if u.project_id in projects else "",
                "building_floors": buildings.get(u.building_id, {}).get("floors", 0),
                "score": sc.get("total", 0.0),
                "grade": sc.get("grade", "-"),
                "grade_color": sc.get("color", "#546e7a"),
            })

        # ---------------- 排序（自研算法） ----------------
        keyfunc = self._sort_key(sort_by, order)
        rows = sort_by_key(rows, keyfunc, reverse=False, algorithm=algorithm)

        total = len(rows)
        page = max(1, page)
        start = (page - 1) * page_size
        page_rows = rows[start:start + page_size]

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size if page_size else 1,
            "algorithm": algorithm,
            "algorithm_label": ALGORITHM_LABELS.get(algorithm, algorithm),
            "sort_by": sort_by,
            "order": order,
            "items": page_rows,
        }

    @staticmethod
    def _sort_key(sort_by: str, order: str):
        """构造排序键。

        约定：所有键统一按"升序排序即等于目标顺序"构造——
        需要降序的字段取负值，因此调用 sort_by_key 时恒用 reverse=False。
        这样自研排序算法始终按升序工作，逻辑最简单也最容易验证。
        """
        desc = order == "desc"
        if sort_by == "price":
            return (lambda r: -r["unit"]["total_price"]) if desc else (lambda r: r["unit"]["total_price"])
        if sort_by == "area":
            return (lambda r: -r["layout"]["building_area"]) if desc else (lambda r: r["layout"]["building_area"])
        if sort_by == "floor":
            return (lambda r: -r["unit"]["floor"]) if desc else (lambda r: r["unit"]["floor"])
        if sort_by == "bedrooms":
            return (lambda r: -r["layout"]["bedrooms"]) if desc else (lambda r: r["layout"]["bedrooms"])
        if sort_by == "efficiency":
            return (lambda r: -r["layout"]["efficiency"]) if desc else (lambda r: r["layout"]["efficiency"])
        if sort_by == "unit_price":
            return (lambda r: -r["unit"]["unit_price"]) if desc else (lambda r: r["unit"]["unit_price"])
        # 默认按评估得分
        return (lambda r: -r["score"]) if desc else (lambda r: r["score"])

    def get_unit(self, uid: str) -> Optional[Dict[str, Any]]:
        res = self.list_units(keyword=None, page_size=100000)
        for it in res["items"]:
            if it["unit"]["id"] == uid:
                return it
        return None

    def unit_detail(self, uid: str) -> Optional[Dict[str, Any]]:
        """房源详情：房源 + 户型 + 楼盘 + 评估报告。"""
        u = self.repo.units.find(uid)
        if u is None:
            return None
        lay = self.repo.layouts.find(u.layout_id)
        if lay is None:
            return None
        proj = self.repo.projects.find(u.project_id)
        bld = self.repo.buildings.find(u.building_id)
        report = LayoutEvaluator().evaluate(lay)
        ld = lay.to_dict()
        ld["efficiency"] = lay.efficiency   # 计算属性，前端展示用
        return {
            "unit": u.to_dict(),
            "layout": ld,
            "project": proj.to_dict() if proj else None,
            "building": bld.to_dict() if bld else None,
            "report": report,
        }

    def building_grid(self, building_id: str) -> Dict[str, Any]:
        """楼栋楼层平面网格：用于在线选房的"楼层-房号"视图。"""
        bld = self.repo.buildings.find(building_id)
        if bld is None:
            return {"error": "楼栋不存在"}
        units = self.repo.units.in_building(building_id)
        layouts = self.catalog.layout_map()
        by_floor: Dict[int, List[Dict[str, Any]]] = {}
        for u in units:
            lay = layouts.get(u.layout_id)
            by_floor.setdefault(u.floor, []).append({
                "unit_id": u.id,
                "room_no": u.room_no,
                "status": u.status,
                "total_price": u.total_price,
                "layout_id": u.layout_id,
                "layout_name": lay.name if lay else "",
                "building_area": lay.building_area if lay else 0,
                "bedrooms": lay.bedrooms if lay else 0,
                "orientation": u.orientation,
            })
        floors = [
            {"floor": f, "units": sorted(v, key=lambda x: x["room_no"])}
            for f, v in sorted(by_floor.items(), reverse=True)
        ]
        all_units = [x for f in floors for x in f["units"]]
        return {
            "building": bld.to_dict(),
            "floors": floors,
            "stats": {
                "total": len(all_units),
                "available": len([x for x in all_units if x["status"] == "在售"]),
                "sold": len([x for x in all_units if x["status"] != "在售"]),
            },
        }
