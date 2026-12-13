"""户型智能评估引擎。

本模块是系统的算法核心，对应课题十一的"规则打分模块"与
"AI 生成户型评估规则代码 / 自动生成对比报告"两个创新点。

设计思路
--------
把户型评估拆成 6 个可解释的维度，每个维度输出 [0, 100] 的分数，
再按可配置权重加权求和得到总分。每个维度同时产出一句"评分理由"，
从而让结果具备可解释性——这正是课题要求中"展示评分明细"的落点。

六个维度：
    1. 采光条件 daylight       —— 外窗数量与南向面宽
    2. 通风效果 ventilation    —— 南北通透性、进深面宽比、双面开窗
    3. 空间动线 circulation    —— 动静分区、过道占比、门厅完整性
    4. 面积得房率 efficiency   —— 套内/建筑面积比
    5. 功能完备度 functionality—— 卧室数、双卫、独立餐厅、阳台数
    6. 朝向优劣 orientation    —— 主朝向基准表

规则可动态调整：权重由 config.DEFAULT_RULE_WEIGHTS 给出，
调用方可通过 weights 参数覆盖，实现"评估规则代码可动态调整权重"。
"""
from typing import Any, Dict, List, Optional, Tuple

from backend import config as C
from backend.models.entities import Layout, Room


# =================================================================== 工具函数
def _clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    """把数值裁剪到 [lo, hi] 区间。"""
    return max(lo, min(hi, v))


def _lerp_score(v: float, lo: float, hi: float, s_lo: float, s_hi: float) -> float:
    """线性映射：v 在 [lo, hi] 之间时，把分数从 s_lo 线性插值到 s_hi。"""
    if hi == lo:
        return s_hi
    t = (v - lo) / (hi - lo)
    t = max(0.0, min(1.0, t))
    return s_lo + t * (s_hi - s_lo)


def normalize_weights(weights: Optional[Dict[str, float]] = None) -> Dict[str, float]:
    """校验并归一化权重。

    - 未传则用默认权重；
    - 只识别已知维度，非法维度忽略；
    - 全部为 0 或全非法时回退到默认权重；
    - 归一化保证加和为 1.0。
    """
    base = dict(C.DEFAULT_RULE_WEIGHTS)
    if weights:
        picked = {k: float(v) for k, v in weights.items() if k in base and float(v) >= 0}
        if picked and sum(picked.values()) > 0:
            base.update(picked)
    total = sum(base.values())
    if total <= 0:
        return dict(C.DEFAULT_RULE_WEIGHTS)
    return {k: round(v / total, 6) for k, v in base.items()}


def grade_of(score: float) -> Tuple[str, str]:
    """按分数返回 (等级, 颜色)。"""
    for low, name, color in C.GRADE_BANDS:
        if score >= low:
            return name, color
    return "待改进", "#546e7a"


# =================================================================== 各维度评分
def score_daylight(layout: Layout) -> Tuple[float, str]:
    """采光条件。

    规则：
    - 外窗总数越多越好（12 个封顶）；
    - 南向面宽占户型面宽比例越高越好；
    - 灶卫无窗（暗厨暗卫）扣分。
    """
    windows = sum(r.windows for r in layout.rooms)
    # 外窗数量：<3 扇很难保证基本采光，8 扇以上基本满分
    s_win = _lerp_score(windows, 2, 8, 25, 100)

    # 南向面宽：客厅/主卧朝南侧的宽度总和 / 户型总面宽
    south_width = sum(
        r.w for r in layout.rooms if r.name in ("客厅", "主卧", "次卧", "书房")
        and r.y <= 0.01  # 户型图底边为南侧
    )
    ratio = south_width / layout.width if layout.width > 0 else 0.0
    s_south = _lerp_score(ratio, 0.20, 0.70, 40, 100)

    # 暗房间惩罚：厨房、卫生间没有外窗
    dark = [r for r in layout.rooms if r.name in ("厨房", "卫生间") and r.windows == 0]
    penalty = 12 * len(dark)

    score = _clamp(0.55 * s_win + 0.45 * s_south - penalty)
    reason = (
        f"全屋外窗 {windows} 扇，南向可采光面宽占比 {ratio:.0%}，"
        + (f"存在 {len(dark)} 处暗房间需扣分。" if dark else "无暗厨暗卫。")
    )
    return round(score, 1), reason


