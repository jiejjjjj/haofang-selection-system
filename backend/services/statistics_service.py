from typing import Any, Dict, List
from backend import config as C
from backend.repositories.json_store import Repository
from backend.algorithms.evaluator import LayoutEvaluator
from backend.services.catalog_service import CatalogService
from backend.services.appointment_service import AppointmentService


class StatisticsService:
    def __init__(self, repo: Repository, catalog: CatalogService, appointment: AppointmentService):
        self.repo = repo
        self.catalog = catalog
        self.appointment = appointment

    # ============================================================ 统计
    def overview(self) -> Dict[str, Any]:
        """总览统计：供首页仪表盘使用。"""
        projects = self.catalog.list_projects()
        units = self.repo.units.load_all()
        layouts = self.repo.layouts.load_all()
        ev = LayoutEvaluator()
        reports = [ev.evaluate(l) for l in layouts]

        status_counter: Dict[str, int] = {}
        for u in units:
            status_counter[u.status] = status_counter.get(u.status, 0) + 1

        grade_counter: Dict[str, int] = {}
        for r in reports:
            grade_counter[r["grade"]] = grade_counter.get(r["grade"], 0) + 1

        # 维度均分
        dim_sum: Dict[str, float] = {}
        for r in reports:
            for d in r["dimensions"]:
                dim_sum[d["key"]] = dim_sum.get(d["key"], 0.0) + d["score"]
        n = max(len(reports), 1)
        dim_avg = [
            {"key": k, "name": C.RULE_LABELS[k], "avg": round(v / n, 1)}
            for k, v in dim_sum.items()
        ]

        # 各区均价
        district: Dict[str, List[float]] = {}
        for p in projects:
            district.setdefault(p["district"], []).append(p["avg_price"])
        district_avg = [
            {"district": k, "avg_price": round(sum(v) / len(v))}
            for k, v in district.items()
        ]

        # 户型面积分布
        buckets = [(0, 70), (70, 90), (90, 110), (110, 140), (140, 999)]
        area_dist = []
        for lo, hi in buckets:
            cnt = len([l for l in layouts if lo <= l.building_area < hi])
            if lo == 0:
                label = f"{hi}㎡以下"
            elif hi >= 999:
                label = f"{lo}㎡以上"
            else:
                label = f"{lo}-{hi}㎡"
            area_dist.append({"label": label, "count": cnt})

        prices = [u.total_price for u in units]
        areas = [l.building_area for l in layouts]
        return {
            "project_count": len(projects),
            "building_count": len(self.repo.buildings.load_all()),
            "layout_count": len(layouts),
            "unit_count": len(units),
            "unit_available": status_counter.get("在售", 0),
            "appointment_count": len(self.repo.appointments.load_all()),
            "appointment_pending": len([a for a in self.repo.appointments.load_all()
                                        if a.status == "待确认"]),
            "favorite_count": len(self.repo.favorites.load_all()),
            "price_min": round(min(prices) / 10000, 1) if prices else 0,
            "price_max": round(max(prices) / 10000, 1) if prices else 0,
            "price_avg": round(sum(prices) / len(prices) / 10000, 1) if prices else 0,
            "area_min": round(min(areas), 1) if areas else 0,
            "area_max": round(max(areas), 1) if areas else 0,
            "avg_score": round(sum(r["total"] for r in reports) / n, 1),
            "by_status": status_counter,
            "by_grade": grade_counter,
            "dim_avg": dim_avg,
            "district_avg": sorted(district_avg, key=lambda x: -x["avg_price"]),
            "area_dist": area_dist,
        }


    # ============================================================ 后台
    def dashboard(self) -> Dict[str, Any]:
        """后台管理首页数据。"""
        appts = self.appointment.list_appointments()
        return {
            "overview": self.overview(),
            "recent_appointments": appts[:8],
            "timeline": self._appointment_timeline(appts),
        }

    @staticmethod
    def _appointment_timeline(appts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """按日期统计预约量（近 7 个自然日，含 0 值）。"""
        import datetime
        counter: Dict[str, int] = {}
        for a in appts:
            vt = (a.get("visit_time") or "")[:10]
            if vt:
                counter[vt] = counter.get(vt, 0) + 1
        today = datetime.date.today()
        out = []
        for i in range(6, -1, -1):
            d = (today + datetime.timedelta(days=i - 6)).isoformat()
            out.append({"date": d[5:], "count": counter.get(d, 0)})
        # 若实际预约日期不在近 7 天内，则按已有日期直接展示
        if sum(x["count"] for x in out) == 0 and counter:
            out = [{"date": k[5:], "count": v} for k, v in sorted(counter.items())][-7:]
        return out
