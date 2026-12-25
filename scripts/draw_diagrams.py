# -*- coding: utf-8 -*-
"""课程设计图纸生成脚本。

用纯 Python 生成 SVG 矢量图（同时导出 PNG 供 Word 使用），覆盖报告中
需要的全部图表：

    图1.1  系统业务流程图
    图1.2  系统功能模块结构图
    图1.3  顶层数据流图（DFD 0 层）
    图1.4  0 层数据流图（DFD 1 层）
    图2.1  局部 E-R 图（房源域）
    图2.2  局部 E-R 图（用户域）
    图2.3  全局 E-R 图
    图3.1  软件体系结构图（分层）
    图3.2  类图
    图4.1  户型智能评估算法流程图
    图4.2  自研快速排序程序流程图
    图4.3  选房预约状态转换图
    图4.4  评估等级判定表

输出目录：docs/diagrams/*.svg

用法::
    python scripts/draw_diagrams.py
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "diagrams"

# ---------------------------------------------------------------- 配色
BG = "#ffffff"
INK = "#1f2a30"          # 主文字
SUB = "#5b6b73"          # 次要文字
LINE = "#2f3e46"         # 线条
BLUE = "#dbeafe"
BLUE_L = "#eff6ff"
BLUE_S = "#1d4ed8"
GREEN = "#dcfce7"
GREEN_S = "#15803d"
AMBER = "#fef3c7"
AMBER_S = "#b45309"
RED = "#fee2e2"
RED_S = "#b91c1c"
PURPLE = "#ede9fe"
PURPLE_S = "#6d28d9"
TEAL = "#ccfbf1"
TEAL_S = "#0f766e"
GRAY = "#f1f5f9"
GRAY_S = "#475569"

FONT = "Microsoft YaHei, PingFang SC, Source Han Sans SC, sans-serif"
MONO = "Consolas, Courier New, monospace"


# ---------------------------------------------------------------- SVG 基元
def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def text(x, y, s, size=13, fill=INK, anchor="middle", weight="normal",
         family=None, style="") -> str:
    fam = family or FONT
    st = f' font-style="{style}"' if style else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{st}>{esc(s)}</text>')


def rect(x, y, w, h, fill=BLUE, stroke=LINE, sw=1.4, rx=6) -> str:
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" rx="{rx}"/>')


def line(x1, y1, x2, y2, stroke=LINE, sw=1.4, dash=None, marker=True) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = ' marker-end="url(#arrow)"' if marker else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}{m}/>')


def path(d, fill="none", stroke=LINE, sw=1.4, dash=None, marker=True) -> str:
    ds = f' stroke-dasharray="{dash}"' if dash else ""
    m = ' marker-end="url(#arrow)"' if marker else ""
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{ds}{m}/>')


def ellipse(cx, cy, rx, ry, fill=PURPLE, stroke=LINE, sw=1.4) -> str:
    return (f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def diamond(cx, cy, w, h, fill=AMBER, stroke=LINE, sw=1.4) -> str:
    pts = f"{cx},{cy - h/2} {cx + w/2},{cy} {cx},{cy + h/2} {cx - w/2},{cy}"
    return f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'


def cylinder(cx, cy, w, h, fill=GREEN, stroke=LINE, sw=1.4) -> str:
    """数据存储（数据库）符号。"""
    rx = w / 2
    ry = h * 0.14
    return (
        f'<path d="M {cx-rx},{cy-h/2+ry} A {rx},{ry} 0 1 1 {cx+rx},{cy-h/2+ry} '
        f'L {cx+rx},{cy+h/2-ry} A {rx},{ry} 0 1 1 {cx-rx},{cy+h/2-ry} Z" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        f'<path d="M {cx-rx},{cy-h/2+ry} A {rx},{ry} 0 0 0 {cx+rx},{cy-h/2+ry}" '
        f'fill="none" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def multiline(x, y, lines: Sequence[str], size=12, fill=INK, lh=16,
              anchor="middle", weight="normal") -> str:
    out = []
    total = len(lines)
    y0 = y - (total - 1) * lh / 2
    for i, s in enumerate(lines):
        out.append(text(x, y0 + i * lh + size * 0.36, s, size, fill, anchor, weight))
    return "".join(out)


def svg_open(w, h, title="") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}">'
        '<defs>'
        f'<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
        f'markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{LINE}"/></marker>'
        f'<marker id="arrow-open" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="9" '
        f'markerHeight="9" orient="auto-start-reverse">'
        f'<path d="M 1 1 L 11 6 L 1 11" fill="none" stroke="{LINE}" stroke-width="1.6"/></marker>'
        f'<marker id="crow" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" '
        f'markerHeight="10" orient="auto-start-reverse">'
        f'<path d="M 11 6 L 1 1 M 11 6 L 1 11 M 11 6 L 1 6" fill="none" stroke="{LINE}" '
        f'stroke-width="1.4"/></marker>'
        '</defs>'
        f'<rect width="{w}" height="{h}" fill="{BG}"/>'
    )


def svg_close() -> str:
    return "</svg>"


def write_svg(name: str, body: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / f"{name}.svg"
    p.write_text(body, encoding="utf-8")
    return p


# ================================================================== 图1.1 业务流程图
def fig_business_flow() -> Path:
    W, H = 1100, 1240
    s = [svg_open(W, H)]
    s.append(text(W / 2, 40, "图1.1  肇庆市“好房子”选房系统业务流程图", 19, INK, "middle", "bold"))

    cx = 380
    bw, bh = 320, 54
    y = 90

    def box(yy, txt, fill=BLUE, stroke=LINE, h=bh):
        return rect(cx - bw / 2, yy, bw, h, fill, stroke), yy + h / 2

    def arrow(yy1, yy2, label=""):
        out = line(cx, yy1, cx, yy2)
        if label:
            out += text(cx + 14, (yy1 + yy2) / 2 + 4, label, 11.5, SUB, "start")
        return out

    # 圆角起止
    def term(yy, txt, fill=TEAL, stroke=TEAL_S):
        r = 27
        return (f'<rect x="{cx-bw/2:.1f}" y="{yy}" width="{bw}" height="{r*2}" rx="{r}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.4"/>' +
                text(cx, yy + 34, txt, 13, INK, "middle", "bold")), yy + r * 2

    n = 26
    cur = y
    terms = []
    segments = []

    b, cur = term(cur, "开始：购房者进入系统", TEAL, TEAL_S); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "浏览楼盘列表 / 条件检索房源\n（区域、价格、面积、户型、朝向）"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    d = 74
    s.append(diamond(cx, cur + d / 2, 340, d))
    s.append(multiline(cx, cur + d / 2, ["是否已明确", "目标户型？"], 12))
    cur += d
    s.append(arrow(cur, cur + n, "否")); cur += n

    b, cur = box(cur, "进入「智能选房顾问」\n填写家庭结构 / 预算 / 偏好"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "系统按 5 项契合度加权计算\n输出 Top-N 推荐房源", GREEN, GREEN_S); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "查看户型详情\n（2D 户型图 + 面积 / 朝向 / 价格）"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "触发「户型智能评估」\n六维度打分并生成评分明细", GREEN, GREEN_S); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    d2 = 74
    s.append(diamond(cx, cur + d2 / 2, 340, d2))
    s.append(multiline(cx, cur + d2 / 2, ["评估结果是否", "满足预期？"], 12))
    cur += d2
    s.append(arrow(cur, cur + n, "否")); cur += n

    b, cur = box(cur, "加入对比清单\n生成多户型对比报告与选房建议"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n
    s.append(arrow(cur, cur + n, "是")); cur += n

    b, cur = box(cur, "收藏意向房源"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "在线预约实地看房\n（选择日期 / 时段，填写联系方式）"); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "系统校验预约信息并落库", GRAY, GRAY_S); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = box(cur, "置业顾问后台确认\n推送通知提醒购房者", GREEN, GREEN_S); s.append(b)
    s.append(arrow(cur, cur + n)); cur += n

    b, cur = term(cur, "结束：完成看房与选房", TEAL, TEAL_S); s.append(b)

    # 右侧泳道：系统后台
    rx = 830
    s.append(rect(rx - 160, 90, 320, cur - 90, "#fbfdff", LINE, 1.2, 8))
    s.append(text(rx, 118, "系统后台（后台管理端）", 13.5, INK, "middle", "bold"))
    ops = [
        (170, "楼盘 / 楼栋 / 户型信息维护"),
        (240, "房源状态维护（在售/认购/签约/锁定）"),
        (310, "评估规则权重配置与动态调整"),
        (380, "预约看房工单管理（确认/完成/取消）"),
        (450, "运营数据统计（均价、评分分布、预约量）"),
        (520, "演示数据一键重建（数据初始化）"),
    ]
    for oy, ot in ops:
        s.append(rect(rx - 140, oy, 280, 46, AMBER, AMBER_S, 1.3))
        s.append(multiline(rx, oy + 23, ot.split("\n"), 11.5))
    # 连接线
    s.append(path(f"M {cx+bw/2} 300 L {rx-140} 300", stroke=GRAY_S, dash="5,4"))
    s.append(path(f"M {cx+bw/2} 640 L {rx-140} 640", stroke=GRAY_S, dash="5,4"))
    s.append(text((cx + bw / 2 + rx - 140) / 2, 293, "房源数据", 11, SUB, "middle"))
    s.append(text((cx + bw / 2 + rx - 140) / 2, 633, "预约工单", 11, SUB, "middle"))

    # 左侧泳道：AI 评估引擎
    lx = 150
    s.append(rect(lx - 130, 90, 260, cur - 90, "#fbfdff", LINE, 1.2, 8))
    s.append(text(lx, 118, "AI 评估引擎（本地规则）", 13.5, INK, "middle", "bold"))
    eng = [
        (170, "采光 / 通风 / 动线\n得房率 / 功能 / 朝向"),
        (270, "加权求和 → 总分与等级"),
        (370, "生成自然人语言评语\n（模板化报告合成）"),
        (470, "顾问推荐模型\n（含预算/面积/楼层契合）"),
    ]
    for oy, ot in eng:
        s.append(rect(lx - 115, oy, 230, 62, PURPLE, PURPLE_S, 1.3))
        s.append(multiline(lx, oy + 31, ot.split("\n"), 11.5))
    s.append(path(f"M {cx-bw/2} 545 L {lx+115} 545", stroke=GRAY_S, dash="5,4"))
    s.append(path(f"M {cx-bw/2} 985 L {lx+115} 985", stroke=GRAY_S, dash="5,4"))
    s.append(text((cx - bw / 2 + lx + 115) / 2, 538, "户型几何数据", 11, SUB, "middle"))
    s.append(text((cx - bw / 2 + lx + 115) / 2, 978, "用户需求画像", 11, SUB, "middle"))

    s.append(svg_close())
    return write_svg("fig1-1-业务流程图", "".join(s))


# ================================================================== 图1.2 功能模块结构图
def fig_function_tree() -> Path:
    W, H = 1180, 720
    s = [svg_open(W, H)]
    s.append(text(W / 2, 38, "图1.2  系统功能模块结构图", 19, INK, "middle", "bold"))

    root_w, root_h = 360, 52
    rx, ry = W / 2 - root_w / 2, 70
    s.append(rect(rx, ry, root_w, root_h, TEAL, TEAL_S, 1.8, 8))
    s.append(text(W / 2, ry + 32, "肇庆市“好房子”项目在线选房与户型智能评估系统", 13.5, INK, "middle", "bold"))

    mods = [
        ("户型展示模块", BLUE, BLUE_S, ["2D 户型图绘制", "房间面积/朝向标注", "户型特征标签", "户型榜单一览"]),
        ("在线选房模块", BLUE, BLUE_S, ["多条件筛选检索", "自研算法排序", "楼层-房号网格选房", "收藏与模拟选房"]),
        ("规则打分模块", GREEN, GREEN_S, ["六维度评分", "权重动态调整", "评分明细与理由", "等级判定与图表"]),
        ("对比报告模块", GREEN, GREEN_S, ["多户型横向对比", "分维度最优标注", "结构化报告生成", "报告文本导出"]),
        ("预约看房模块", AMBER, AMBER_S, ["在线预约提交", "手机号校验", "后台工单管理", "通知提醒推送"]),
        ("后台管理模块", PURPLE, PURPLE_S, ["楼盘/楼栋维护", "房源状态维护", "运营数据统计", "演示数据重建"]),
    ]

    top = 190
    col_w, col_h = 176, 62
    gap = (W - 60 - len(mods) * col_w) / (len(mods) - 1)
    centers = []
    for i in range(len(mods)):
        x = 30 + i * (col_w + gap)
        centers.append(x + col_w / 2)
    # 横向汇流线
    bus_y = 150
    s.append(line(W / 2, ry + root_h, W / 2, bus_y, marker=False))
    s.append(line(centers[0], bus_y, centers[-1], bus_y, marker=False))
    for c in centers:
        s.append(line(c, bus_y, c, top))

    for i, (name, fill, stroke, leaves) in enumerate(mods):
        x = 30 + i * (col_w + gap)
        s.append(rect(x, top, col_w, col_h, fill, stroke, 1.5, 6))
        s.append(multiline(centers[i], top + col_h / 2, [name], 12.5, INK, weight="bold"))
        ly = top + col_h + 26
        for j, leaf in enumerate(leaves):
            s.append(rect(x + 8, ly + j * 52, col_w - 16, 42, "#ffffff", stroke, 1.1, 5))
            s.append(multiline(centers[i], ly + j * 52 + 21, [leaf], 11))
        s.append(line(centers[i], top + col_h, centers[i], ly - 12, marker=False))
        s.append(line(centers[i], ly - 12, centers[i], ly, marker=False))

    s.append(svg_close())
    return write_svg("fig1-2-功能模块结构图", "".join(s))


# ================================================================== 图1.3 顶层DFD
def fig_dfd_top() -> Path:
    W, H = 1080, 640
    s = [svg_open(W, H)]
    s.append(text(W / 2, 38, "图1.3  系统顶层数据流图（DFD 0 层）", 19, INK, "middle", "bold"))

    # 中心加工
    cx, cy = W / 2, H / 2 + 10
    r = 132
    s.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{GREEN}" stroke="{GREEN_S}" stroke-width="2"/>')
    s.append(multiline(cx, cy, ["0", "好房子选房与", "户型智能评估系统"], 13.5, INK, weight="bold", lh=24))

    def ext(x, y, txt, fill=BLUE, stroke=BLUE_S):
        w, h = 176, 58
        s.append(rect(x - w / 2, y - h / 2, w, h, fill, stroke, 1.6, 6))
        s.append(multiline(x, y, txt.split("\n"), 12.5, INK, weight="bold"))

    # 四个外部实体
    ext(cx, 120, "购房者\n（普通用户）")
    ext(cx, H - 70, "置业顾问\n（后台管理员）")
    ext(120, cy, "楼盘资料\n（开发商/运营方）")
    ext(W - 120, cy, "评估规则库\n（设计规范）")

    # 数据流
    flows = [
        ((cx, 149), (cx, cy - r + 6), "选房需求 / 筛选条件 / 预约信息", "left"),
        ((cx, cy + r - 6), (cx, H - 99), "房源与户型信息 / 评估报告 / 推荐结果", "left"),
        ((cx - 88, cy), (219, cy), "楼盘与房源数据", "up"),
        ((W - 210, cy - 20), (cx + 108, cy - 60), "评分规则与权重", "up"),
    ]
    for (x1, y1), (x2, y2), label, _ in flows:
        s.append(line(x1, y1, x2, y2, LINE, 1.6))
    s.append(text(cx + 20, 168, "选房需求 / 筛选条件 / 预约信息", 11.5, SUB, "start"))
    s.append(text(cx + 20, H - 86, "房源与户型信息 / 评估报告 / 推荐结果", 11.5, SUB, "start"))
    s.append(text(340, cy - 10, "楼盘与房源数据", 11.5, SUB, "middle"))
    s.append(text(cx + 190, cy - 74, "评分规则与权重", 11.5, SUB, "middle"))

    # 说明框
    s.append(rect(40, H - 62, W - 80, 44, "#fbfdff", LINE, 1.1, 6))
    s.append(text(W / 2, H - 34, "说明：顶层数据流图把整个选房系统看作一个加工，"
                                "仅描述系统与外部实体之间的输入输出数据流。", 11.5, SUB))

    s.append(svg_close())
    return write_svg("fig1-3-顶层数据流图", "".join(s))


# ================================================================== 图1.4 0层DFD
def fig_dfd_level1() -> Path:
    W, H = 1500, 1060
    s = [svg_open(W, H)]
    s.append(text(W / 2, 40, "图1.4  系统 0 层数据流图（DFD 1 层）", 19, INK, "middle", "bold"))

    # 加工：4 个主要加工，纵向排列于中间一列
    procs = [
        ("1", 680, 150, "楼盘与房源\n信息管理", BLUE, BLUE_S),
        ("2", 680, 400, "户型智能\n评估处理", GREEN, GREEN_S),
        ("3", 680, 650, "选房检索与\n智能推荐", TEAL, TEAL_S),
        ("4", 680, 900, "预约看房与\n后台管理", AMBER, AMBER_S),
    ]
    pw, ph = 230, 100
    for pid, x, y, name, fill, stroke in procs:
        s.append(rect(x - pw / 2, y - ph / 2, pw, ph, fill, stroke, 1.6, 6))
        s.append(line(x - pw / 2, y - ph / 2 + 26, x + pw / 2, y - ph / 2 + 26, stroke, 1.0, marker=False))
        s.append(text(x - pw / 2 + 10, y - ph / 2 + 19, pid, 13.5, stroke, "start", "bold"))
        s.append(multiline(x, y + 12, name.split("\n"), 13.5, INK, weight="bold"))

    # 数据存储：3 个，右侧一列，与使用它的加工同行
    stores = [
        ("D1", 1250, 150, "楼盘 / 房源数据表", GREEN),
        ("D2", 1250, 400, "评估规则与权重表", GREEN),
        ("D3", 1250, 900, "预约 / 收藏记录表", GREEN),
    ]
    for sid, x, y, name, fill in stores:
        s.append(cyclic_store(x, y, name, sid, fill))

    # 外部实体：3 个，左侧一列，与主要交互的加工同行
    ents = [
        (150, 150, ["楼盘运营方", "（数据维护）"]),
        (150, 650, ["购房者", "（普通用户）"]),
        (150, 900, ["置业顾问", "（后台管理员）"]),
    ]
    for ex, ey, lines_ in ents:
        s.append(rect(ex - 95, ey - 29, 190, 58, BLUE_L, BLUE_S, 1.5, 6))
        s.append(multiline(ex, ey, lines_, 12.5, INK, weight="bold"))

    # ---- 数据流：共 10 条，全部正交走线，互不交叉 ----
    # 经营方 -> 1
    s.append(line(245, 150, 565, 150, LINE, 1.6))
    s.append(text(405, 138, "楼盘 / 楼栋 / 户型数据", 11.5, SUB))
    # 1 <-> D1
    s.append(line(795, 150, 1150, 150, LINE, 1.6))
    s.append(text(972, 138, "楼盘 / 房源数据（读写）", 11.5, SUB))
    # 1 -> 2
    s.append(line(680, 200, 680, 350, LINE, 1.6))
    s.append(text(692, 282, "房源数据", 11.5, SUB, "start"))
    # 2 <-> D2
    s.append(line(795, 400, 1150, 400, LINE, 1.6))
    s.append(text(972, 388, "评估规则与权重（读）", 11.5, SUB))
    # 2 -> 3
    s.append(line(680, 450, 680, 600, LINE, 1.6))
    s.append(text(692, 532, "户型质量分", 11.5, SUB, "start"))
    # 购房者 <-> 3
    s.append(line(245, 650, 565, 650, LINE, 1.6))
    s.append(text(405, 638, "筛选条件 / 房源列表 · 推荐结果", 11.5, SUB))
    # D1 -> 3（经右侧通道下行，避让 D2）
    s.append(path("M 1350 150 L 1440 150 L 1440 650 L 795 650", stroke=LINE, sw=1.6))
    s.append(text(1110, 638, "房源记录（读）", 11.5, SUB))
    # 购房者 -> 4（预约申请，经左下通道）
    s.append(path("M 230 679 L 230 830 L 620 830 L 620 850", stroke=LINE, sw=1.6))
    s.append(text(430, 820, "预约申请 / 确认通知", 11.5, SUB))
    # 置业顾问 <-> 4
    s.append(line(245, 900, 565, 900, LINE, 1.6))
    s.append(text(405, 888, "工单处理 / 状态反馈", 11.5, SUB))
    # 4 <-> D3
    s.append(line(795, 900, 1150, 900, LINE, 1.6))
    s.append(text(972, 888, "预约 / 收藏记录（读写）", 11.5, SUB))

    s.append(rect(40, H - 78, W - 80, 52, "#fbfdff", LINE, 1.1, 6))
    s.append(text(W / 2, H - 56, "说明：本图将系统分解为 4 个主要加工（编号 1–4）"
                                "和 3 个数据存储（D1–D3），箭头旁标注数据流名称。", 11.5, SUB))
    s.append(text(W / 2, H - 36, "其中加工 3 涵盖选房检索、智能推荐与对比报告；"
                                "D1 汇集楼盘 / 楼栋 / 户型 / 房源数据；D3 汇集预约与收藏记录。", 11.5, SUB))

    s.append(svg_close())
    return write_svg("fig1-4-0层数据流图", "".join(s))


def cyclic_store(cx, cy, name, sid, fill=GREEN) -> str:
    """DFD 数据存储：左侧开口矩形 + 左侧编号小格。"""
    w, h = 200, 62
    x, y = cx - w / 2, cy - h / 2
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" fill="{fill}" '
        f'stroke="{LINE}" stroke-width="1.4"/>'
        f'<line x1="{x+38:.1f}" y1="{y:.1f}" x2="{x+38:.1f}" y2="{y+h:.1f}" '
        f'stroke="{LINE}" stroke-width="1.4"/>'
        f'<line x1="{x:.1f}" y1="{y+h/2:.1f}" x2="{x+38:.1f}" y2="{y+h/2:.1f}" '
        f'stroke="{LINE}" stroke-width="1.4"/>'
        + text(x + 19, y + h / 2 + 5, sid, 12, INK, "middle", "bold")
        + text(x + 38 + (w - 38) / 2, cy + 5, name, 12, INK, "middle")
    )


def flow_label(s, a, b, label, off=0):
    """画一条带标签的折线箭头（正交走线）。"""
    (x1, y1), (x2, y2) = a, b
    if abs(y1 - y2) < 2:
        s.append(line(x1, y1, x2, y2, LINE, 1.5))
        mx, my = (x1 + x2) / 2, y1 + off
    elif abs(x1 - x2) < 2:
        s.append(line(x1, y1, x2, y2, LINE, 1.5))
        mx, my = x1 + off, (y1 + y2) / 2
    else:
        my = (y1 + y2) / 2 + off
        d = f"M {x1:.1f} {y1:.1f} L {x1:.1f} {my:.1f} L {x2:.1f} {my:.1f} L {x2:.1f} {y2:.1f}"
        s.append(path(d, stroke=LINE, sw=1.5))
        mx = (x1 + x2) / 2
    if label:
        s.append(text(mx, my - 6, label, 11, SUB, "middle"))


# ================================================================== E-R 图基元
def entity_box(x, y, w, name, attrs, fill=BLUE, stroke=BLUE_S,
               pk=("id",), fk=()) -> str:
    """属性用椭圆表示，实体用矩形表示；返回 SVG 片段。"""
    out = []
    out.append(rect(x, y, w, 40, fill, stroke, 1.7, 4))
    out.append(text(x + w / 2, y + 26, name, 13.5, INK, "middle", "bold"))
    return "".join(out)


def attr_ellipse(cx, cy, txt, is_pk=False, is_fk=False) -> str:
    rw = max(52, 9 + len(txt) * 7.2)
    fill = "#fde68a" if is_pk else ("#bfdbfe" if is_fk else "#ffffff")
    stroke = "#b45309" if is_pk else ("#1d4ed8" if is_fk else LINE)
    deco = " text-decoration=\"underline\"" if is_pk else ""
    return (f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rw/2:.1f}" ry="16" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.3"/>'
            + f'<text x="{cx:.1f}" y="{cy+4.5:.1f}" font-family="{FONT}" font-size="11" '
              f'fill="{INK}" text-anchor="middle"{deco}>{esc(txt)}</text>')


def rel_diamond(cx, cy, txt, fill=AMBER, stroke=AMBER_S) -> str:
    w, h = max(96, 16 + len(txt) * 8), 52
    return (diamond(cx, cy, w, h, fill, stroke, 1.5)
            + text(cx, cy + 5, txt, 11.5, INK, "middle"))


# ================================================================== 图2.1 局部E-R（房源域）
def fig_er_local_house() -> Path:
    W, H = 1180, 860
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图2.1  局部 E-R 图（房源域）", 19, INK, "middle", "bold"))

    # 实体：楼盘
    px, py = 180, 150
    s.append(entity_box(px, py, 150, "楼盘", [], TEAL, TEAL_S))
    for i, (a, ispk) in enumerate([("楼盘编号", 1), ("楼盘名称", 0), ("所在区县", 0), ("开发商", 0), ("均价", 0), ("绿化率", 0)]):
        ax = px + 75 + (i - 2.5) * 170
        ay = py - 96
        s.append(line(px + 75, py, px + 75, py - 40, LINE, 1.1, marker=False))
        s.append(line(px + 75, py - 40, ax, ay + 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 实体：楼栋
    bx, by = 180, 380
    s.append(entity_box(bx, by, 150, "楼栋", [], BLUE, BLUE_S))
    for i, (a, ispk) in enumerate([("楼栋编号", 1), ("楼栋名称", 0), ("总层数", 0), ("每层户数", 0)]):
        ax = bx + 75 + (i - 1.5) * 180
        ay = by + 110
        s.append(line(bx + 75, by + 40, bx + 75, by + 80, LINE, 1.1, marker=False))
        s.append(line(bx + 75, by + 80, ax, ay - 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 联系：楼盘-楼栋 (1:n)
    s.append(line(px + 75, py + 40, bx + 75, by, LINE, 1.5, marker=False))
    s.append(rel_diamond(px + 75, (py + 40 + by) / 2, "包含", "#ffffff", LINE))
    s.append(text(px + 105, py + 78, "1", 13, RED_S, "middle", "bold"))
    s.append(text(bx + 105, by - 12, "n", 13, RED_S, "middle", "bold"))

    # 实体：户型
    lx, ly = 620, 380
    s.append(entity_box(lx, ly, 170, "户型", [], GREEN, GREEN_S))
    for i, (a, ispk) in enumerate([("户型编号", 1), ("建筑面积", 0), ("套内面积", 0), ("卧室数", 0), ("主朝向", 0), ("进深/面宽", 0)]):
        ax = lx + 85 + (i - 2.5) * 178
        ay = ly + 150
        s.append(line(lx + 85, ly + 40, lx + 85, ly + 92, LINE, 1.1, marker=False))
        s.append(line(lx + 85, ly + 92, ax, ay - 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 实体：房间
    rx2, ry2 = 990, 380
    s.append(entity_box(rx2, ry2, 150, "房间", [], PURPLE, PURPLE_S))
    for i, (a, ispk) in enumerate([("房间号", 1), ("房间名称", 0), ("宽", 0), ("高", 0), ("外窗数", 0)]):
        ax = rx2 + 75 + (i - 2) * 176
        ay = ry2 + 112
        s.append(line(rx2 + 75, ry2 + 40, rx2 + 75, ry2 + 82, LINE, 1.1, marker=False))
        s.append(line(rx2 + 75, ry2 + 82, ax, ay - 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 联系：户型-房间 (1:n 组成)
    s.append(line(lx + 170, ly + 20, rx2, ry2 + 20, LINE, 1.5, marker=False))
    s.append(rel_diamond((lx + 170 + rx2) / 2, ly + 20, "由…组成", "#ffffff", LINE))
    s.append(text(lx + 190, ly + 6, "1", 13, RED_S, "middle", "bold"))
    s.append(text(rx2 - 16, ry2 + 6, "n", 13, RED_S, "middle", "bold"))

    # 实体：房源
    ux, uy = 620, 640
    s.append(entity_box(ux, uy, 170, "房源（户）", [], AMBER, AMBER_S))
    for i, (a, ispk) in enumerate([("房源编号", 1), ("房号", 0), ("所在楼层", 0), ("单价", 0), ("总价", 0), ("销售状态", 0)]):
        ax = ux + 85 + (i - 2.5) * 178
        ay = uy - 100
        s.append(line(ux + 85, uy, ux + 85, uy - 42, LINE, 1.1, marker=False))
        s.append(line(ux + 85, uy - 42, ax, ay + 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 楼栋 -n- 房源
    s.append(line(bx + 150, by + 20, ux, uy + 20, LINE, 1.5, marker=False))
    s.append(rel_diamond((bx + 150 + ux) / 2, by + 20, "坐落于", "#ffffff", LINE))
    s.append(text(bx + 175, by + 6, "1", 13, RED_S, "middle", "bold"))
    s.append(text(ux - 16, uy + 6, "n", 13, RED_S, "middle", "bold"))
    # 户型 -1- 房源
    s.append(line(lx + 85, ly + 40, ux + 85, uy, LINE, 1.5, marker=False))
    s.append(rel_diamond(lx + 85, (ly + 40 + uy) / 2, "实例化为", "#ffffff", LINE))
    s.append(text(lx + 112, ly + 82, "1", 13, RED_S, "middle", "bold"))
    s.append(text(ux + 112, uy - 14, "n", 13, RED_S, "middle", "bold"))

    # 图例
    s.append(rect(60, H - 66, 420, 48, "#fbfdff", LINE, 1.1, 6))
    s.append(attr_ellipse(96, H - 42, "主键", True, False))
    s.append(attr_ellipse(196, H - 42, "普通属性", False, False))
    s.append(rect(250, H - 58, 40, 30, BLUE, BLUE_S, 1.5, 4))
    s.append(text(280, H - 38, "实体", 11.5, INK, "middle"))
    s.append(rel_diamond(370, H - 42, "联系", AMBER, AMBER_S))

    s.append(svg_close())
    return write_svg("fig2-1-局部ER图-房源域", "".join(s))


# ================================================================== 图2.2 局部E-R（用户与预约域）
def fig_er_local_user() -> Path:
    W, H = 1120, 700
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图2.2  局部 E-R 图（用户与预约域）", 19, INK, "middle", "bold"))

    # 用户
    ux, uy = 160, 300
    s.append(entity_box(ux, uy, 150, "用户（会话主体）", [], TEAL, TEAL_S))
    for i, (a, ispk) in enumerate([("用户标识", 1), ("家庭结构", 0), ("预算区间", 0), ("偏好朝向", 0)]):
        ax = ux + 75 + (i - 1.5) * 190
        ay = uy - 110
        s.append(line(ux + 75, uy, ux + 75, uy - 50, LINE, 1.1, marker=False))
        s.append(line(ux + 75, uy - 50, ax, ay + 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 预约
    ax_, ay_ = 560, 300
    s.append(entity_box(ax_, ay_, 170, "预约看房", [], AMBER, AMBER_S))
    for i, (a, ispk) in enumerate([("预约编号", 1), ("看房时间", 0), ("预约状态", 0), ("备注", 0)]):
        ax = ax_ + 85 + (i - 1.5) * 190
        ay = ay_ + 120
        s.append(line(ax_ + 85, ay_ + 40, ax_ + 85, ay_ + 84, LINE, 1.1, marker=False))
        s.append(line(ax_ + 85, ay_ + 84, ax, ay - 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 房源
    hx, hy = 900, 300
    s.append(entity_box(hx, hy, 150, "房源（户）", [], BLUE, BLUE_S))
    for i, (a, ispk) in enumerate([("房源编号", 1), ("房号", 0), ("总价", 0)]):
        ax = hx + 75 + (i - 1) * 176
        ay = hy - 110
        s.append(line(hx + 75, hy, hx + 75, hy - 50, LINE, 1.1, marker=False))
        s.append(line(hx + 75, hy - 50, ax, ay + 18, LINE, 1.1, marker=False))
        s.append(attr_ellipse(ax, ay, a, ispk))

    # 联系：用户 1 - n 预约
    s.append(line(ux + 150, uy + 20, ax_, ay_ + 20, LINE, 1.5, marker=False))
    s.append(rel_diamond((ux + 150 + ax_) / 2, uy + 20, "发起", "#ffffff", LINE))
    s.append(text(ux + 178, uy + 6, "1", 13, RED_S, "middle", "bold"))
    s.append(text(ax_ - 16, ay_ + 6, "n", 13, RED_S, "middle", "bold"))

    # 联系：预约 n - 1 房源
    s.append(line(ax_ + 170, ay_ + 20, hx, hy + 20, LINE, 1.5, marker=False))
    s.append(rel_diamond((ax_ + 170 + hx) / 2, ay_ + 20, "针对", "#ffffff", LINE))
    s.append(text(ax_ + 196, ay_ + 6, "n", 13, RED_S, "middle", "bold"))
    s.append(text(hx - 16, hy + 6, "1", 13, RED_S, "middle", "bold"))

    # 收藏：用户 n - m 房源
    s.append(path(f"M {ux+75} {uy+40} L {ux+75} 560 L {hx+75} 560 L {hx+75} {hy+40}",
                  stroke=LINE, sw=1.5))
    s.append(rel_diamond((ux + 75 + hx + 75) / 2, 560, "收藏", "#ffffff", LINE))
    s.append(text(ux + 100, uy + 80, "n", 13, RED_S, "middle", "bold"))
    s.append(text(hx + 100, hy + 80, "m", 13, RED_S, "middle", "bold"))

    s.append(svg_close())
    return write_svg("fig2-2-局部ER图-用户域", "".join(s))


# ================================================================== 图2.3 全局E-R
def fig_er_global() -> Path:
    W, H = 1300, 800
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图2.3  全局 E-R 图", 19, INK, "middle", "bold"))

    ents = {
        "楼盘": (150, 200, TEAL, TEAL_S),
        "楼栋": (150, 430, BLUE, BLUE_S),
        "户型": (560, 430, GREEN, GREEN_S),
        "房间": (1000, 430, PURPLE, PURPLE_S),
        "房源": (560, 660, AMBER, AMBER_S),
        "用户": (150, 660, TEAL, TEAL_S),
        "预约看房": (1000, 660, AMBER, AMBER_S),
    }
    for name, (x, y, fill, stroke) in ents.items():
        w = 130 if len(name) <= 3 else 156
        s.append(rect(x - w / 2, y - 24, w, 48, fill, stroke, 1.8, 5))
        s.append(text(x, y + 6, name, 14, INK, "middle", "bold"))

    def connect(a, b, label, ra="1", rb="n", dashed=False):
        (x1, y1) = ents[a][:2]
        (x2, y2) = ents[b][:2]
        # 图形边界裁剪
        def edge(x, y, tx, ty):
            dx, dy = tx - x, ty - y
            ang = math.atan2(dy, dx)
            return x + math.cos(ang) * 70, y + math.sin(ang) * 30
        ex1, ey1 = edge(x1, y1, x2, y2)
        ex2, ey2 = edge(x2, y2, x1, y1)
        s.append(line(ex1, ey1, ex2, ey2, LINE, 1.6, dash="6,4" if dashed else None, marker=False))
        mx, my = (ex1 + ex2) / 2, (ey1 + ey2) / 2
        s.append(diamond(mx, my, max(90, 16 + len(label) * 9), 46, "#ffffff", LINE, 1.5))
        s.append(text(mx, my + 5, label, 11.5, INK, "middle"))
        t = 0.24
        s.append(text(ex1 + (ex2 - ex1) * t - 8, ey1 + (ey2 - ey1) * t - 8, ra, 12.5, RED_S, "middle", "bold"))
        s.append(text(ex1 + (ex2 - ex1) * (1 - t) + 8, ey1 + (ey2 - ey1) * (1 - t) + 16, rb, 12.5, RED_S, "middle", "bold"))

    connect("楼盘", "楼栋", "包含", "1", "n")
    connect("楼栋", "房源", "坐落", "1", "n")
    connect("户型", "房源", "实例化", "1", "n")
    connect("户型", "房间", "由…组成", "1", "n")
    connect("用户", "预约看房", "发起", "1", "n")
    connect("预约看房", "房源", "针对", "n", "1")
    connect("用户", "房源", "收藏", "n", "m")
    connect("楼盘", "户型", "设计", "1", "n")
    # 楼栋-户型：允许重复出现
    connect("楼栋", "户型", "配置", "n", "m")

    s.append(rect(60, H - 56, 620, 40, "#fbfdff", LINE, 1.1, 6))
    s.append(text(370, H - 31, "说明：“配置”与“收藏”为多对多联系，"
                               "转换时独立成关系模式；其余均为一对多联系。", 11.5, SUB))

    s.append(svg_close())
    return write_svg("fig2-3-全局ER图", "".join(s))


# ================================================================== 图3.1 软件体系结构
def fig_architecture() -> Path:
    W, H = 1180, 800
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图3.1  软件体系结构图（分层架构）", 19, INK, "middle", "bold"))

    layers = [
        ("表现层\n（前端）", BLUE_L, BLUE_S, ["首页仪表盘视图", "楼盘/房源浏览视图",
                                       "户型评估视图", "智能顾问视图", "对比报告视图", "预约与收藏视图", "后台管理视图"], 130),
        ("接口层\n（REST API）", TEAL, TEAL_S, ["/api/meta", "/api/projects", "/api/layouts",
                                          "/api/units", "/api/advisor", "/api/appointments",
                                          "/api/admin"], 110),
        ("业务服务层", GREEN, GREEN_S, ["HaoFangService\n业务门面", "LayoutEvaluator\n户型评估引擎",
                                  "Advisor\n选房顾问", "SortBench\n排序算法库"], 108),
        ("数据访问层", AMBER, AMBER_S, ["Repository\n仓储集合", "JsonStore\n通用 JSON 仓储",
                                  "原子写入 / 容错读取"], 92),
        ("数据存储层", PURPLE, PURPLE_S, ["projects.json", "buildings.json", "layouts.json",
                                   "units.json", "appointments.json", "favorites.json"], 84),
    ]

    y = 70
    for title, fill, stroke, items, h in layers:
        s.append(rect(40, y, 200, h, fill, stroke, 1.7, 6))
        s.append(multiline(140, y + h / 2, title.split("\n"), 12.5, INK, weight="bold"))
        n = len(items)
        avail = W - 300
        gap = 12
        iw = (avail - (n - 1) * gap) / n
        for i, it in enumerate(items):
            x = 260 + i * (iw + gap)
            s.append(rect(x, y + 14, iw, h - 28, "#ffffff", stroke, 1.2, 5))
            s.append(multiline(x + iw / 2, y + h / 2, it.split("\n"), 10.5))
        if y > 70:
            s.append(line(W / 2, y - 22, W / 2, y - 4, LINE, 1.8, marker=False))
            s.append(f'<path d="M {W/2-7} {y-16} L {W/2+7} {y-16} L {W/2} {y-4} Z" fill="{LINE}"/>')
        y += h + 22

    s.append(text(W / 2, y + 16, "依赖方向：上层依赖下层；下层不感知上层（依赖倒置）",
                  12, SUB, "middle"))
    s.append(svg_close())
    return write_svg("fig3-1-软件体系结构图", "".join(s))


# ================================================================== 图3.2 类图
def fig_class_diagram() -> Path:
    W, H = 1380, 940
    s = [svg_open(W, H)]
    s.append(text(W / 2, 32, "图3.2  系统核心类图", 19, INK, "middle", "bold"))

    def cls(x, y, w, name, attrs, methods, fill=BLUE, stroke=BLUE_S, stereo=""):
        lh = 15
        h_name = 30
        h_attr = max(1, len(attrs)) * lh + 10
        h_meth = max(1, len(methods)) * lh + 10
        total = h_name + h_attr + h_meth
        out = [rect(x, y, w, total, "#ffffff", stroke, 1.7, 5)]
        out.append(rect(x, y, w, h_name, fill, stroke, 1.7, 5))
        out.append(f'<rect x="{x}" y="{y+h_name-5}" width="{w}" height="5" fill="{fill}"/>')
        if stereo:
            out.append(text(x + w / 2, y + 12, f"«{stereo}»", 9.5, stroke, "middle"))
            out.append(text(x + w / 2, y + 26, name, 13, INK, "middle", "bold"))
        else:
            out.append(text(x + w / 2, y + 20, name, 13, INK, "middle", "bold"))
        yy = y + h_name + 14
        for a in attrs:
            out.append(text(x + 8, yy, a, 10.5, SUB, "start", family=MONO))
            yy += lh
        yy = y + h_name + h_attr + 14
        for m in methods:
            out.append(text(x + 8, yy, m, 10.5, INK, "start", family=MONO))
            yy += lh
        return "".join(out), total

    nodes = {}

    frag, h = cls(30, 60, 250, "Layout", [
        "- id: str", "- building_area: float", "- inner_area: float",
        "- bedrooms: int", "- orientation: str", "- depth: float",
        "- width: float", "- rooms: List[Room]",
    ], [
        "+ efficiency() float", "+ total_rooms() int",
        "+ to_dict() dict", "+ from_dict(d) Layout",
    ], GREEN, GREEN_S)
    s.append(frag); nodes["Layout"] = (30, 60, 250, h)

    frag, h = cls(320, 60, 230, "Room", [
        "- name: str", "- w: float", "- h: float",
        "- x: float", "- y: float", "- windows: int",
    ], ["+ area() float", "+ to_dict() dict"], PURPLE, PURPLE_S)
    s.append(frag); nodes["Room"] = (320, 60, 230, h)

    frag, h = cls(590, 60, 230, "Unit", [
        "- id: str", "- project_id: str", "- building_id: str",
        "- layout_id: str", "- floor: int", "- room_no: str",
        "- unit_price: float", "- total_price: float", "- status: str",
    ], ["+ to_dict() dict", "+ from_dict(d) Unit"], AMBER, AMBER_S)
    s.append(frag); nodes["Unit"] = (590, 60, 230, h)

    frag, h = cls(860, 60, 220, "Project", [
        "- id: str", "- name: str", "- district: str",
        "- avg_price: float", "- total_units: int",
    ], ["+ to_dict() dict"], TEAL, TEAL_S)
    s.append(frag); nodes["Project"] = (860, 60, 220, h)

    frag, h = cls(1110, 60, 230, "Building", [
        "- id: str", "- project_id: str", "- name: str",
        "- floors: int", "- units_per_floor: int",
        "- layout_ids: List[str]",
    ], ["+ to_dict() dict"], BLUE, BLUE_S)
    s.append(frag); nodes["Building"] = (1110, 60, 230, h)

    frag, h = cls(30, 440, 260, "LayoutEvaluator", [
        "- weights: Dict[str,float]",
    ], [
        "+ evaluate(layout) dict", "+ evaluate_all(ls) List",
        "+ compare(ls) dict", "- _comment(...) str",
    ], GREEN, GREEN_S, stereo="核心算法")
    s.append(frag); nodes["LayoutEvaluator"] = (30, 440, 260, h)

    frag, h = cls(330, 440, 250, "Advisor", [
        "- weights: Dict[str,float]", "- evaluator: LayoutEvaluator",
    ], [
        "+ recommend(profile, units,", "        layouts, buildings) dict",
        "- _advice(...) str",
    ], PURPLE, PURPLE_S)
    s.append(frag); nodes["Advisor"] = (330, 440, 250, h)

    frag, h = cls(620, 440, 240, "JsonStore", [
        "- path: Path", "- model: Type",
    ], [
        "+ load_all() List", "+ save_all(items)",
        "+ find(id) / upsert(it)", "+ remove(id) bool",
    ], AMBER, AMBER_S)
    s.append(frag); nodes["JsonStore"] = (620, 440, 240, h)

    frag, h = cls(900, 440, 210, "Repository", [
        "- projects / buildings ...",
        "- units / appointments",
    ], ["+ warm_up() Dict"], AMBER, AMBER_S, stereo="仓储集合")
    s.append(frag); nodes["Repository"] = (900, 440, 210, h)

    frag, h = cls(1140, 440, 220, "SortBench", [
        "- seed: int",
    ], [
        "+ run(sizes, repeat) Dict", "+ bench_records(...) Dict",
        "- bubble/quick/heap_sort()",
    ], TEAL, TEAL_S, stereo="算法演示")
    s.append(frag); nodes["SortBench"] = (1140, 440, 220, h)

    frag, h = cls(30, 720, 300, "HaoFangService", [
        "- repo: Repository",
    ], [
        "+ list_units(筛选/排序/分页) dict",
        "+ unit_detail / evaluate_layout() dict",
        "+ advise(profile) dict    + seed() dict",
    ], BLUE, BLUE_S, stereo="业务门面")
    s.append(frag); nodes["HaoFangService"] = (30, 720, 300, h)

    frag, h = cls(380, 720, 280, "UserProfile / Appointment / Favorite", [
        "- family / budget_* / prefer_*",
        "- visitor_name / phone / visit_time",
    ], ["+ to_dict() / from_dict()"], TEAL, TEAL_S, stereo="实体")
    s.append(frag); nodes["UserProfile"] = (380, 720, 280, h)

    frag, h = cls(710, 720, 300, "HTTP Handler / Router", [
        "- routes: List[Tuple]",
    ], ["+ match(method, path)", "+ _dispatch(method)"], GRAY, GRAY_S, stereo="接口层")
    s.append(frag); nodes["Handler"] = (710, 720, 300, h)

    frag, h = cls(1060, 720, 290, "前端 App（app.js）", [
        "- state: {...}", "- VIEW_RENDERERS: {...}",
    ], ["+ goto(view, skipHash)", "+ render*() 视图渲染"], GRAY, GRAY_S, stereo="表现层")
    s.append(frag); nodes["App"] = (1060, 720, 290, h)

    # 关系连线（简单正交）
    def clink(a, b, label="", dashed=True, from_side="bottom", to_side="top"):
        x1, y1, w1, h1 = nodes[a]
        x2, y2, w2, h2 = nodes[b]
        if from_side == "bottom":
            sx, sy = x1 + w1 / 2, y1 + h1
        else:
            sx, sy = x1 + w1, y1 + h1 / 2
        if to_side == "top":
            ex, ey = x2 + w2 / 2, y2
        else:
            ex, ey = x2 + w2 / 2, y2 + h2
        my = (sy + ey) / 2
        s.append(path(f"M {sx} {sy} L {sx} {my} L {ex} {my} L {ex} {ey}",
                      stroke=GRAY_S, sw=1.3, dash="6,4" if dashed else None,
                      marker=dashed))
        if label:
            s.append(text((sx + ex) / 2 + 6, my - 5, label, 10.5, SUB, "middle"))

    s.append(text(W / 2, 40 + 0, "", 1))
    s.append(path(f"M 280 120 L 320 120", stroke=GRAY_S, sw=1.3, marker=False))
    s.append(text(300, 112, "1:n", 10, SUB, "middle"))
    s.append(path(f"M 820 190 L 820 210 L 1080 210 L 1080 60", stroke=GRAY_S, sw=1.3, marker=False))
    s.append(path(f"M 590 130 L 540 130", stroke=GRAY_S, sw=1.3, marker=False))
    s.append(text(560, 122, "n:1", 10, SUB, "middle"))

    clink("LayoutEvaluator", "Layout", "评估", True)
    clink("HaoFangService", "LayoutEvaluator", "调用", True)
    clink("HaoFangService", "Advisor", "调用", True)
    clink("HaoFangService", "Repository", "依赖", True)
    clink("Repository", "JsonStore", "组合", True)
    clink("Handler", "HaoFangService", "调用", True)
    clink("Advisor", "LayoutEvaluator", "复用", True)

    s.append(rect(40, H - 44, 560, 32, "#fbfdff", LINE, 1.1, 6))
    s.append(text(320, H - 23, "说明：实线三角为继承/实现，虚线箭头为依赖或调用关系。", 11, SUB))

    s.append(svg_close())
    return write_svg("fig3-2-类图", "".join(s))


# ================================================================== 图4.1 评估算法流程图
def fig_eval_flow() -> Path:
    W, H = 1000, 1400
    s = [svg_open(W, H)]
    s.append(text(W / 2, 36, "图4.1  户型智能评估算法流程图", 19, INK, "middle", "bold"))

    cx = 400
    bw = 330
    n = 26

    def term(y, t, fill=TEAL, stroke=TEAL_S):
        r = 26
        return (f'<rect x="{cx-bw/2}" y="{y}" width="{bw}" height="{r*2}" rx="{r}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>' +
                text(cx, y + 33, t, 13, INK, "middle", "bold")), y + r * 2

    def box(y, t, fill=BLUE, stroke=LINE, h=54):
        return rect(cx - bw / 2, y, bw, h, fill, stroke, 1.5), y + h

    def dio(y, t, h=56):
        return (f'<polygon points="{cx-bw/2+22},{y} {cx+bw/2},{y} {cx+bw/2-22},{y+h} {cx-bw/2},{y+h}" '
                f'fill="{AMBER}" stroke="{AMBER_S}" stroke-width="1.5"/>' +
                multiline(cx, y + h / 2, [t], 12)), y + h

    def dec(y, t, h=76, w=370):
        return (diamond(cx, y + h / 2, w, h, "#fef9c3", "#a16207", 1.5) +
                multiline(cx, y + h / 2, t.split("\n"), 11.5)), y + h

    def a(y1, y2, label=""):
        out = line(cx, y1, cx, y2)
        if label:
            out += text(cx + 12, (y1 + y2) / 2 + 4, label, 11, SUB, "start")
        return out

    y = 80
    frag, y = term(y, "开始：输入一个户型对象 Layout"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = dio(y, "读取默认权重表并归一化（加和为 1.0）"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "i = 1（维度序号）", GRAY, GRAY_S, 46); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = dio(y, "按第 i 个维度规则计算得分 score_i ∈ [0,100]"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "生成该维度的自然语言评分理由", GREEN, GREEN_S, 46); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "weighted_i = score_i × w_i，累加至总加权分", BLUE, LINE, 46); s.append(frag); s.append(a(y, y + n)); y += n

    frag, y = dec(y, "i < 6 ？\n（共 6 个评估维度）"); s.append(frag)
    s.append(a(y, y + n, "是")); y += n
    frag, y = box(y, "i = i + 1", GRAY, GRAY_S, 40); s.append(frag)
    # 回环
    s.append(path(f"M {cx-bw/2} {y-20} L 130 {y-20} L 130 352 L {cx-bw/2-4} 352",
                  stroke=LINE, sw=1.4))
    y += 30

    frag, y = box(y, "总分 total = Σ weighted_i（四舍五入到 1 位小数）", GREEN, GREEN_S, 54); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = dio(y, "按等级区间表匹配等级与配色（优/良/中/合格/待改进）"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "按得分降序取优势项（≥80）与短板项（<70）", BLUE, LINE, 54); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "套用模板合成自然语言评语", PURPLE, PURPLE_S, 46); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = dio(y, "输出评估报告\n（总分 / 等级 / 六维度明细 / 理由 / 评语）"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = term(y, "结束"); s.append(frag)

    # 右侧旁注
    notes = [
        (222, "维度1 采光：外窗数量 + 南向面宽占比 − 暗房间惩罚"),
        (330, "维度2 通风：南北通透性 + 进深面宽比 + 双面开窗数"),
        (438, "维度3 动线：交通面积占比 + 动静分区 + 玄关完整性"),
        (546, "维度4 得房率：套内面积 / 建筑面积"),
        (654, "维度5 功能：卧室数匹配 + 双卫 + 独立餐厅 + 阳台数"),
        (762, "维度6 朝向：朝向基准分表"),
    ]
    s.append(rect(660, 150, 320, 700, "#fbfdff", LINE, 1.2, 8))
    s.append(text(820, 176, "六维度评分规则", 12.5, INK, "middle", "bold"))
    for ny, nt in notes:
        s.append(rect(672, ny, 296, 46, "#ffffff", LINE, 1.0, 5))
        yy = ny + 15
        for k, part in enumerate(nt.split("：", 1)):
            pass
        s.append(multiline(820, ny + 23, [nt[:20], nt[20:]] if len(nt) > 20 else [nt], 10.5))

    s.append(svg_close())
    return write_svg("fig4-1-评估算法流程图", "".join(s))


# ================================================================== 图4.2 快速排序流程图
def fig_quick_sort_flow() -> Path:
    W, H = 1020, 1500
    s = [svg_open(W, H)]
    s.append(text(W / 2, 36, "图4.2  自研快速排序（三数取中 + 三向切分）程序流程图",
                  19, INK, "middle", "bold"))

    cx = 420
    bw = 340
    n = 26

    def term(y, t, fill=TEAL, stroke=TEAL_S):
        r = 26
        return (f'<rect x="{cx-bw/2}" y="{y}" width="{bw}" height="{r*2}" rx="{r}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>' +
                text(cx, y + 33, t, 13, INK, "middle", "bold")), y + r * 2

    def box(y, t, fill=BLUE, stroke=LINE, h=54, w=bw):
        return rect(cx - w / 2, y, w, h, fill, stroke, 1.5), y + h

    def dec(y, t, h=78, w=380, ccx=None):
        _cx = cx if ccx is None else ccx
        return (diamond(_cx, y + h / 2, w, h, "#fef9c3", "#a16207", 1.5) +
                multiline(_cx, y + h / 2, t.split("\n"), 11.5)), y + h

    def a(y1, y2, label="", dx=12):
        out = line(cx, y1, cx, y2)
        if label:
            out += text(cx + dx, (y1 + y2) / 2 + 4, label, 11, SUB, "start")
        return out

    y = 82
    frag, y = term(y, "开始：quick_sort(a[], lo, hi)"); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "复制入参为新数组，lo = 0, hi = n − 1", GRAY, GRAY_S, 46); s.append(frag); s.append(a(y, y + n)); y += n

    frag, y = dec(y, "lo < hi ？"); s.append(frag)
    yes_y = y
    s.append(a(y, y + n, "是")); y += n

    frag, y = dec(y, "hi − lo < 16 ？\n（小区间阈值）"); s.append(frag)
    y1 = y
    s.append(a(y, y + n, "是")); y += n
    frag, y = box(y, "对 a[lo..hi] 执行插入排序", GREEN, GREEN_S, 46); s.append(frag)
    s.append(a(y, y + n)); y += n
    frag, y = box(y, "返回（结束本层）", GRAY, GRAY_S, 40); s.append(frag)
    y += 30

    # 否分支主干继续
    main_y = y
    frag, y = box(y, "mid = (lo + hi) / 2\n三数取中：a[lo]、a[mid]、a[hi] 排序后取 a[mid] 为枢轴",
                  BLUE, LINE, 74)
    s.append(frag)
    s.append(a(y, y + n)); y += n
    frag, y = box(y, "初始化 lt = lo, i = lo, gt = hi（三向切分指针）", GRAY, GRAY_S, 46); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = dec(y, "i ≤ gt ？"); s.append(frag)
    s.append(a(y, y + n, "是")); y += n

    # 三分支
    frag, _t = dec(y + 40, "a[i] < pivot ？", 86, 340)
    s.append(frag)
    ky = y + 86
    frag, _t = box(ky, "a[lt] ↔ a[i]; lt++; i++", GREEN, GREEN_S, 44, 250)
    s.append(frag)
    y2 = ky + 44 + n
    frag, _t = dec(y2 + 40, "a[i] > pivot ？", 86, 340)
    s.append(frag)
    ky2 = y2 + 86
    frag, _t = box(ky2, "a[i] ↔ a[gt]; gt−−", RED, RED_S, 44, 250)
    s.append(frag)
    ky3 = ky2 + 44 + n
    frag, _t = box(ky3, "i++（等于枢轴，跳过）", AMBER, AMBER_S, 44, 250)
    s.append(frag)
    y = ky3 + 44 + n
    # 三条支路汇合到回环
    s.append(path(f"M {cx-125} {ky+44} L {cx-160} {ky+44} L {cx-160} {y-8} L {cx} {y-8}",
                  stroke=LINE, sw=1.3, marker=False))
    s.append(path(f"M {cx-125} {ky2+44} L {cx-160} {ky2+44} L {cx-160} {y-8}", stroke=LINE, sw=1.3, marker=False))
    s.append(path(f"M {cx-125} {ky3+44} L {cx-160} {ky3+44} L {cx-160} {y-8}", stroke=LINE, sw=1.3, marker=False))
    # 回环到 i ≤ gt
    s.append(path(f"M {cx} {y-8} L {cx+190} {y-8} L {cx+190} {ky-60} L {cx+20} {ky-60}",
                  stroke=LINE, sw=1.3))

    y += 24
    frag, y = box(y, "递归较小一侧：quick_sort(小侧)\n迭代处理较大一侧：lo / hi 指向大侧",
                  PURPLE, PURPLE_S, 60); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = box(y, "回到 while 循环（lo < hi 判定处）", GRAY, GRAY_S, 42); s.append(frag)
    y += 30
    frag, y = box(y, "循环结束：数组已升序", GREEN, GREEN_S, 44); s.append(frag); s.append(a(y, y + n)); y += n
    frag, y = term(y, "返回有序数组"); s.append(frag)

    # 说明框
    s.append(rect(660, 130, 330, 460, "#fbfdff", LINE, 1.2, 8))
    s.append(text(825, 156, "算法要点说明", 12.5, INK, "middle", "bold"))
    notes = [
        "① 三数取中：比较 a[lo]、a[mid]、a[hi]\n    并交换使三者有序，取中间值作枢轴，\n    避免在近似有序数据上退化为 O(n²)。",
        "② 三向切分：把区间划成 <pivot、\n    =pivot、>pivot 三段，房源排序中\n    大量价格/评分重复键时效率极高。",
        "③ 小区间切换插入排序：n<16 时插入\n    排序常数更小，实测提升约 8%。",
        "④ 尾递归优化：递归处理较小一侧，\n    迭代处理较大一侧，栈深降到 O(log n)。",
    ]
    yy = 178
    for t in notes:
        s.append(rect(674, yy, 302, 92, "#ffffff", LINE, 1.0, 5))
        s.append(multiline(825, yy + 46, t.split("\n"), 10.5))
        yy += 100

    s.append(svg_close())
    return write_svg("fig4-2-快速排序程序流程图", "".join(s))


# ================================================================== 图4.3 状态转换图
def fig_state_diagram() -> Path:
    W, H = 1200, 720
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图4.3  预约看房工单状态转换图", 19, INK, "middle", "bold"))

    states = {
        "待确认": (330, 250, AMBER, AMBER_S),
        "已确认": (790, 250, BLUE, BLUE_S),
        "已完成": (790, 520, GREEN, GREEN_S),
        "已取消": (330, 520, GRAY, GRAY_S),
    }
    r = 68
    for name, (x, y, fill, stroke) in states.items():
        s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.9"/>')
        s.append(text(x, y + 6, name, 15, INK, "middle", "bold"))

    # 初始状态（实心圆）
    s.append(f'<circle cx="110" cy="250" r="13" fill="{INK}"/>')
    s.append(path("M 123 250 L 258 250"))
    s.append(text(196, 240, "用户提交预约", 11.5, SUB, "middle"))

    def arrow(a, b, label, from_ang, to_ang=None, curve=0.0, lx=0, ly=0):
        (x1, y1) = states[a][:2]
        (x2, y2) = states[b][:2]
        ax_, ay_ = x1 + math.cos(math.radians(from_ang)) * r, y1 + math.sin(math.radians(from_ang)) * r
        ang2 = to_ang if to_ang is not None else (math.degrees(math.atan2(ay_ - y2, ax_ - x2)))
        bx_, by_ = x2 + math.cos(math.radians(ang2)) * r, y2 + math.sin(math.radians(ang2)) * r
        if curve:
            mx, my = (ax_ + bx_) / 2, (ay_ + by_) / 2 + curve
            s.append(path(f"M {ax_:.1f} {ay_:.1f} Q {mx:.1f} {my:.1f} {bx_:.1f} {by_:.1f}"))
            tx, ty = mx + lx, my + ly
        else:
            s.append(line(ax_, ay_, bx_, by_))
            tx, ty = (ax_ + bx_) / 2 + lx, (ay_ + by_) / 2 + ly
        s.append(text(tx, ty, label, 11.5, SUB, "middle"))

    # 待确认 -> 已确认
    arrow("待确认", "已确认", "顾问确认", 0, 180, 0, 0, -14)
    # 已确认 -> 已完成
    arrow("已确认", "已完成", "到访完成", 90, 270, 0, 26, 0)
    # 待确认 -> 已取消
    arrow("待确认", "已取消", "用户/顾问取消", 90, 270, 0, 34, 0)
    # 已确认 -> 已取消（曲线）
    arrow("已确认", "已取消", "临时取消", 135, 0, -120, 0, 16)
    # 已取消 -> 待确认（重新预约，虚线）
    (cx1, cy1) = states["已取消"][:2]
    (cx2, cy2) = states["待确认"][:2]
    s.append(path(f"M {cx1} {cy1+68} L {cx1} 640 L {cx2} 640 L {cx2} {cy2+68}",
                  stroke=SUB, sw=1.4, dash="6,4"))
    s.append(text((cx1 + cx2) / 2, 632, "重新预约（新建工单）", 11.5, SUB, "middle"))

    # 完成态
    s.append(f'<circle cx="{1080}" cy="{520}" r="10" fill="none" stroke="{INK}" stroke-width="2"/>')
    s.append(f'<circle cx="{1080}" cy="{520}" r="5" fill="{INK}"/>')
    s.append(path(f"M 858 520 L 1070 520"))
    s.append(text(960, 508, "归档", 11.5, SUB, "middle"))

    # 说明
    s.append(rect(60, H - 76, 700, 52, "#fbfdff", LINE, 1.1, 6))
    s.append(multiline(410, H - 50, [
        "说明：预约工单共 4 个稳定状态。每次状态变更均写入 notify 字段，",
        "由系统生成对应的通知提醒文案，保证购房者能及时获知进展。",
    ], 11.5, SUB))

    s.append(svg_close())
    return write_svg("fig4-3-预约状态转换图", "".join(s))


# ================================================================== 图4.4 判定表
def fig_decision_table() -> Path:
    W, H = 1260, 700
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图4.4  预约信息校验判定表", 19, INK, "middle", "bold"))

    cols = ["规则1", "规则2", "规则3", "规则4", "规则5"]
    conds = [
        ("C1  姓名非空", ["Y", "N", "Y", "Y", "Y"]),
        ("C2  手机号 11 位且以 1 开头", ["Y", "—", "N", "Y", "Y"]),
        ("C3  看房时间已选择", ["Y", "—", "—", "N", "Y"]),
        ("C4  房源状态为“在售”", ["Y", "—", "—", "—", "N"]),
    ]
    acts = [
        ("A1  提示“请填写看房人姓名”", ["", "", "", "", ""]),
        ("A2  提示“请填写 11 位有效手机号”", ["", "", "", "", ""]),
        ("A3  提示“请选择看房时间”", ["", "", "", "", ""]),
        ("A4  提示“该房源已不可预约”", ["", "", "", "", ""]),
        ("A5  创建预约工单（状态=待确认）", ["", "", "", "", ""]),
    ]

    cw = (W - 420) / len(cols)
    x0, y0 = 400, 80
    row_h = 46

    # 表头
    s.append(rect(60, y0, 340, row_h, GRAY, LINE, 1.4, 0))
    s.append(text(230, y0 + 29, "条件与动作", 13, INK, "middle", "bold"))
    for j, c in enumerate(cols):
        x = x0 + j * cw
        s.append(rect(x, y0, cw, row_h, TEAL, TEAL_S, 1.4, 0))
        s.append(text(x + cw / 2, y0 + 29, c, 12.5, INK, "middle", "bold"))

    y = y0 + row_h
    for name, vals in conds:
        s.append(rect(60, y, 340, row_h, "#ffffff", LINE, 1.2, 0))
        s.append(text(72, y + 29, name, 12, INK, "start"))
        for j, v in enumerate(vals):
            x = x0 + j * cw
            s.append(rect(x, y, cw, row_h, "#f8fafc", LINE, 1.2, 0))
            s.append(text(x + cw / 2, y + 29, v, 13, INK, "middle", "bold"))
        y += row_h

    y += 16
    for name, _ in acts:
        s.append(rect(60, y, 340, row_h, "#ffffff", LINE, 1.2, 0))
        s.append(text(72, y + 29, name, 12, INK, "start"))
        for j in range(len(cols)):
            x = x0 + j * cw
            s.append(rect(x, y, cw, row_h, "#f8fafc", LINE, 1.2, 0))
        y += row_h

    # 命中标记（X 记号）
    hits = {
        0: [4],           # 规则1 -> A5
        1: [0],           # 规则2 -> A1
        2: [1],           # 规则3 -> A2
        3: [2],           # 规则4 -> A3
        4: [3],           # 规则5 -> A4
    }
    act_y0 = y0 + row_h * (1 + len(conds)) + 16

    def cross_mark(cx_, cy_, r=11, color=GREEN_S):
        """画一个加粗的 ✗。"""
        k = r * 0.62
        return (
            f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r}" fill="{color}"/>'
            f'<path d="M {cx_-k:.1f} {cy_-k:.1f} L {cx_+k:.1f} {cy_+k:.1f}" '
            f'stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>'
            f'<path d="M {cx_+k:.1f} {cy_-k:.1f} L {cx_-k:.1f} {cy_+k:.1f}" '
            f'stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>'
        )

    for ai, cols_hit in hits.items():
        for j in cols_hit:
            x = x0 + j * cw + cw / 2
            yy = act_y0 + ai * row_h + row_h / 2
            s.append(cross_mark(x, yy))

    s.append(rect(40, H - 82, 720, 58, "#fbfdff", LINE, 1.1, 6))
    s.append(multiline(400, H - 53, [
        "说明：Y 表示条件成立，N 表示不成立，“—”表示该条件下无需判断；✗ 表示触发对应动作。",
        "规则 1 为正常情况下创建预约工单；规则 2–5 分别覆盖四类校验失败场景，均返回对应的提示语。",
    ], 11.5, SUB))

    s.append(svg_close())
    return write_svg("fig4-4-预约校验判定表", "".join(s))


# ================================================================== 图3.3 部署/运行视图
def fig_deployment() -> Path:
    W, H = 1180, 620
    s = [svg_open(W, H)]
    s.append(text(W / 2, 34, "图3.3  系统部署与运行视图", 19, INK, "middle", "bold"))

    # 客户端
    s.append(rect(50, 100, 300, 340, "#fbfdff", GRAY_S, 1.4, 8))
    s.append(text(200, 128, "客户端（浏览器）", 13, INK, "middle", "bold"))
    items = ["Chrome / Edge / Firefox", "index.html 单页应用", "css/style.css 样式层",
             "js/api.js 接口封装", "js/ui.js 组件与户型图绘制", "js/app.js 视图与交互控制"]
    for i, it in enumerate(items):
        s.append(rect(70, 150 + i * 46, 260, 38, BLUE, BLUE_S, 1.2, 5))
        s.append(multiline(200, 150 + i * 46 + 19, [it], 11.5))

    # 服务端
    s.append(rect(430, 100, 330, 340, "#fbfdff", GRAY_S, 1.4, 8))
    s.append(text(595, 128, "应用服务器（Python 进程）", 13, INK, "middle", "bold"))
    sv = ["http.server ThreadingHTTPServer", "backend/api/server.py 路由分发",
          "HaoFangService 业务门面", "LayoutEvaluator / Advisor 算法",
          "SortBench 排序算法库", "Repository / JsonStore 仓储"]
    for i, it in enumerate(sv):
        s.append(rect(450, 150 + i * 46, 290, 38, GREEN, GREEN_S, 1.2, 5))
        s.append(multiline(595, 150 + i * 46 + 19, [it], 11.5))

    # 存储
    s.append(rect(830, 100, 300, 340, "#fbfdff", GRAY_S, 1.4, 8))
    s.append(text(980, 128, "文件存储（JSON）", 13, INK, "middle", "bold"))
    st = ["backend/data/projects.json", "backend/data/buildings.json",
          "backend/data/layouts.json", "backend/data/units.json",
          "backend/data/appointments.json", "backend/data/favorites.json"]
    for i, it in enumerate(st):
        s.append(cyl_small(850, 178 + i * 46, 260, 34, it))

    # 连接
    s.append(line(350, 270, 430, 270, LINE, 2.2, marker=True))
    s.append(text(390, 258, "HTTP", 11.5, SUB, "middle"))
    s.append(text(390, 292, "JSON", 11.5, SUB, "middle"))
    s.append(line(760, 270, 830, 270, LINE, 2.2, marker=True))
    s.append(text(795, 258, "文件", 11.5, SUB, "middle"))
    s.append(text(795, 292, "读写", 11.5, SUB, "middle"))

    s.append(rect(50, 470, W - 100, 100, "#fbfdff", LINE, 1.1, 6))
    s.append(multiline(W / 2, 508, [
        "运行方式：在项目根目录执行 python main.py，服务默认监听 127.0.0.1:8760，",
        "浏览器访问 http://127.0.0.1:8760 即可使用；系统零第三方依赖，仅需 Python 3.10+ 运行环境。",
        "数据以 JSON 文件形式持久化，写入采用「临时文件 + 原子替换」策略，保证断电或中断时不损坏数据。",
    ], 12, SUB, lh=22))

    s.append(svg_close())
    return write_svg("fig3-3-部署与运行视图", "".join(s))


def cyl_small(cx, cy, w, h, label) -> str:
    return (cylinder(cx, cy, w, h, AMBER, AMBER_S, 1.2)
            + text(cx, cy + 5, label, 10.5, INK, "middle"))


# ================================================================== 图1.5 用例图
def _actor(cx, cy, name, sub="") -> str:
    """火柴人外部参与者。"""
    out = [
        f'<circle cx="{cx}" cy="{cy - 36}" r="11" fill="#ffffff" stroke="{LINE}" stroke-width="1.6"/>',
        f'<line x1="{cx}" y1="{cy - 25}" x2="{cx}" y2="{cy + 8}" stroke="{LINE}" stroke-width="1.6"/>',
        f'<line x1="{cx - 17}" y1="{cy - 13}" x2="{cx + 17}" y2="{cy - 13}" stroke="{LINE}" stroke-width="1.6"/>',
        f'<line x1="{cx}" y1="{cy + 8}" x2="{cx - 13}" y2="{cy + 30}" stroke="{LINE}" stroke-width="1.6"/>',
        f'<line x1="{cx}" y1="{cy + 8}" x2="{cx + 13}" y2="{cy + 30}" stroke="{LINE}" stroke-width="1.6"/>',
        text(cx, cy + 50, name, 12.5, INK, "middle", "bold"),
    ]
    if sub:
        out.append(text(cx, cy + 67, sub, 11, SUB, "middle"))
    return "".join(out)


def fig_use_case() -> Path:
    W, H = 1360, 900
    s = [svg_open(W, H)]
    s.append(text(W / 2, 40, "系统用例图", 19, INK, "middle", "bold"))

    # 系统边界
    bx, by, bw, bh = 400, 78, 580, 756
    s.append(rect(bx, by, bw, bh, "#ffffff", LINE, 1.6, 8))
    s.append(text(bx + bw / 2, by + 34, "好房子选房与户型智能评估系统", 14.5, INK, "middle", "bold"))

    ucs = [
        ("UC-01", "浏览与筛选楼盘"),
        ("UC-02", "查看户型智能评估"),
        ("UC-03", "生成选房推荐"),
        ("UC-04", "预约看房"),
        ("UC-05", "管理收藏"),
        ("UC-06", "后台调整评估权重"),
    ]
    cx, rx, ry = bx + bw / 2, 135, 34
    ys = [by + 92 + i * 118 for i in range(6)]
    for (uc, name), y in zip(ucs, ys):
        s.append(ellipse(cx, y, rx, ry, PURPLE, LINE, 1.5))
        s.append(text(cx, y - 7, uc, 10.5, SUB, "middle", "bold"))
        s.append(text(cx, y + 14, name, 12.5, INK, "middle", "bold"))

    # 参与者：购房者（左）关联 UC-01~05；置业顾问（右）关联 UC-06
    ax = 200
    for y in ys[:5]:
        s.append(line(ax + 22, 406, cx - rx, y, LINE, 1.5))
    s.append(_actor(ax, 406, "购房者", "（普通用户）"))
    s.append(line(1160 - 22, ys[5], cx + rx, ys[5], LINE, 1.5))
    s.append(_actor(1160, ys[5], "置业顾问", "（后台管理员）"))

    # UC-03 include UC-02：生成推荐必须调用户型评估
    s.append(path(f"M {cx} {ys[2] - ry} L {cx} {ys[1] + ry}", dash="5,4", sw=1.4))
    s.append(text(cx + 10, (ys[1] + ys[2]) / 2 + 4, "«include»", 11, SUB, "start"))

    s.append(text(W / 2, H - 24, "说明：参与者与用例的连线表示关联（association）；"
                                "UC-03 生成选房推荐时包含（«include»）UC-02 户型智能评估。", 11.5, SUB))
    s.append(svg_close())
    return write_svg("fig1-5-用例图", "".join(s))


# ================================================================== 图5.x 顺序图
def _lifeline(x, y_top, y_bot, name, sub="", fill=BLUE, stroke=BLUE_S) -> str:
    """顺序图生命线：顶部对象框 + 下方虚线。"""
    out = [
        rect(x - 95, y_top, 190, 54, fill, stroke, 1.5, 6),
        text(x, y_top + 23, name, 13, INK, "middle", "bold"),
    ]
    if sub:
        out.append(text(x, y_top + 41, sub, 10, stroke, "middle"))
    out.append(line(x, y_top + 54, x, y_bot, stroke, 1.1, dash="7,6", marker=False))
    return "".join(out)


def _seq_msg(x1, x2, y, label, dash=None) -> str:
    """顺序图消息：箭头 + 上方消息名。"""
    out = [line(x1, y, x2, y, LINE, 1.5, dash=dash)]
    if label:
        out.append(text((x1 + x2) / 2, y - 9, label, 12, INK, "middle", "bold"))
    return "".join(out)


def _seq_self(x, y, label, h=34) -> str:
    """顺序图自调用消息（折线）。"""
    out = [path(f"M {x} {y} L {x + 74} {y} L {x + 74} {y + h} L {x + 6} {y + h}", sw=1.5)]
    out.append(text(x + 84, y + h - 4, label, 11.5, INK, "start", "bold"))
    return "".join(out)


def _frag(x1, y1, x2, y2, kind, cond, fill="#fbfdff") -> str:
    """顺序图组合片段（loop / alt）。"""
    return (
        f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{x2 - x1:.1f}" height="{y2 - y1:.1f}" '
        f'fill="{fill}" stroke="{LINE}" stroke-width="1.2" rx="4"/>'
        f'<path d="M {x1:.1f} {y1:.1f} L {x1 + 62:.1f} {y1:.1f} L {x1 + 52:.1f} {y1 + 22:.1f} '
        f'L {x1:.1f} {y1 + 22:.1f} Z" fill="{AMBER}" stroke="{LINE}" stroke-width="1.2"/>'
        + text(x1 + 31, y1 + 16, kind, 11, AMBER_S, "middle", "bold")
        + text(x1 + 70, y1 + 16, cond, 11, SUB, "start")
    )


def fig_seq_recommend() -> Path:
    """顺序图：生成选房推荐（UC-03，含 «include» UC-02）。"""
    W, H = 1560, 880
    s = [svg_open(W, H)]
    s.append(text(W / 2, 36, "顺序图：生成选房推荐（UC-03，含 «include» UC-02 户型智能评估）",
                  18, INK, "middle", "bold"))

    xs = [145, 395, 645, 895, 1145, 1395]
    lanes = [
        ("购房者", "«actor»", GREEN, GREEN_S),
        ("前端 SPA", "app.js", BLUE, BLUE_S),
        ("API 路由层", "server.py", TEAL, TEAL_S),
        ("业务服务层", "HaoFangService", PURPLE, PURPLE_S),
        ("推荐 / 评估引擎", "Advisor + LayoutEvaluator", AMBER, AMBER_S),
        ("数据仓储层", "JsonStore", GRAY, GRAY_S),
    ]
    for x, (n, sub, f, st) in zip(xs, lanes):
        s.append(_lifeline(x, 62, 820, n, sub, f, st))

    A, B, C, D, E, F = xs
    s.append(_seq_msg(A, B, 172, "① 提交选房需求（家庭结构 / 预算 / 偏好）"))
    s.append(_seq_msg(B, C, 222, "② POST /api/advisor/recommend"))
    s.append(_seq_msg(C, D, 272, "③ advise(profile, top_n=6)"))
    s.append(_seq_msg(D, F, 322, "④ load_all()：房源 / 户型 / 楼栋"))
    s.append(_seq_msg(F, D, 372, "⑤ 实体集合", dash="7,5"))

    s.append(_frag(D - 130, 400, E + 140, 546, "loop", "[对每个候选户型]"))
    s.append(_seq_msg(D, E, 456, "⑥ evaluate(layout)"))
    s.append(_seq_msg(E, D, 506, "⑦ 六维得分 + 总分 + 等级", dash="7,5"))

    s.append(_seq_msg(D, E, 584, "⑧ recommend()：加权匹配排序"))
    s.append(_seq_msg(E, D, 634, "⑨ Top-N 推荐 + 选房建议", dash="7,5"))
    s.append(_seq_msg(D, C, 684, "⑩ 推荐结果", dash="7,5"))
    s.append(_seq_msg(C, B, 734, "⑪ HTTP 200 + JSON", dash="7,5"))
    s.append(_seq_msg(B, A, 784, "⑫ 推荐卡片 + 匹配度 + 建议", dash="7,5"))

    s.append(text(W / 2, 852, "说明：实线箭头为同步调用消息，虚线箭头为返回消息；"
                              "loop 片段表示对每个候选户型重复执行评估（对应 UC-03 «include» UC-02）。",
                  11.5, SUB))
    s.append(svg_close())
    return write_svg("fig5-1-顺序图-选房推荐", "".join(s))


def fig_seq_appointment() -> Path:
    """顺序图：预约看房（UC-04）。"""
    W, H = 1560, 930
    s = [svg_open(W, H)]
    s.append(text(W / 2, 36, "顺序图：预约看房（UC-04）", 18, INK, "middle", "bold"))

    xs = [180, 480, 780, 1080, 1380]
    lanes = [
        ("购房者", "«actor»", GREEN, GREEN_S),
        ("前端 SPA", "app.js", BLUE, BLUE_S),
        ("API 路由层", "server.py", TEAL, TEAL_S),
        ("业务服务层", "HaoFangService", PURPLE, PURPLE_S),
        ("数据仓储层", "JsonStore", GRAY, GRAY_S),
    ]
    for x, (n, sub, f, st) in zip(xs, lanes):
        s.append(_lifeline(x, 62, 868, n, sub, f, st))

    A, B, C, D, E = xs
    s.append(_seq_msg(A, B, 172, "① 选择房源，填写看房人信息与看房时间"))
    s.append(_seq_msg(B, C, 222, "② POST /api/appointments"))
    s.append(_seq_msg(C, D, 272, "③ create_appointment(payload)"))
    s.append(_seq_self(D, 318, "④ 校验：房源 / 姓名 / 手机号 / 时间"))

    s.append(_frag(D - 150, 372, E + 130, 840, "alt", "[输入校验通过]"))
    s.append(_seq_msg(D, E, 432, "⑤ upsert(appointment) 写入"))
    s.append(_seq_msg(E, D, 482, "⑥ 写入成功", dash="7,5"))
    s.append(_seq_msg(D, C, 532, "⑦ 工单（状态：待确认）", dash="7,5"))
    s.append(_seq_msg(C, B, 582, "⑧ HTTP 200 + 预约确认", dash="7,5"))
    s.append(_seq_msg(B, A, 632, "⑨ 预约成功提示", dash="7,5"))

    s.append(line(D - 150, 676, E + 130, 676, LINE, 1.2, dash="6,5", marker=False))
    s.append(text(E + 120, 670, "[否则]", 11, AMBER_S, "end", "bold"))
    s.append(_seq_msg(D, C, 730, "⑩ 校验失败原因", dash="7,5"))
    s.append(_seq_msg(C, B, 780, "⑪ HTTP 400 + 错误提示", dash="7,5"))
    s.append(_seq_msg(B, A, 830, "⑫ 提示用户修正输入", dash="7,5"))

    s.append(text(W / 2, 902, "说明：alt 片段表示互斥分支——校验通过则落库并返回预约工单；"
                              "校验失败（房源不存在 / 手机号非 11 位 / 未选看房时间）返回 400 错误提示。",
                  11.5, SUB))
    s.append(svg_close())
    return write_svg("fig5-2-顺序图-预约看房", "".join(s))


# ================================================================== 图3.4 组件图
def fig_component_diagram() -> Path:
    """UML 组件图：模块（组件）及其依赖关系。"""
    W, H = 1240, 820
    s = [svg_open(W, H)]
    s.append(text(W / 2, 32, "图3.4  系统组件图（模块依赖）", 19, INK, "middle", "bold"))

    def comp(x, y, w, h, mid, name, detail, fill, stroke):
        s.append(rect(x, y, w, h, fill, stroke, 1.7, 6))
        s.append(rect(x, y, 46, 24, "#ffffff", stroke, 1.4, 4))
        s.append(text(x + 23, y + 17, mid, 12, stroke, "middle", "bold"))
        s.append(text(x + 58, y + 17, name, 13, INK, "start", "bold"))
        s.append(text(x + 10, y + h - 12, detail, 10.5, SUB, "start"))

    # ---- 表现层 / 接口层 / 业务门面 ----
    comp(400, 58, 440, 60, "M8", "前端展示组件", "frontend/index.html · css/ · js/app.js", BLUE, BLUE_S)
    comp(400, 148, 440, 60, "M7", "HTTP 接口组件", "backend/api/server.py — Router · 25 个端点", TEAL, TEAL_S)
    comp(400, 238, 440, 60, "M3", "业务门面组件", "backend/services/haofang_service.py", GREEN, GREEN_S)

    # ---- 业务服务 ----
    comp(210, 340, 240, 84, "M4", "户型评估引擎", "evaluator.py — 六维评分 · 权重归一化", GREEN, GREEN_S)
    comp(520, 340, 220, 84, "M5", "智能推荐顾问", "advisor.py — 五维加权 · 理由生成", PURPLE, PURPLE_S)
    comp(810, 340, 240, 84, "M6", "排序算法组件", "sort_bench.py — 6 种算法 · 基准测试", AMBER, AMBER_S)

    # ---- 数据访问 / 存储 ----
    comp(400, 458, 440, 60, "M2", "数据仓储组件", "repositories/json_store.py — 原子写入 · 容错读取", AMBER, AMBER_S)
    s.append(rect(400, 556, 440, 56, GRAY, GRAY_S, 1.5, 6))
    s.append(text(620, 580, "数据存储  backend/data/*.json", 12.5, INK, "middle", "bold"))
    s.append(text(620, 600, "projects · buildings · layouts · units · appointments · favorites", 10, SUB))

    # ---- 领域模型（左侧公共依赖）----
    s.append(rect(24, 238, 150, 378, PURPLE, PURPLE_S, 1.7, 6))
    s.append(text(99, 268, "M1", 13, PURPLE_S, "middle", "bold"))
    s.append(text(99, 290, "领域模型", 13, INK, "middle", "bold"))
    s.append(text(99, 312, "entities.py", 10.5, SUB))
    s.append(text(99, 336, "Project", 10.5, INK))
    s.append(text(99, 354, "Building", 10.5, INK))
    s.append(text(99, 372, "Layout / Room", 10.5, INK))
    s.append(text(99, 390, "Unit", 10.5, INK))
    s.append(text(99, 408, "Appointment", 10.5, INK))
    s.append(text(99, 426, "Favorite", 10.5, INK))
    s.append(text(99, 444, "UserProfile", 10.5, INK))
    s.append(text(99, 470, "被上层共享", 10, SUB))
    s.append(text(99, 486, "不依赖任何模块", 10, SUB))

    # ---- 配置与启动（底部横条）----
    s.append(rect(210, 640, 840, 54, BLUE_L, BLUE_S, 1.5, 6))
    s.append(text(230, 662, "M9", 12.5, BLUE_S, "start", "bold"))
    s.append(text(266, 662, "配置与启动组件", 12.5, INK, "start", "bold"))
    s.append(text(266, 682, "config.py（权重/枚举常量）· main.py（启动与端口）· seed.py（演示数据）— 为各层提供常量与启动入口", 10.5, SUB, "start"))

    # ---- 依赖箭头 ----
    s.append(line(620, 118, 620, 148, LINE, 1.8))    # M8 -> M7
    s.append(line(620, 208, 620, 238, LINE, 1.8))    # M7 -> M3
    s.append(line(480, 298, 330, 340, LINE, 1.7))    # M3 -> M4
    s.append(line(620, 298, 620, 340, LINE, 1.8))    # M3 -> M5
    s.append(line(760, 298, 930, 340, LINE, 1.7))    # M3 -> M6
    s.append(line(520, 382, 450, 382, LINE, 1.7))    # M5 -> M4
    s.append(line(480, 298, 480, 458, LINE, 1.7))    # M3 -> M2
    s.append(line(620, 518, 620, 556, LINE, 1.8))    # M2 -> 存储

    # 领域模型：虚线依赖（避开框内文字，M5 走 M4 下方绕行）
    s.append(line(210, 382, 174, 382, LINE, 1.3, dash="5,4"))
    s.append(line(560, 424, 560, 444, LINE, 1.3, dash="5,4", marker=False))
    s.append(line(560, 444, 174, 444, LINE, 1.3, dash="5,4"))
    s.append(line(400, 488, 174, 488, LINE, 1.3, dash="5,4"))
    s.append(text(196, 436, "«use»", 9, SUB, "start"))

    # 图例
    s.append(rect(40, 712, 1160, 46, "#fbfdff", LINE, 1.0, 6))
    s.append(line(60, 735, 110, 735, LINE, 1.8, marker=True))
    s.append(text(118, 739, "依赖（编译期 import）", 10.5, SUB, "start"))
    s.append(line(300, 735, 350, 735, LINE, 1.3, dash="5,4", marker=True))
    s.append(text(358, 739, "使用实体定义 «use»", 10.5, SUB, "start"))
    s.append(text(620, 740, "约束：依赖方向自上而下，无循环依赖；M1 为纯数据定义，不被反向依赖", 10.5, SUB, "start"))

    s.append(svg_close())
    return write_svg("fig3-4-组件图", "".join(s))


# ================================================================== 主流程
FIGURES = [
    ("fig1-1-业务流程图", fig_business_flow),
    ("fig1-2-功能模块结构图", fig_function_tree),
    ("fig1-3-顶层数据流图", fig_dfd_top),
    ("fig1-4-0层数据流图", fig_dfd_level1),
    ("fig1-5-用例图", fig_use_case),
    ("fig2-1-局部ER图-房源域", fig_er_local_house),
    ("fig2-2-局部ER图-用户域", fig_er_local_user),
    ("fig2-3-全局ER图", fig_er_global),
    ("fig3-1-软件体系结构图", fig_architecture),
    ("fig3-2-类图", fig_class_diagram),
    ("fig3-3-部署与运行视图", fig_deployment),
    ("fig3-4-组件图", fig_component_diagram),
    ("fig4-1-评估算法流程图", fig_eval_flow),
    ("fig4-2-快速排序程序流程图", fig_quick_sort_flow),
    ("fig4-3-预约状态转换图", fig_state_diagram),
    ("fig4-4-预约校验判定表", fig_decision_table),
    ("fig5-1-顺序图-选房推荐", fig_seq_recommend),
    ("fig5-2-顺序图-预约看房", fig_seq_appointment),
]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    made = []
    for name, fn in FIGURES:
        p = fn()
        size = p.stat().st_size
        print(f"  [OK] {p.name:42s} {size/1024:7.1f} KB")
        made.append(p)
    print(f"\n共生成 {len(made)} 张图纸，输出目录：{OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
