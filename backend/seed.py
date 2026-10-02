"""演示数据生成。

生成肇庆市"好房子"项目的示例楼盘、楼栋、户型与房源。
户型内部房间坐标遵循如下约定（用于评估引擎的采光/通风判定与前端 2D 绘制）：

- 以户型图左下角为原点，x 向右、y 向上；
- y ≈ 0 的边为南侧，y + h ≈ depth 的边为北侧；
- x ≈ 0 为西侧，x + w ≈ width 为东侧。
"""
import random
from typing import Any, Dict, List

from backend import config as C
from backend.models.entities import (
    Appointment,
    Building,
    Favorite,
    Layout,
    Project,
    Room,
    Unit,
)

BASE_TIME = 1767225600.0  # 2026-01-01 00:00:00 UTC，用作基准时间戳


# =================================================================== 户型蓝图
def _blueprint(code: str) -> Dict[str, Any]:
    """返回若干套手绘的户型布局样板。

    每个样板显式给出房间坐标，保证几何关系自洽，
    使采光、通风、动线三项算法都能得到有区分度的结果。
    """
    blueprints: Dict[str, Dict[str, Any]] = {}

    # ---------- A：建面约 89㎡ 三房两厅一卫，南北通透，得房率一般
    blueprints["A"] = {
        "name": "A户型 · 建面约89㎡ 三房两厅一卫",
        "building_area": 89.0, "inner_area": 71.2,
        "bedrooms": 3, "living_rooms": 2, "bathrooms": 1,
        "orientation": "南", "width": 9.6, "depth": 9.3,
        "features": ["南北通透", "客卧朝南", "明厨"],
        "rooms": [
            Room("客厅", 4.0, 4.2, 0.0, 0.0, windows=2),
            Room("阳台", 4.0, 1.4, 0.0, 4.2, windows=1),
            Room("餐厅", 2.6, 3.0, 4.0, 0.0, windows=1),
            Room("厨房", 2.4, 2.4, 6.6, 0.0, windows=1),
            Room("主卧", 3.3, 3.6, 0.0, 5.6, windows=1),
            Room("次卧", 2.9, 3.4, 3.3, 5.9, windows=1),
            Room("书房", 2.4, 3.0, 6.2, 6.3, windows=1),
            Room("卫生间", 2.0, 2.0, 6.6, 2.6, windows=0),
            Room("过道", 3.4, 1.2, 2.6, 4.4, windows=0),
        ],
    }

    # ---------- B：建面约 118㎡ 四房两厅两卫，南北通透 + 双阳台（标杆）
    blueprints["B"] = {
        "name": "B户型 · 建面约118㎡ 四房两厅两卫",
        "building_area": 118.0, "inner_area": 101.5,
        "bedrooms": 4, "living_rooms": 2, "bathrooms": 2,
        "orientation": "南", "width": 12.6, "depth": 10.4,
        "features": ["南北通透", "双阳台", "明厨明卫", "独立玄关", "动静分区"],
        "rooms": [
            Room("客厅", 4.6, 5.0, 0.0, 0.0, windows=2),
            Room("阳台", 4.6, 1.6, 0.0, 5.0, windows=1),
            Room("餐厅", 3.2, 3.6, 4.6, 0.0, windows=2),
            Room("厨房", 3.0, 2.8, 8.0, 0.0, windows=1),
            Room("玄关", 2.0, 1.6, 10.6, 0.0, windows=0),
            Room("主卧", 4.0, 4.2, 0.0, 6.2, windows=2),
            Room("次卧", 3.2, 3.6, 4.0, 6.8, windows=1),
            Room("次卧", 3.0, 3.4, 7.2, 4.0, windows=1),
            Room("书房", 2.8, 3.2, 9.8, 4.0, windows=1),
            Room("卫生间", 2.2, 2.2, 6.6, 2.4, windows=1),
            Room("卫生间", 2.4, 2.2, 9.8, 7.8, windows=1),
            Room("过道", 5.6, 1.4, 2.0, 5.4, windows=0),
        ],
    }

    # ---------- C：建面约 68㎡ 两房两厅一卫，紧凑小户型
    blueprints["C"] = {
        "name": "C户型 · 建面约68㎡ 两房两厅一卫",
        "building_area": 68.0, "inner_area": 56.4,
        "bedrooms": 2, "living_rooms": 2, "bathrooms": 1,
        "orientation": "东南", "width": 8.2, "depth": 8.3,
        "features": ["客卧朝南", "紧凑实用", "低总价"],
        "rooms": [
            Room("客厅", 3.6, 4.0, 0.0, 0.0, windows=1),
            Room("阳台", 3.6, 1.3, 0.0, 4.0, windows=1),
            Room("餐厅", 2.6, 2.8, 3.6, 0.0, windows=1),
            Room("厨房", 2.0, 2.4, 6.2, 0.0, windows=0),
            Room("主卧", 3.2, 3.4, 0.0, 5.3, windows=1),
            Room("次卧", 2.8, 3.0, 3.2, 5.3, windows=1),
            Room("卫生间", 1.8, 2.0, 6.2, 2.4, windows=0),
            Room("过道", 2.6, 1.2, 3.2, 4.1, windows=0),
        ],
    }

    # ---------- D：建面约 143㎡ 四房两厅两卫，改善型，面宽大
    blueprints["D"] = {
        "name": "D户型 · 建面约143㎡ 四房两厅两卫",
        "building_area": 143.0, "inner_area": 124.6,
        "bedrooms": 4, "living_rooms": 2, "bathrooms": 2,
        "orientation": "南", "width": 14.8, "depth": 10.8,
        "features": ["南北通透", "四开间朝南", "双阳台", "明厨明卫", "独立玄关", "超大面宽"],
        "rooms": [
            Room("客厅", 5.4, 5.2, 0.0, 0.0, windows=2),
            Room("阳台", 5.4, 1.8, 0.0, 5.2, windows=1),
            Room("餐厅", 3.6, 4.0, 5.4, 0.0, windows=2),
            Room("厨房", 3.4, 3.0, 9.0, 0.0, windows=1),
            Room("玄关", 2.4, 1.8, 12.4, 0.0, windows=0),
            Room("主卧", 4.4, 4.6, 0.0, 6.4, windows=2),
            Room("次卧", 3.6, 3.8, 4.4, 6.8, windows=1),
            Room("次卧", 3.4, 3.6, 8.0, 7.0, windows=1),
            Room("书房", 3.2, 3.4, 11.4, 4.2, windows=1),
            Room("卫生间", 2.4, 2.4, 7.0, 2.6, windows=1),
            Room("卫生间", 2.6, 2.4, 11.4, 7.6, windows=1),
            Room("过道", 6.4, 1.5, 2.0, 5.4, windows=0),
        ],
    }

    # ---------- E：建面约 105㎡ 三房两厅两卫，东向（对照：非南向）
    blueprints["E"] = {
        "name": "E户型 · 建面约105㎡ 三房两厅两卫",
        "building_area": 105.0, "inner_area": 89.8,
        "bedrooms": 3, "living_rooms": 2, "bathrooms": 2,
        "orientation": "东", "width": 11.0, "depth": 9.6,
        "features": ["单面采光", "明厨明卫", "动静分区"],
        "rooms": [
            Room("客厅", 4.2, 4.6, 0.0, 0.0, windows=1),
            Room("阳台", 4.2, 1.5, 0.0, 4.6, windows=1),
            Room("餐厅", 3.0, 3.2, 4.2, 0.0, windows=1),
            Room("厨房", 2.8, 2.6, 7.2, 0.0, windows=1),
            Room("主卧", 3.8, 4.0, 0.0, 5.9, windows=1),
            Room("次卧", 3.2, 3.4, 3.8, 6.2, windows=1),
            Room("书房", 2.8, 3.0, 7.0, 5.2, windows=1),
            Room("卫生间", 2.2, 2.2, 6.0, 2.6, windows=1),
            Room("卫生间", 2.2, 2.2, 8.2, 7.4, windows=1),
            Room("过道", 4.4, 1.3, 2.6, 4.7, windows=0),
        ],
    }

    # ---------- F：建面约 78㎡ 两房两厅一卫，西北向（明显短板对照）
    blueprints["F"] = {
        "name": "F户型 · 建面约78㎡ 两房两厅一卫",
        "building_area": 78.0, "inner_area": 63.4,
        "bedrooms": 2, "living_rooms": 2, "bathrooms": 1,
        "orientation": "西北", "width": 7.4, "depth": 10.6,
        "features": ["总价友好"],
        "rooms": [
            Room("客厅", 3.4, 4.2, 0.0, 0.0, windows=0),
            Room("阳台", 3.4, 1.2, 0.0, 4.2, windows=1),
            Room("餐厅", 2.4, 2.6, 3.4, 0.0, windows=0),
            Room("厨房", 2.0, 2.2, 3.4, 2.6, windows=0),
            Room("主卧", 3.2, 3.4, 0.0, 5.4, windows=1),
            Room("次卧", 2.6, 2.8, 3.2, 5.4, windows=1),
            Room("卫生间", 1.8, 2.0, 3.4, 8.0, windows=0),
            Room("过道", 2.8, 1.4, 3.2, 4.2, windows=0),
        ],
    }
    return blueprints[code]