def score_ventilation(layout: Layout) -> Tuple[float, str]:
    """通风效果。

    规则：
    - 南北通透（既有南侧外窗又有北侧外窗）显著加分；
    - 进深面宽比过大不利于穿堂风，比值越小越好；
    - 双面开窗房间数量影响整体换气能力。

    判定依据：房间矩形贴哪条边，就认为该房间在该侧可能有外窗。
    以 y 接近 0 为南侧，y + h 接近 depth 为北侧。
    """
    eps = 0.01
    south_w = sum(
        r.windows for r in layout.rooms
        if r.y <= eps and r.windows > 0
    )
    north_w = sum(
        r.windows for r in layout.rooms
        if abs((r.y + r.h) - layout.depth) <= 0.6 and r.windows > 0
    )
    east_w = sum(r.windows for r in layout.rooms if abs((r.x + r.w) - layout.width) <= 0.6)
    west_w = sum(r.windows for r in layout.rooms if r.x <= eps)

    # 通透性：南北两侧都有外窗即为通透
    if south_w > 0 and north_w > 0:
        s_through = 100.0
    elif (south_w > 0 and (east_w > 0 or west_w > 0)) or (north_w > 0 and (east_w > 0 or west_w > 0)):
        s_through = _lerp_score(south_w + north_w + east_w + west_w, 2, 6, 55, 88)
    else:
        s_through = 40.0

    # 进深面宽比：1.2 以内很好，2.0 以上较差
    dpr = layout.depth / layout.width if layout.width > 0 else 2.0
    s_dpr = _lerp_score(dpr, 1.0, 2.2, 100, 35)

    # 双面开窗房间数
    facing = 0
    for r in layout.rooms:
        if r.windows <= 0:
            continue
        sides = 0
        if r.y <= eps:
            sides += 1
        if abs((r.y + r.h) - layout.depth) <= 0.6:
            sides += 1
        if r.x <= eps:
            sides += 1
        if abs((r.x + r.w) - layout.width) <= 0.6:
            sides += 1
        if sides >= 2:
            facing += 1
    s_facing = _lerp_score(facing, 0, 3, 50, 100)

    score = _clamp(0.45 * s_through + 0.33 * s_dpr + 0.22 * s_facing)
    through_txt = "南北通透" if (south_w > 0 and north_w > 0) else "非南北通透"
    reason = (
        f"{through_txt}，进深面宽比 {dpr:.2f}，"
        f"共有 {facing} 个房间实现双向采光通风。"
    )
    return round(score, 1), reason


def score_circulation(layout: Layout) -> Tuple[float, str]:
    """空间动线。

    规则：
    - 过道面积占比越低越经济（面积浪费少）；
    - 动静分区：卧室区与客餐厅区是否被过道自然分隔；
    - 玄关完整性：有独立玄关便于收纳与过渡。
    """
    total = sum(r.area for r in layout.rooms) or layout.building_area or 1.0
    hall_area = sum(r.area for r in layout.rooms if r.name in ("过道", "玄关"))
    hall_ratio = hall_area / total
    # 过道占比 8% 以内优秀，20% 以上很差
    s_hall = _lerp_score(hall_ratio, 0.20, 0.05, 40, 100)

    # 动静分区：卧室群与客厅群的横向重心是否分离
    beds = [r for r in layout.rooms if r.name in ("主卧", "次卧", "书房")]
    publics = [r for r in layout.rooms if r.name in ("客厅", "餐厅")]
    if beds and publics:
        bx = sum(r.x + r.w / 2 for r in beds) / len(beds)
        px = sum(r.x + r.w / 2 for r in publics) / len(publics)
        gap = abs(bx - px) / (layout.width or 1.0)
        s_zone = _lerp_score(gap, 0.05, 0.45, 45, 100)
        zone_txt = "动静分区清晰" if gap >= 0.30 else ("动静分区基本合理" if gap >= 0.15 else "动静区域交叠较多")
    else:
        s_zone, zone_txt = 60.0, "功能分区信息不足"

    # 玄关
    has_foyer = any(r.name == "玄关" for r in layout.rooms)
    s_foyer = 100.0 if has_foyer else 65.0

    score = _clamp(0.34 * s_hall + 0.46 * s_zone + 0.20 * s_foyer)
    reason = (
        f"交通面积占比 {hall_ratio:.0%}，{zone_txt}，"
        + ("设有独立玄关。" if has_foyer else "缺少独立玄关，入户过渡略显仓促。")
    )
    return round(score, 1), reason


