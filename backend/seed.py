"""演示数据生成。

生成肇庆市"好房子"项目的示例楼盘、楼栋、户型与房源。
户型内部房间坐标遵循如下约定（用于评估引擎的采光/通风判定与前端 2D 绘制）：

- 以户型图左下角为原点，x 向右、y 向上；
- N、E、S、W 分别代表图纸上、右、下、左；
- 客厅阳台向外对应房源主朝向。
"""
import random
from typing import Any, Dict, List

from backend import config as C
from backend.floorplans import PLANS, arrange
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

# 保持原来的面积段、朝向与定价基准；每个楼栋使用独立空间布局。
TYPES = {
    "A": (89, 71.2, "南"), "B": (118, 101.5, "南"), "C": (68, 56.4, "东南"),
    "D": (143, 124.6, "南"), "E": (105, 89.8, "东"), "F": (78, 63.4, "西北"),
}


def _blueprint(code: str, lid: str) -> Dict[str, Any]:
    if PLANS[lid][0] != code:
        raise ValueError(f"{lid} 与面积段 {code} 不匹配")
    area, inner, orientation = TYPES[code]
    title, width, depth, rooms = arrange(lid, inner)
    beds = sum(r.name in ("主卧", "次卧", "书房") for r in rooms)
    baths = sum(r.name == "卫生间" for r in rooms)
    balconies = sum(r.name == "阳台" for r in rooms)
    features = [title, "双阳台" if balconies == 2 else "客厅连阳台", "独立玄关"]
    if baths == 2:
        features.append("主卧套卫")
    if any(r.name == "书房" for r in rooms):
        features.append("书房可作卧室")
    return dict(name=f"{code}户型 · {title} · {area}㎡", building_area=float(area),
                inner_area=inner, orientation=orientation, width=width, depth=depth,
                bedrooms=beds, living_rooms=2, bathrooms=baths, rooms=rooms, features=features)


# 仅匹配两代内置演示蓝图，读取时兼容旧数据，不覆盖自定义布局和历史业务文件。
_LEGACY_ROOMS = {
    "A": "9a808444e3ee1b20c9de2401cbac0c2e615561b57a2d0b4e52dba7dc448e725c",
    "B": "14ef81c9474312fb375aa2bcbcec2a658adac0b8e6c3e9430a982ff023bf061e",
    "C": "ca5ca26e2ae2452a63bae7389b154bbc0f87c8f9457106c4c4c7f2c66dce354e",
    "D": "f776fbb4e317cd13aa7334e3e2cf632b95307c947d68f8a43a238e109c5869b7",
    "E": "8693e9235ec3f9129145716b350bab50b62d1e823db88634377939540bd7cdbc",
    "F": "0e72b367ee77d444f66eca29113a4541a336475d52744db141276294467d9b01",
}


_TOUR_ROOMS = {
    "A": "3ece15327951f5eb89140b83e0884b8f466dccfbe05d2701da311967a683d4d3",
    "B": "421b0d027032736db02aafa7b99152b8af7c12109228fad82be368c297dea151",
    "C": "123ba87fad44f6248653cf339888524aff6a37b7f437642493ef8299b213fbbb",
    "D": "da056e3d5bd0ce4ac07cbd727b3cd469c9d22467a5546a9aa4f424e78d70a652",
    "E": "a00a5460dcde129f2c84df505a48b69fa701dac49983150c1df65853c7d875c2",
    "F": "fd63e9e5047994d740382216ae9f130d193af92667acceb122df8634ae86702b",
}


def adapt_demo_layout(layout: Layout):
    """匹配两代演示数据的原始房间指纹，不写回用户数据。"""
    import hashlib
    import json

    if layout.id not in PLANS or any(r.access != -2 for r in layout.rooms):
        return
    code = PLANS[layout.id][0]
    if not layout.name.startswith(code + "户型") or (layout.building_area, layout.inner_area) != TYPES[code][:2]:
        return
    raw = [{k:v for k,v in r.to_dict().items() if k not in ("access", "facades")} for r in layout.rooms]
    digest = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
    if digest in (_LEGACY_ROOMS[code], _TOUR_ROOMS[code]):
        plan = _blueprint(code, layout.id)
        for key in ("name", "rooms", "features", "width", "depth"):
            setattr(layout, key, plan[key])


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
                lid = f"L{layout_seq:03d}"
                bp = _blueprint(code, lid)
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