BLUEPRINT_KEYS = ["A", "B", "C", "D", "E", "F"]


# =================================================================== 楼盘定义
PROJECT_SPECS = [
    {
        "id": "P001", "name": "好房子·星湖湾",
        "district": "端州区", "address": "肇庆市端州区星湖大道 88 号",
        "developer": "肇庆市好房子置业有限公司",
        "avg_price": 11800, "total_units": 620,
        "green_rate": 0.38, "plot_ratio": 2.2, "property_fee": 2.8,
        "tags": ["湖畔景观", "现房", "地铁规划", "名校学区"],
        "description": "位于端州区星湖板块，紧邻星湖景区，项目以四开间朝南大面宽户型为主打，"
                       "社区内配建幼儿园与九年一贯制学校，是本次好房子示范项目的标杆楼盘。",
        "buildings": [("1栋", 26, 4, ["B", "D"]), ("2栋", 26, 4, ["B", "A"]), ("3栋", 18, 4, ["A", "C"])],
    },
    {
        "id": "P002", "name": "好房子·鼎湖悦府",
        "district": "鼎湖区", "address": "肇庆市鼎湖区鼎湖大道 166 号",
        "developer": "鼎湖城建投资集团有限公司",
        "avg_price": 9200, "total_units": 480,
        "green_rate": 0.42, "plot_ratio": 1.8, "property_fee": 2.2,
        "tags": ["低密度", "公园旁", "准现房", "高得房率"],
        "description": "鼎湖新区低密度改善型社区，容积率仅 1.8，主力户型为南北通透的三房与四房，"
                       "周边市政公园、体育馆等配套完善。",
        "buildings": [("1栋", 22, 3, ["A", "E"]), ("2栋", 22, 3, ["B", "E"])],
    },
    {
        "id": "P003", "name": "好房子·高要幸福里",
        "district": "高要区", "address": "肇庆市高要区南岸街道幸福路 12 号",
        "developer": "高要区安居建设开发有限公司",
        "avg_price": 7300, "total_units": 760,
        "green_rate": 0.35, "plot_ratio": 2.6, "property_fee": 1.8,
        "tags": ["总价友好", "刚需首选", "学位配套", "首付分期"],
        "description": "面向首次置业家庭的刚需大盘，主力面积段 68–105㎡，"
                       "总价门槛较低，配套社区商业与幼儿园，适合年轻家庭入门置业。",
        "buildings": [("1栋", 20, 4, ["C", "F"]), ("2栋", 20, 4, ["C", "A"]), ("3栋", 16, 4, ["F", "E"])],
    },
    {
        "id": "P004", "name": "好房子·四会江畔名邸",
        "district": "四会市", "address": "肇庆市四会市城中街道江滨路 5 号",
        "developer": "四会江畔房地产开发有限公司",
        "avg_price": 8100, "total_units": 540,
        "green_rate": 0.40, "plot_ratio": 2.0, "property_fee": 2.0,
        "tags": ["江景资源", "改善型", "双阳台", "大户型"],
        "description": "沿绥江而建的改善型社区，高层可俯瞰江景，以大四房与三房为主，"
                       "强调南北通透与景观资源。",
        "buildings": [("1栋", 24, 3, ["D", "B"]), ("2栋", 24, 3, ["B", "A"])],
    },
]

