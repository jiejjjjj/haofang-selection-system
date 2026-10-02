"""应用服务层：对外统一业务接口。

UI（此处为 HTTP 接口层）只依赖本模块，不直接接触仓储与算法细节，
从而实现"界面与业务逻辑解耦"——这也是概要设计中分层的落点。
"""
import time
from typing import Any, Dict, List, Optional

from backend import config as C
from backend.models.entities import (
    Appointment,
    Favorite,
    Layout,
    Unit,
    UserProfile,
)
from backend.repositories.json_store import Repository
from backend.services.advisor import Advisor, advisor_metadata
from backend.services.evaluator import LayoutEvaluator, rule_metadata
from backend.services.sort_bench import ALGORITHM_LABELS, sort_by_key


class HaoFangService:
    """"好房子"选房系统业务服务。"""

    def __init__(self, repo: Optional[Repository] = None):
        self.repo = repo or Repository()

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
        layouts = self.layout_map()
        projects = {p.id: p for p in self.repo.projects.load_all()}
        buildings = self.building_map()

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
        try:
            rows = sort_by_key(rows, keyfunc, reverse=False, algorithm=algorithm)
        except Exception:
            rows.sort(key=keyfunc, reverse=True)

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
        units = [u for u in self.repo.units.load_all() if u.building_id == building_id]
        layouts = self.layout_map()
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
        r = self.evaluate_layout(u.layout_id, weights)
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
            up, units, self.layout_map(), self.building_map(), top_n=top_n
        )
        # 补充楼盘名
        projects = {p.id: p.name for p in self.repo.projects.load_all()}
        for it in res["recommendations"]:
            it["project_name"] = projects.get(it["project_id"], "")
        return res

    # ============================================================ 收藏
    def list_favorites(self, owner: str = "guest") -> List[Dict[str, Any]]:
        favs = [f for f in self.repo.favorites.load_all() if f.owner == owner]
        favs.sort(key=lambda f: -f.create_time)
        out = []
        for f in favs:
            detail = self.unit_detail(f.unit_id)
            if detail:
                detail["favorite_id"] = f.id
                detail["favorite_time"] = f.create_time
                out.append(detail)
        return out

    def add_favorite(self, unit_id: str, owner: str = "guest") -> Dict[str, Any]:
        if self.repo.units.find(unit_id) is None:
            return {"error": "房源不存在"}
        favs = self.repo.favorites.load_all()
        for f in favs:
            if f.unit_id == unit_id and f.owner == owner:
                return {"ok": True, "favorite_id": f.id, "duplicated": True}
        fid = self._next_id("F", [f.id for f in favs])
        self.repo.favorites.upsert(Favorite(fid, owner, unit_id, time.time()))
        return {"ok": True, "favorite_id": fid, "duplicated": False}

    def remove_favorite(self, unit_id: str, owner: str = "guest") -> Dict[str, Any]:
        favs = self.repo.favorites.load_all()
        left = [f for f in favs if not (f.unit_id == unit_id and f.owner == owner)]
        if len(left) == len(favs):
            return {"error": "未收藏该房源"}
        self.repo.favorites.save_all(left)
        return {"ok": True}

    # ============================================================ 预约看房
    def create_appointment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        unit_id = payload.get("unit_id", "")
        u = self.repo.units.find(unit_id)
        if u is None:
            return {"error": "房源不存在"}
        name = (payload.get("visitor_name") or "").strip()
        phone = (payload.get("phone") or "").strip()
        visit_time = (payload.get("visit_time") or "").strip()
        if not name:
            return {"error": "请填写看房人姓名"}
        if not (len(phone) == 11 and phone.isdigit() and phone.startswith("1")):
            return {"error": "请填写 11 位有效手机号"}
        if not visit_time:
            return {"error": "请选择看房时间"}

        appts = self.repo.appointments.load_all()
        aid = self._next_id("A", [a.id for a in appts])
        proj = self.repo.projects.find(u.project_id)
        bld = self.repo.buildings.find(u.building_id)
        a = Appointment(
            id=aid,
            unit_id=unit_id,
            project_name=proj.name if proj else "",
            building_name=bld.name if bld else u.building_name,
            room_no=u.room_no,
            visitor_name=name,
            phone=phone,
            visit_time=visit_time,
            remark=payload.get("remark", ""),
            status="待确认",
            create_time=time.time(),
            notify=f"已收到您的预约申请，置业顾问将在 2 小时内电话与您确认 {visit_time} 的看房安排。",
        )
        self.repo.appointments.upsert(a)
        return {"ok": True, "appointment": a.to_dict()}

    def list_appointments(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        appts = [a.to_dict() for a in self.repo.appointments.load_all()]
        if status:
            appts = [a for a in appts if a["status"] == status]
        appts.sort(key=lambda a: -a.get("create_time", 0))
        return appts

    def update_appointment(self, aid: str, status: str) -> Dict[str, Any]:
        if status not in C.APPOINTMENT_STATUSES:
            return {"error": f"非法状态：{status}"}
        a = self.repo.appointments.find(aid)
        if a is None:
            return {"error": "预约记录不存在"}
        a.status = status
        notify_map = {
            "已确认": "您的看房预约已确认，请按时到访售楼处，置业顾问将在门口迎接。",
            "已完成": "感谢您的到访，如需进一步咨询或安排复看，欢迎随时联系。",
            "已取消": "您的预约已取消。如需重新安排看房，可随时在系统中再次预约。",
        }
        a.notify = notify_map.get(status, a.notify)
        self.repo.appointments.upsert(a)
        return {"ok": True, "appointment": a.to_dict()}

    def delete_appointment(self, aid: str) -> Dict[str, Any]:
        ok = self.repo.appointments.remove(aid)
        return {"ok": ok} if ok else {"error": "预约记录不存在"}

    # ============================================================ 统计
    def overview(self) -> Dict[str, Any]:
        """总览统计：供首页仪表盘使用。"""
        projects = self.list_projects()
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

    def rank_layouts(self, top_n: int = 10, algorithm: str = "quick") -> List[Dict[str, Any]]:
        """户型评分排行榜（使用自研排序算法，从高到低）。"""
        rows = self.list_layouts()
        return sort_by_key(rows, lambda r: r["score"], reverse=True, algorithm=algorithm)[:top_n]

    # ============================================================ 后台
    def dashboard(self) -> Dict[str, Any]:
        """后台管理首页数据。"""
        appts = self.list_appointments()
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

    # ============================================================ 工具
    @staticmethod
    def _next_id(prefix: str, existing: List[str]) -> str:
        nums = [int(s[len(prefix):]) for s in existing
                if s.startswith(prefix) and s[len(prefix):].isdigit()]
        return f"{prefix}{(max(nums) + 1) if nums else 1:04d}"

    def seed(self) -> Dict[str, Any]:
        """一键生成演示数据。"""
        from backend.seed import build_seed_data
        data = build_seed_data()
        self.repo.projects.save_all(data["projects"])
        self.repo.buildings.save_all(data["buildings"])
        self.repo.layouts.save_all(data["layouts"])
        self.repo.units.save_all(data["units"])
        self.repo.appointments.save_all(data["appointments"])
        self.repo.favorites.save_all(data["favorites"])
        return {
            "ok": True,
            "projects": len(data["projects"]),
            "buildings": len(data["buildings"]),
            "layouts": len(data["layouts"]),
            "units": len(data["units"]),
            "appointments": len(data["appointments"]),
        }