def score_efficiency(layout: Layout) -> Tuple[float, str]:
    """面积得房率。"""
    eff = layout.efficiency
    # 0.72 以下很差，0.85 以上优秀
    score = _clamp(_lerp_score(eff, 0.70, 0.86, 35, 100))
    reason = (
        f"建筑面积 {layout.building_area:.1f}㎡，套内 {layout.inner_area:.1f}㎡，"
        f"得房率 {eff:.1%}。"
    )
    return round(score, 1), reason


def score_functionality(layout: Layout) -> Tuple[float, str]:
    """功能完备度。

    规则（相对建筑面积分档评价，避免小户型天然吃亏）：
    - 卧室数是否与面积匹配；
    - 双卫配置；
    - 独立餐厅；
    - 阳台数量（生活阳台 + 景观阳台）。
    """
    area = layout.building_area or 1.0
    # 参考配置：每 40 ㎡ 约 1 间卧室，90㎡ 起应配 2 卫
    expect_bed = max(1, round(area / 40))
    s_bed = _clamp(100 - max(0, expect_bed - layout.bedrooms) * 22)

    need_bath = 2 if area >= 90 else 1
    s_bath = 100.0 if layout.bathrooms >= need_bath else 62.0

    s_dining = 100.0 if layout.living_rooms >= 2 else 70.0
    balconies = sum(1 for r in layout.rooms if r.name == "阳台")
    s_balcony = _lerp_score(balconies, 0, 2, 45, 100)

    score = _clamp(0.36 * s_bed + 0.26 * s_bath + 0.16 * s_dining + 0.22 * s_balcony)
    reason = (
        f"{layout.bedrooms}室{layout.living_rooms}厅{layout.bathrooms}卫，"
        f"阳台 {balconies} 个，"
        + ("功能配置与面积段匹配。" if s_bed >= 90 and s_bath >= 90
           else "存在可优化的功能配置（如卫浴数量或卧室数量偏少）。")
    )
    return round(score, 1), reason


def score_orientation(layout: Layout) -> Tuple[float, str]:
    """朝向优劣。"""
    base = C.ORIENTATIONS.get(layout.orientation, 0.6)
    score = _clamp(base * 100)
    reason = f"主朝向为{layout.orientation}向，该朝向基准分为 {base * 100:.0f} 分。"
    return round(score, 1), reason


# 维度 -> 评分函数
SCORERS = {
    "daylight": score_daylight,
    "ventilation": score_ventilation,
    "circulation": score_circulation,
    "efficiency": score_efficiency,
    "functionality": score_functionality,
    "orientation": score_orientation,
}