ORIENT_CYCLE = ["南", "东南", "南", "西南", "东", "南", "东南", "南"]

VISITOR_NAMES = ["陈志明", "李婉婷", "黄国豪", "梁静怡", "周凯文", "吴雅琴",
                 "何俊杰", "苏晓彤", "林伟强", "郑美玲"]


# =================================================================== 生成逻辑
def build_seed_data(seed: int = 20261001) -> Dict[str, Any]:
    """构造完整演示数据集。"""
    rng = random.Random(seed)
    projects: List[Project] = []
    buildings: List[Building] = []
    layouts: List[Layout] = []
    units: List[Unit] = []
    appointments: List[Appointment] = []
    favorites: List[Favorite] = []

    layout_seq = 0
    for spec in PROJECT_SPECS:
        projects.append(Project(
            id=spec["id"], name=spec["name"], district=spec["district"],
            address=spec["address"], developer=spec["developer"],
            avg_price=spec["avg_price"], total_units=spec["total_units"],
            green_rate=spec["green_rate"], plot_ratio=spec["plot_ratio"],
            property_fee=spec["property_fee"], tags=list(spec["tags"]),
            description=spec["description"],
        ))

        for b_idx, (bname, floors, upf, codes) in enumerate(spec["buildings"], start=1):
            bid = f"{spec['id']}-B{b_idx}"
            building_layout_ids: List[str] = []

            for ci, code in enumerate(codes):
                layout_seq += 1
                bp = _blueprint(code)
                lid = f"L{layout_seq:03d}"
                building_layout_ids.append(lid)

                # 朝向按户型蓝图 + 轮转微调，使同一户型的房源朝向略有差异
                orient = bp["orientation"]
                if code in ("A", "B", "D") and rng.random() < 0.22:
                    orient = "东南"

                layouts.append(Layout(
                    id=lid, project_id=spec["id"],
                    name=bp["name"], building_area=bp["building_area"],
                    inner_area=bp["inner_area"], bedrooms=bp["bedrooms"],
                    living_rooms=bp["living_rooms"], bathrooms=bp["bathrooms"],
                    orientation=orient, depth=bp["depth"], width=bp["width"],
                    rooms=[Room(**r.to_dict()) for r in bp["rooms"]],
                    features=list(bp["features"]),
                    image="",
                ))

            buildings.append(Building(
                id=bid, project_id=spec["id"], name=bname,
                floors=floors, units_per_floor=upf,
                layout_ids=list(building_layout_ids),
            ))

            # ---------------- 生成房源 ----------------
            for floor in range(1, floors + 1):
                for slot in range(upf):
                    lid = building_layout_ids[slot % len(building_layout_ids)]
                    lay = next(l for l in layouts if l.id == lid)

                    room_no = f"{floor}{slot + 1:02d}"

                    # 单价：楼层越高定价越高，同层按户型面积微调
                    floor_factor = 1.0 + (floor - 1) * 0.004
                    size_factor = 1.0 + (lay.building_area - 100) / 100 * 0.02
                    unit_price = round(
                        spec["avg_price"] * floor_factor * size_factor * rng.uniform(0.97, 1.04)
                    )
                    total_price = round(unit_price * lay.building_area)

                    # 朝向：同一户型在楼栋中的朝向按蓝图，偶有变异
                    orient = lay.orientation
                    if rng.random() < 0.10:
                        orient = ORIENT_CYCLE[rng.randrange(len(ORIENT_CYCLE))]

                    # 状态：约 62% 在售
                    r = rng.random()
                    if r < 0.62:
                        status, sold = "在售", False
                    elif r < 0.80:
                        status, sold = "已认购", True
                    elif r < 0.94:
                        status, sold = "已签约", True
                    else:
                        status, sold = "锁定", True

                    tags = list(lay.features[:2])
                    if floor >= floors - 3:
                        tags.append("高区景观")
                    if floor <= 3:
                        tags.append("低区便捷")

                    units.append(Unit(
                        id=f"U{spec['id'][1:]}{b_idx}{floor:02d}{slot + 1:02d}",
                        project_id=spec["id"], building_id=bid, layout_id=lid,
                        building_name=bname, floor=floor, room_no=room_no,
                        orientation=orient, unit_price=unit_price,
                        total_price=total_price, status=status, sold=sold,
                        tags=tags,
                    ))

    # ---------------- 预约看房示例 ----------------
    on_sale = [u for u in units if u.status == "在售"]
    picks = rng.sample(on_sale, min(14, len(on_sale)))
    statuses = ["待确认", "已确认", "已完成", "已取消"]
    day_offsets = [1, 1, 2, 2, 3, 3, 4, 4, 5, 6, 7, 8, 9, 10]
    for i, u in enumerate(picks):
        import datetime
        d = (datetime.date(2026, 10, 1) + datetime.timedelta(days=day_offsets[i])).isoformat()
        hh = rng.choice(["09:30", "10:00", "14:00", "15:30", "16:00"])
        proj = next(p for p in projects if p.id == u.project_id)
        appt = Appointment(
            id=f"A{i + 1:04d}", unit_id=u.id, project_name=proj.name,
            building_name=u.building_name, room_no=u.room_no,
            visitor_name=VISITOR_NAMES[i % len(VISITOR_NAMES)],
            phone=f"13{rng.randint(100000000, 999999999)}",
            visit_time=f"{d} {hh}",
            remark=rng.choice(["", "希望了解学区配套", "关注采光情况", "想看看样板间", "咨询贷款方案"]),
            status=statuses[i % 4],
            create_time=BASE_TIME + i * 3600,
            notify="",
        )
        if appt.status == "已确认":
            appt.notify = "您的看房预约已确认，请按时到访售楼处。"
        elif appt.status == "已完成":
            appt.notify = "感谢您的到访，如需复看请随时联系。"
        elif appt.status == "已取消":
            appt.notify = "您的预约已取消。"
        else:
            appt.notify = "已收到您的预约申请，置业顾问将尽快与您确认。"
        appointments.append(appt)

    # ---------------- 收藏示例 ----------------
    fav_picks = rng.sample(on_sale, min(5, len(on_sale)))
    for i, u in enumerate(fav_picks):
        favorites.append(Favorite(
            id=f"F{i + 1:04d}", owner="guest", unit_id=u.id,
            create_time=BASE_TIME + (i + 1) * 600,
        ))

    return {
        "projects": projects, "buildings": buildings, "layouts": layouts,
        "units": units, "appointments": appointments, "favorites": favorites,
    }


if __name__ == "__main__":
    d = build_seed_data()
    for k, v in d.items():
        print(f"{k}: {len(v)}")
