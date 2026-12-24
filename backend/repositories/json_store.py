"""JSON 文件持久化层。

设计要点（面向对象方法，仓储模式）：
1. 上层 Service 只依赖本模块暴露的仓储接口，不关心存储介质；
2. 所有读取均带容错：文件缺失 / 内容损坏时返回空集合，不让异常穿透到接口层；
3. 写入采用"先写临时文件再原子替换"，避免进程中断导致数据文件损坏。
"""
import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Type

from backend.repositories.base import Collection
from backend.models.entities import (
    Appointment,
    Building,
    Favorite,
    Layout,
    Project,
    Unit,
)


class JsonStore:
    """通用 JSON 集合仓储。

    每个仓储实例负责一个数据文件、一种实体类型。
    """

    def __init__(self, path: Path, model: Type):
        self.path = Path(path)
        self.model = model
        self.path.parent.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------- 读
    def load_all(self) -> List:
        """读取全部记录；文件不存在或损坏时返回 []。"""
        if not self.path.exists():
            return []
        try:
            raw = self.path.read_text(encoding="utf-8")
            if not raw.strip():
                return []
            data = json.loads(raw)
            if not isinstance(data, list):
                return []
            return [self.model.from_dict(d) for d in data]
        except (json.JSONDecodeError, OSError, TypeError, KeyError):
            return []

    # ---------------------------------------------------------- 写
    def save_all(self, items: List) -> None:
        """原子写入：先写同目录临时文件，再 os.replace 覆盖。"""
        data = [it.to_dict() for it in items]
        text = json.dumps(data, ensure_ascii=False, indent=2)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=".tmp_", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    # ---------------------------------------------------------- 便捷方法
    def find(self, item_id: str):
        for it in self.load_all():
            if it.id == item_id:
                return it
        return None

    def upsert(self, item) -> None:
        items = self.load_all()
        for i, it in enumerate(items):
            if it.id == item.id:
                items[i] = item
                break
        else:
            items.append(item)
        self.save_all(items)

    def remove(self, item_id: str) -> bool:
        items = self.load_all()
        left = [it for it in items if it.id != item_id]
        if len(left) == len(items):
            return False
        self.save_all(left)
        return True


class UnitRepository(JsonStore):
    def in_building(self, building_id):
        return [unit for unit in self.load_all() if unit.building_id == building_id]


class AppointmentRepository(JsonStore):
    def by_status(self, status=None):
        return [a for a in self.load_all() if not status or a.status == status]

    def query(self, status=None, visit_date=None, name=None):
        """按状态、看房日期（YYYY-MM-DD）与看房人姓名子串组合筛选。"""
        rows = self.load_all()
        if status:
            rows = [a for a in rows if a.status == status]
        if visit_date:
            rows = [a for a in rows if (a.visit_time or "")[:10] == visit_date]
        name = (name or "").strip()
        if name:
            rows = [a for a in rows if name in (a.visitor_name or "").strip()]
        return rows


class FavoriteRepository(JsonStore):
    def for_owner(self, owner):
        return [f for f in self.load_all() if f.owner == owner]


class Repository:
    """仓储集合：一次性构造全部业务仓储，供 Service 层注入使用。"""

    projects: Collection[Project]
    buildings: Collection[Building]
    layouts: Collection[Layout]

    def __init__(self, conf=None):
        from backend import config as C

        conf = conf or C
        self.projects = JsonStore(conf.DATA_DIR / "projects.json", Project)
        self.buildings = JsonStore(conf.BUILDINGS_FILE, Building)
        self.layouts = JsonStore(conf.LAYOUTS_FILE, Layout)
        self.units = UnitRepository(conf.UNITS_FILE, Unit)
        self.appointments = AppointmentRepository(conf.APPOINTMENTS_FILE, Appointment)
        self.favorites = FavoriteRepository(conf.FAVORITES_FILE, Favorite)

    @classmethod
    def at(cls, directory: Path):
        """为测试或独立演示创建隔离的数据目录。"""
        from types import SimpleNamespace
        files = {name.upper() + "_FILE": directory / (name + ".json")
                 for name in ("buildings", "layouts", "units", "appointments", "favorites")}
        return cls(SimpleNamespace(DATA_DIR=directory, **files))

    def warm_up(self) -> Dict[str, int]:
        """启动自检：确保各数据文件存在。返回各集合条数。"""
        return {
            "projects": len(self.projects.load_all()),
            "buildings": len(self.buildings.load_all()),
            "layouts": len(self.layouts.load_all()),
            "units": len(self.units.load_all()),
            "appointments": len(self.appointments.load_all()),
            "favorites": len(self.favorites.load_all()),
        }
