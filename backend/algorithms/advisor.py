"""智能选房顾问。

对应课题十一创新点"智能选房顾问：结合用户家庭结构、预算和偏好，
AI 推荐最合适的户型和楼层"。

实现方式为可解释的加权评分模型（本地规则引擎）：
    推荐总分 = 户型质量分 × w1 + 预算契合 × w2 + 面积契合 × w3
             + 楼层契合 × w4 + 朝向契合 × w5

每个子项均输出 [0,100] 分与一句理由，最终给出 Top-N 推荐清单及选购建议。
相比黑盒模型，该做法的优势是：零依赖、可解释、可调参、结果稳定可复现。
"""
from typing import Any, Dict, List, Optional

from backend import config as C
from backend.models.entities import Building, Layout, Unit, UserProfile
from backend.algorithms.evaluator import LayoutEvaluator, _clamp, _lerp_score, _normalize_map

def normalize_advisor_weights(weights: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """归一化顾问推荐权重。"""
    base = dict(C.DEFAULT_ADVISOR_WEIGHTS)
    if weights:
        picked = {k: float(v) for k, v in weights.items() if k in base and float(v) >= 0}
        if picked and sum(picked.values()) > 0:
            base.update(picked)
    return _normalize_map(base, C.DEFAULT_ADVISOR_WEIGHTS)


# =================================================================== 契合度子项
def fit_budget(total_price_yuan: float, lo_wan: float, hi_wan: float) -> tuple:
    """预算契合度：总价落在预算区间内为满分，超出按比例衰减。"""
    price_wan = total_price_yuan / 10000.0
    if hi_wan <= 0:
        return 70.0, f"未设置预算上限，总价 {price_wan:.0f} 万元仅供参考。"
    if lo_wan <= price_wan <= hi_wan:
        # 落在区间内，越接近中位越优（略）
        mid = (lo_wan + hi_wan) / 2
        span = max((hi_wan - lo_wan) / 2, 1)
        dev = abs(price_wan - mid) / span
        return round(100 - 8 * dev, 1), (
            f"总价 {price_wan:.0f} 万元落在预算区间 {lo_wan:.0f}–{hi_wan:.0f} 万元内，压力可控。"
        )
    if price_wan < lo_wan:
        gap = (lo_wan - price_wan) / max(lo_wan, 1)
        s = _clamp(100 - gap * 90)
        return round(s, 1), (
            f"总价 {price_wan:.0f} 万元低于预算下限 {lo_wan:.0f} 万元，"
            f"可能意味着面积或品质低于预期。"
        )
    over = (price_wan - hi_wan) / max(hi_wan, 1)
    s = _clamp(100 - over * 220)
    return round(s, 1), (
        f"总价 {price_wan:.0f} 万元超出预算上限 {hi_wan:.0f} 万元约 "
        f"{over:.0%}，需评估贷款承受能力。"
    )


def fit_area(area: float, family: str) -> tuple:
    """面积契合度：按家庭结构给出的建议面积区间。"""
    lo, hi = C.FAMILY_AREA_HINT.get(family, (60, 130))
    if lo <= area <= hi:
        return 100.0, f"建筑面积 {area:.1f}㎡ 正好落在「{family}」建议区间 {lo}–{hi}㎡。"
    if area < lo:
        d = (lo - area) / max(lo, 1)
        return round(_clamp(100 - d * 150), 1), (
            f"建筑面积 {area:.1f}㎡ 小于「{family}」建议下限 {lo}㎡，居住可能偏紧。"
        )
    d = (area - hi) / max(hi, 1)
    return round(_clamp(100 - d * 110), 1), (
        f"建筑面积 {area:.1f}㎡ 超出「{family}」建议上限 {hi}㎡，总价与打理成本偏高。"
    )


def fit_floor(floor: int, total_floors: int, pref: str) -> tuple:
    """楼层契合度。

    规则：
    - 用户指定了区间则按区间打分；
    - 同时考虑相对位置：顶层与底层各扣分（顶层隔热与渗漏风险、底层采光与私密性）。
    """
    if pref and pref != "不限" and pref in C.FLOOR_PREFERENCE:
        lo, hi = C.FLOOR_PREFERENCE[pref]
        hi = min(hi, total_floors)
        if lo <= floor <= hi:
            base = 100.0
            note = f"{pref}第 {floor} 层符合预期。"
        else:
            base = _clamp(100 - abs(floor - max(lo, min(floor, hi))) * 12)
            note = f"第 {floor} 层不属于用户偏好的{pref}范围（{lo}–{hi}层）。"
    else:
        base = 100.0
        note = f"第 {floor} 层，楼层偏好不限。"

    # 顶层/底层固有风险折减
    if total_floors > 0:
        if floor == total_floors:
            base -= 15
            note += "属顶层，需关注隔热与防水。"
        elif floor == 1:
            base -= 12
            note += "属首层，需关注采光、返潮与私密性。"
    return round(_clamp(base), 1), note


def fit_orientation(orientation: str, prefer: str) -> tuple:
    """朝向契合度：以朝向基准分为基础，完全匹配再加成。"""
    base = C.ORIENTATIONS.get(orientation, 0.6) * 100
    if orientation == prefer:
        return round(_clamp(base * 1.05), 1), f"主朝向{orientation}，与偏好完全一致。"
    pref_score = C.ORIENTATIONS.get(prefer, 0.8) * 100
    if abs(base - pref_score) <= 10:
        return round(base, 1), f"主朝向{orientation}，与偏好{prefer}接近。"
    gap = pref_score - base
    return round(_clamp(base - gap * 0.35), 1), (
        f"主朝向{orientation}，与偏好{prefer}存在差距，采光与能耗表现会有差异。"
    )


# =================================================================== 顾问主体
class Advisor:
    """智能选房顾问。"""

    def __init__(self, weights: Optional[Dict[str, float]] = None,
                 rule_weights: Optional[Dict[str, float]] = None):
        self.weights = normalize_advisor_weights(weights)
        self.evaluator = LayoutEvaluator(rule_weights)

    def recommend(
        self,
        profile: UserProfile,
        units: List[Unit],
        layouts: Dict[str, Layout],
        buildings: Dict[str, Any],
        top_n: int = 6,
    ) -> Dict[str, Any]:
        """根据用户需求对房源列表打分并返回 Top-N 推荐。

        buildings 允许传入 Building 实例或 dict，内部统一取 floors 字段，
        以便调用方（HTTP 接口层）可以灵活地传内存对象或序列化结果。
        """
        def _floors(b) -> int:
            if b is None:
                return 0
            if isinstance(b, dict):
                return int(b.get("floors") or 0)
            return int(getattr(b, "floors", 0) or 0)

        area_lo, area_hi = C.FAMILY_AREA_HINT.get(profile.family, (60, 130))
        need_bed = max(profile.min_bedrooms, C.FAMILY_MIN_BEDROOMS.get(profile.family, 1))

        # 户型质量分只算一次，避免重复评估
        quality_cache = {}
        items: List[Dict[str, Any]] = []

        for u in units:
            if u.status != "在售" or u.sold:
                continue
            layout = layouts.get(u.layout_id)
            if layout is None:
                continue
            if layout.bedrooms < need_bed:
                continue
            # 预算上限 1.5 倍以外的直接过滤，避免噪声
            if profile.budget_max > 0 and u.total_price > profile.budget_max * 10000 * 1.5:
                continue

            layout = layout.oriented(u.orientation)
            quality_key = (u.layout_id, u.orientation)
            if quality_key not in quality_cache:
                quality_cache[quality_key] = self.evaluator.evaluate(layout)
            q = quality_cache[quality_key]["total"]

            total_floors = _floors(buildings.get(u.building_id))

            s_budget, r_budget = fit_budget(u.total_price, profile.budget_min, profile.budget_max)
            s_area, r_area = fit_area(layout.building_area, profile.family)
            s_floor, r_floor = fit_floor(u.floor, total_floors, profile.floor_pref)
            s_ori, r_ori = fit_orientation(u.orientation, profile.prefer_orientation)

            w = self.weights
            dims = [
                {"key": "quality", "name": "户型质量", "score": q,
                 "weight": w["quality"], "weighted": round(q * w["quality"], 2),
                 "reason": f"户型智能评估综合得分 {q} 分。"},
                {"key": "budget", "name": "预算契合", "score": s_budget,
                 "weight": w["budget"], "weighted": round(s_budget * w["budget"], 2),
                 "reason": r_budget},
                {"key": "area", "name": "面积契合", "score": s_area,
                 "weight": w["area"], "weighted": round(s_area * w["area"], 2),
                 "reason": r_area},
                {"key": "floor", "name": "楼层契合", "score": s_floor,
                 "weight": w["floor"], "weighted": round(s_floor * w["floor"], 2),
                 "reason": r_floor},
                {"key": "orientation", "name": "朝向契合", "score": s_ori,
                 "weight": w["orientation"], "weighted": round(s_ori * w["orientation"], 2),
                 "reason": r_ori},
            ]
            total = (
                q * w["quality"]
                + s_budget * w["budget"]
                + s_area * w["area"]
                + s_floor * w["floor"]
                + s_ori * w["orientation"]
            )
            match_reasons, tradeoffs, reason_summary = self._item_rationale(dims)

            items.append({
                "unit": u.to_dict(),
                "layout": layout.to_dict(),
                "project_id": u.project_id,
                "quality": q,
                "grade": quality_cache[quality_key]["grade"],
                "score": round(total, 1),
                "dimensions": dims,
                "match_reasons": match_reasons,
                "tradeoffs": tradeoffs,
                "reason_summary": reason_summary,
                "area_hint": [area_lo, area_hi],
            })

        items.sort(key=lambda x: (-x["score"], -x["quality"], x["unit"]["total_price"], x["unit"]["id"]))
        top = items[:top_n]

        return {
            "profile": profile.to_dict(),
            "weights": dict(self.weights),
            "total_candidates": len(items),
            "recommendations": top,
            "advice": self._advice(profile, top, len(items)),
        }

    @staticmethod
    def _item_rationale(dims: List[Dict[str, Any]]):
        """基于实际分项得分与加权贡献生成匹配依据（>=2 项）与需权衡条件（>=1 项）。"""
        order = {d["key"]: idx for idx, d in enumerate(dims)}
        by_contrib = sorted(dims, key=lambda d: (-d["weighted"], -d["score"], order[d["key"]]))
        picked_major = by_contrib[:2]
        if len(by_contrib) > 2 and by_contrib[2]["score"] >= 85 and by_contrib[2]["weighted"] >= 12:
            picked_major = by_contrib[:3]

        major_keys = {d["key"] for d in picked_major}
        match_reasons = [
            {
                "key": d["key"],
                "name": d["name"],
                "score": d["score"],
                "weight": d["weight"],
                "weighted": d["weighted"],
                "text": f"{d['name']}（{d['score']}分，加权贡献 {d['weighted']} 分）：{d['reason']}",
            }
            for d in picked_major
        ]

        by_weak = sorted(dims, key=lambda d: (d["score"], d["weighted"], order[d["key"]]))
        weak_dims = [d for d in by_weak if d["score"] < 80][:2]
        if not weak_dims:
            # 若五项均在 80 分以上，仍指出相对最低的一项作为权衡参考
            fallback = next((d for d in by_weak if d["key"] not in major_keys), by_weak[0])
            weak_dims = [fallback]

        tradeoffs = [
            {
                "key": d["key"],
                "name": d["name"],
                "score": d["score"],
                "weight": d["weight"],
                "weighted": d["weighted"],
                "text": (
                    f"{d['name']}（{d['score']}分，相对偏低）：{d['reason']}"
                    if d["score"] < 80
                    else f"{d['name']}（{d['score']}分，五项中相对偏弱）：{d['reason']}"
                ),
            }
            for d in weak_dims
        ]
        summary = (
            "主要贡献：" + " ".join(m["text"] for m in match_reasons)
            + " 需权衡：" + " ".join(t["text"] for t in tradeoffs)
        )
        return match_reasons, tradeoffs, summary

    # ---------------------------------------------------------- 建议文本
    @staticmethod
    def _advice(profile: UserProfile, top: List[Dict], total: int) -> str:
        if not top:
            return (
                "当前筛选条件下没有匹配的房源。建议放宽预算上限、减少卧室数要求，"
                "或调整楼层偏好后重新评估。"
            )
        best = top[0]
        u = best["unit"]
        l = best["layout"]
        lines = [
            f"根据「{profile.family}」的家庭结构、"
            f"{profile.budget_min:.0f}–{profile.budget_max:.0f} 万元的预算区间，"
            f"以及偏好{profile.prefer_orientation}向、{profile.floor_pref}的要求，"
            f"系统在 {total} 套符合条件的房源中筛选出 {len(top)} 套重点推荐。",
            "",
            f"首选推荐：{u['building_name']} {u['floor']}层 {u['room_no']}室，"
            f"{l['name']}，建筑面积 {l['building_area']:.1f}㎡，"
            f"总价 {u['total_price'] / 10000:.1f} 万元，推荐得分 {best['score']} 分。",
        ]
        # 匹配依据与需权衡条件（直接对应首选房源实际得分）
        if best.get("match_reasons"):
            lines.append(
                "主要匹配依据：" + "；".join(m["text"] for m in best["match_reasons"])
            )
        if best.get("tradeoffs"):
            lines.append(
                "需要权衡条件：" + "；".join(t["text"] for t in best["tradeoffs"])
            )
        lines.append("")
        lines.append("备选方案：")
        for i, it in enumerate(top[1:4], start=2):
            uu = it["unit"]
            ll = it["layout"]
            lines.append(
                f"{i}. {uu['building_name']} {uu['floor']}层 {uu['room_no']}室，"
                f"{ll['name']}，{ll['building_area']:.1f}㎡，"
                f"总价 {uu['total_price'] / 10000:.1f} 万元，得分 {it['score']} 分。"
            )
        lines.append("")
        lines.append(
            "建议优先对首选房源安排实地看房，重点核实实际采光时长与小区配套；"
            "若预算可适度上浮，可同时考察第 2 顺位房源作横向比较。"
        )
        return "\n".join(lines)


# =================================================================== 规则元信息
def advisor_metadata() -> Dict[str, Any]:
    """顾问模块的元信息，供前端配置面板使用。"""
    return {
        "weights": dict(C.DEFAULT_ADVISOR_WEIGHTS),
        "families": list(C.FAMILY_AREA_HINT.keys()),
        "family_area": {k: list(v) for k, v in C.FAMILY_AREA_HINT.items()},
        "family_bedrooms": dict(C.FAMILY_MIN_BEDROOMS),
        "floor_prefs": list(C.FLOOR_PREFERENCE.keys()),
        "orientations": list(C.ORIENTATIONS.keys()),
        "dimensions": [
            {"key": "quality", "name": "户型质量", "weight": C.DEFAULT_ADVISOR_WEIGHTS["quality"]},
            {"key": "budget", "name": "预算契合", "weight": C.DEFAULT_ADVISOR_WEIGHTS["budget"]},
            {"key": "area", "name": "面积契合", "weight": C.DEFAULT_ADVISOR_WEIGHTS["area"]},
            {"key": "floor", "name": "楼层契合", "weight": C.DEFAULT_ADVISOR_WEIGHTS["floor"]},
            {"key": "orientation", "name": "朝向契合", "weight": C.DEFAULT_ADVISOR_WEIGHTS["orientation"]},
        ],
    }