# =================================================================== 主引擎
class LayoutEvaluator:
    """户型评估引擎。

    用法::

        ev = LayoutEvaluator()
        r = ev.evaluate(layout)
        r["total"]        # 总分
        r["grade"]        # 等级
        r["dimensions"]   # 各维度明细（含理由）
    """

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        self.weights = normalize_weights(weights)

    # ---------------------------------------------------------- 单户型
    def evaluate(self, layout: Layout) -> Dict[str, Any]:
        """评估单个户型，返回总分、等级、各维度明细与优势/短板。"""
        dims = []
        for key, fn in SCORERS.items():
            score, reason = fn(layout)
            dims.append({
                "key": key,
                "name": C.RULE_LABELS[key],
                "score": score,
                "weight": self.weights[key],
                "weighted": round(score * self.weights[key], 2),
                "reason": reason,
            })
        total = round(sum(d["weighted"] for d in dims), 1)
        grade, color = grade_of(total)

        ordered = sorted(dims, key=lambda d: -d["score"])
        strengths = [d for d in ordered if d["score"] >= 80][:3]
        weaks = [d for d in sorted(dims, key=lambda d: d["score"]) if d["score"] < 70][:3]

        return {
            "layout_id": layout.id,
            "layout_name": layout.name,
            "project_id": layout.project_id,
            "total": total,
            "grade": grade,
            "color": color,
            "dimensions": dims,
            "strengths": [{"name": d["name"], "score": d["score"], "reason": d["reason"]} for d in strengths],
            "weaknesses": [{"name": d["name"], "score": d["score"], "reason": d["reason"]} for d in weaks],
            "comment": self._comment(layout, total, grade, strengths, weaks),
            "rule_weights": dict(self.weights),
        }

    # ---------------------------------------------------------- 评语生成
    @staticmethod
    def _comment(layout: Layout, total: float, grade: str,
                 strengths: List[Dict], weaks: List[Dict]) -> str:
        """基于模板生成自然语言评语（"AI 生成对比报告"的本地实现）。

        做法：从评估结果中抽取结构化要点，套用可组合的语句模板。
        之所以不直接调用大模型，是为了保证系统零依赖、离线可解释、
        演示环境稳定；接口层保留了 LLM 扩展位。
        """
        seg1 = (
            f"该户型建筑面积 {layout.building_area:.1f}㎡，"
            f"{layout.bedrooms}室{layout.living_rooms}厅{layout.bathrooms}卫，"
            f"主朝向{layout.orientation}，综合得分 {total} 分，评估等级为「{grade}」。"
        )
        if strengths:
            seg2 = "主要优势体现在" + "、".join(
                f"{s['name']}（{s['score']}分）" for s in strengths
            ) + "。"
        else:
            seg2 = "各维度表现较为均衡，没有特别突出的单项。"
        if weaks:
            seg3 = "需要重点权衡的是" + "、".join(
                f"{w['name']}（{w['score']}分）" for w in weaks
            ) + "。"
        else:
            seg3 = "各项指标均处于良好水平，短板不明显。"

        if grade == "优":
            seg4 = "整体属于本项目的标杆户型，建议优先安排实地看房。"
        elif grade == "良":
            seg4 = "整体品质良好，适合作为主力候选户型。"
        elif grade == "中":
            seg4 = "整体达到居住要求，可结合价格因素综合考虑。"
        else:
            seg4 = "存在较明显的设计短板，建议与其他户型横向对比后再决策。"
        return seg1 + seg2 + seg3 + seg4

    # ---------------------------------------------------------- 批量
    def evaluate_all(self, layouts: List[Layout]) -> List[Dict[str, Any]]:
        return [self.evaluate(l) for l in layouts]

    # ---------------------------------------------------------- 对比
    def compare(self, layouts: List[Layout]) -> Dict[str, Any]:
        """多户型对比：给出一张对比表 + 结构化对比报告与选房建议。"""
        if not layouts:
            return {"error": "未选择户型"}
        reports = [self.evaluate(l) for l in layouts]

        # 对比表：行 = 维度，列 = 户型
        matrix = []
        for key in SCORERS:
            row = {
                "key": key,
                "name": C.RULE_LABELS[key],
                "weight": self.weights[key],
                "scores": [],
            }
            for l, r in zip(layouts, reports):
                d = next(x for x in r["dimensions"] if x["key"] == key)
                row["scores"].append({
                    "layout_id": l.id,
                    "value": d["score"],
                    "best": False,
                })
            best = max(x["value"] for x in row["scores"])
            for x in row["scores"]:
                x["best"] = abs(x["value"] - best) < 1e-9
            matrix.append(row)

        # 第一名与各维度冠军
        ranked = sorted(reports, key=lambda r: -r["total"])
        champion = ranked[0]
        best_by_dim = {}
        for row in matrix:
            top = max(row["scores"], key=lambda x: x["value"])
            best_by_dim[row["name"]] = top["layout_id"]

        # 建议：区分"首次置业看价格"与"改善看品质"两类取向
        by_price = sorted(
            zip(layouts, reports),
            key=lambda p: (p[0].building_area * 1.0) if p[0].building_area else 0,
        )
        report_text = self._report_text(layouts, reports, ranked, best_by_dim, matrix)

        return {
            "layouts": [l.to_dict() for l in layouts],
            "reports": reports,
            "matrix": matrix,
            "ranking": [
                {"rank": i + 1, "layout_id": r["layout_id"],
                 "layout_name": r["layout_name"], "total": r["total"], "grade": r["grade"]}
                for i, r in enumerate(ranked)
            ],
            "champion": champion["layout_id"],
            "best_by_dim": best_by_dim,
            "report_text": report_text,
            "rule_weights": dict(self.weights),
        }

    @staticmethod
    def _report_text(layouts, reports, ranked, best_by_dim, matrix) -> str:
        """生成结构化对比报告文本（本地模板合成）。"""
        name_of = {l.id: l.name for l in layouts}
        rep_of = {r["layout_id"]: r for r in reports}

        lines: List[str] = []
        lines.append("一、总体结论")
        lines.append(
            f"本次共对比 {len(layouts)} 个户型。综合评分最高的是"
            f"「{ranked[0]['layout_name']}」，得分 {ranked[0]['total']} 分"
            f"（{ranked[0]['grade']}）；最低的是「{ranked[-1]['layout_name']}」，"
            f"得分 {ranked[-1]['total']} 分（{ranked[-1]['grade']}），"
            f"两者相差 {round(ranked[0]['total'] - ranked[-1]['total'], 1)} 分。"
        )
        lines.append("")
        lines.append("二、分维度表现")
        for row in matrix:
            top = max(row["scores"], key=lambda x: x["value"])
            low = min(row["scores"], key=lambda x: x["value"])
            if top["layout_id"] == low["layout_id"]:
                lines.append(
                    f"{row['name']}：各户型差异不大，"
                    f"以「{name_of[top['layout_id']]}」的 {top['value']} 分为最佳。"
                )
            else:
                lines.append(
                    f"{row['name']}：「{name_of[top['layout_id']]}」以 {top['value']} 分领先，"
                    f"「{name_of[low['layout_id']]}」为 {low['value']} 分，"
                    f"差距 {round(top['value'] - low['value'], 1)} 分。"
                )
        lines.append("")
        lines.append("三、优势与短板")
        for l in layouts:
            r = rep_of[l.id]
            st = "、".join(f"{s['name']}{s['score']}分" for s in r["strengths"]) or "无明显突出项"
            wk = "、".join(f"{w['name']}{w['score']}分" for w in r["weaknesses"]) or "无明显短板"
            lines.append(f"「{l.name}」：优势为 {st}；短板为 {wk}。")
        lines.append("")
        lines.append("四、选房建议")
        champ = ranked[0]
        lines.append(
            f"若以居住品质优先，建议重点考虑「{champ['layout_name']}」，"
            f"其在 "
            + "、".join(
                f"{k}（{name_of[v]}）" for k, v in best_by_dim.items() if v == champ["layout_id"]
            )
            + " 等维度表现最佳。"
            if any(v == champ["layout_id"] for v in best_by_dim.values())
            else f"若以居住品质优先，建议重点考虑「{champ['layout_name']}」，其综合得分最高。"
        )
        lines.append(
            "若以总价控制优先，可关注面积段更小、单价更低的户型，"
            "并在采光、通风两项上设置底线要求（建议均不低于 70 分）。"
        )
        lines.append(
            "建议对入围户型安排实地看房，重点核实朝向、楼间距与实际采光时长，"
            "并将评估报告中的短板项作为现场考察清单。"
        )
        return "\n".join(lines)


# =================================================================== 规则元信息
def rule_metadata() -> Dict[str, Any]:
    """返回评估规则的元信息，供前端"规则配置"面板展示。"""
    return {
        "weights": dict(C.DEFAULT_RULE_WEIGHTS),
        "labels": dict(C.RULE_LABELS),
        "dimensions": [
            {
                "key": k,
                "name": C.RULE_LABELS[k],
                "weight": C.DEFAULT_RULE_WEIGHTS[k],
                "doc": (SCORERS[k].__doc__ or "").strip().split("\n")[0],
            }
            for k in C.DEFAULT_RULE_WEIGHTS
        ],
        "grades": [{"min": lo, "name": nm, "color": co} for lo, nm, co in C.GRADE_BANDS],
        "orientations": dict(C.ORIENTATIONS),
    }
