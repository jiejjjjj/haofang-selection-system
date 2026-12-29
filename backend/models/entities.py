"""数据模型层：楼盘、楼栋、户型、房源、预约、收藏。

全部使用 dataclass + 显式 to_dict / from_dict，便于 JSON 持久化与接口序列化。
"""
from dataclasses import dataclass, field, asdict, replace
from typing import List, Optional, Dict, Any


# ============================================================ 楼盘
@dataclass
class Project:
    """楼盘（"好房子"项目）。"""
    id: str
    name: str
    district: str              # 所在区，如 端州区 / 鼎湖区
    address: str
    developer: str             # 开发商
    avg_price: float           # 均价（元/平方米）
    total_units: int           # 总户数
    green_rate: float          # 绿化率 0-1
    plot_ratio: float          # 容积率
    property_fee: float        # 物业费（元/平方米·月）
    tags: List[str] = field(default_factory=list)
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Project":
        return Project(**d)


# ============================================================ 楼栋
@dataclass
class Building:
    """楼栋。"""
    id: str
    project_id: str
    name: str                  # 如 1栋
    floors: int                # 总层数
    units_per_floor: int       # 每层户数
    layout_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Building":
        return Building(**d)


# ============================================================ 房间
@dataclass
class Room:
    """户型内的一个功能空间。

    w / h 为相对比例尺寸（用于前端 2D 绘制），单位统一为"米"。
    x / y 为房间在户型图中的左下角坐标。
    """
    name: str
    w: float
    h: float
    x: float
    y: float
    windows: int = 0           # 外窗数量，直接影响采光与通风
    door_dir: str = "S"        # 门所在边
    access: int = -2           # 通往的房间序号，-1 入户，-2 旧数据
    facades: str = ""          # 开窗的外墙方向

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Room":
        return Room(**d)

    @property
    def area(self) -> float:
        """该空间建筑面积（平方米）。"""
        return round(self.w * self.h, 2)


# ============================================================ 户型
@dataclass
class Layout:
    """户型。

    这是评估引擎的核心输入对象：
    - rooms 提供几何信息，用于计算采光面、动线、通透性；
    - bedrooms / living_rooms / bathrooms 提供功能完备度信息；
    - orientation 提供朝向信息。
    """
    id: str
    project_id: str
    name: str                       # 如 A户型 / 建面约 118㎡ 四房两厅两卫
    building_area: float            # 建筑面积（平方米）
    inner_area: float               # 套内面积（平方米）
    bedrooms: int
    living_rooms: int
    bathrooms: int
    orientation: str                # 主朝向，取值见 config.ORIENTATIONS
    depth: float                    # 户型进深（米）
    width: float                    # 户型面宽（米）
    rooms: List[Room] = field(default_factory=list)
    features: List[str] = field(default_factory=list)   # 如 南北通透 / 双阳台 / 明厨明卫
    image: str = ""                 # 户型图（SVG 内联或图片路径）

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Layout":
        d = dict(d)
        d["rooms"] = [Room.from_dict(r) for r in d.get("rooms", [])]
        return Layout(**d)

    def oriented(self, orientation: str) -> "Layout":
        """房源朝向不应改变同户型的其他房源或楼盘默认图纸。"""
        return replace(self, orientation=orientation or self.orientation)

    @property
    def efficiency(self) -> float:
        """得房率 = 套内面积 / 建筑面积。"""
        if self.building_area <= 0:
            return 0.0
        return round(self.inner_area / self.building_area, 4)

    @property
    def total_rooms(self) -> int:
        """卧室 + 客厅 + 餐厅（"几房几厅"口径）。"""
        return self.bedrooms + self.living_rooms


# ============================================================ 房源（户）
@dataclass
class Unit:
    """具体房源：某楼盘某楼栋某层某号房。

    一条户型（Layout）会在多个楼层重复出现，每条落到具体位置的记录即为一套房源。
    """
    id: str
    project_id: str
    building_id: str
    layout_id: str
    building_name: str
    floor: int
    room_no: str                 # 房号，如 1802
    orientation: str
    unit_price: float            # 单价（元/平方米）
    total_price: float           # 总价（元）
    status: str = "在售"
    sold: bool = False
    tags: List[str] = field(default_factory=list)
    intent_at: float = 0.0  # 共享访客的选房意向，取消后归零，不改变销售状态

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Unit":
        return Unit(**d)


# ============================================================ 预约看房
@dataclass
class Appointment:
    """预约看房记录。"""
    id: str
    unit_id: str
    project_name: str
    building_name: str
    room_no: str
    visitor_name: str
    phone: str
    visit_time: str              # ISO 字符串，如 2026-10-05 10:00
    remark: str = ""
    status: str = "待确认"
    create_time: float = 0.0
    notify: str = ""             # 通知提醒文案

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Appointment":
        return Appointment(**d)


# ============================================================ 收藏
@dataclass
class Favorite:
    """收藏记录（按会话主体隔离，演示用 session 代替登录用户）。"""
    id: str
    owner: str
    unit_id: str
    create_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Favorite":
        return Favorite(**d)


# ============================================================ 用户需求（顾问输入）
@dataclass
class UserProfile:
    """智能选房顾问的用户需求输入。"""
    family: str = "三口之家"        # 家庭结构
    budget_min: float = 0.0         # 预算下限（万元）
    budget_max: float = 300.0       # 预算上限（万元）
    prefer_orientation: str = "南"  # 偏好朝向
    floor_pref: str = "不限"        # 楼层偏好：低楼层/中楼层/高楼层/不限
    min_bedrooms: int = 0           # 最少卧室数
    weights: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Optional[Dict[str, Any]]) -> "UserProfile":
        if not d:
            return UserProfile()
        known = {f for f in UserProfile.__dataclass_fields__}
        return UserProfile(**{k: v for k, v in d.items() if k in known})
