"""JSON 文件持久化层。

设计要点（面向对象方法，仓储模式）：
1. 上层 Service 只依赖本模块暴露的仓储接口，不关心存储介质；
2. 首次启动允许缺少文件；已初始化的集合缺失或损坏时中止操作；
3. 写入采用"先写临时文件再原子替换"，避免进程中断导致数据文件损坏。
"""
import json
import os
import tempfile
import math
from dataclasses import fields
from functools import lru_cache
from typing import get_args, get_origin
from zipfile import BadZipFile, ZipFile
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


class DataError(ValueError):
    """文件不完整或不能反序列化，禁止回退到空集合。"""


@lru_cache(maxsize=None)
def _schema(model):
    return [(f.name, f.type, get_args(f.type)[0] if get_origin(f.type) is list else None)
            for f in fields(model)]


def _validate(record):
    # dataclass 构造器本身不检查类型，尤其是字符串价格和嵌套房间字段。
    for name, kind, element in _schema(type(record)):
        value = getattr(record, name)
        if element:
            if not isinstance(value, list) or not all(isinstance(x, element) for x in value):
                raise ValueError(name)
            if element is not str:
                for item in value:
                    _validate(item)
        elif kind is float:
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError(name)
        elif type(value) is not kind:
            raise ValueError(name)


def _replace(path, raw):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


class JsonStore:
    """通用 JSON 集合仓储。

    每个仓储实例负责一个数据文件、一种实体类型。
    """

    def __init__(self, path: Path, model: Type):
        self.path = Path(path)
        self.model = model
        self.required = self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------- 读
    def decode(self, raw: bytes) -> List:
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, list):
                raise ValueError("需要 JSON 数组")
            items = []
            ids = set()
            for row in data:
                if not isinstance(row, dict):
                    raise ValueError("记录必须是对象")
                item = self.model.from_dict(row)
                _validate(item)
                if not item.id.strip() or item.id in ids:
                    raise ValueError("记录 ID 为空或重复")
                ids.add(item.id)
                items.append(item)
            return items
        except (ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
            raise DataError(f"{self.path.name} 格式或记录损坏") from exc

    def load_all(self) -> List:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError as exc:
            if not self.required:
                return []
            raise DataError(f"{self.path.name} 缺失") from exc
        self.required = True
        return self.decode(raw)

    def save_all(self, items: List) -> None:
        data = [it.to_dict() for it in items]
        raw = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
        self.decode(raw)
        _replace(self.path, raw)
        self.required = True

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


class LayoutRepository(JsonStore):
    def load_all(self):
        from backend.seed import adapt_demo_layout
        layouts = super().load_all()
        for layout in layouts:
            adapt_demo_layout(layout)
        return layouts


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
        self.layouts = LayoutRepository(conf.LAYOUTS_FILE, Layout)
        self.units = UnitRepository(conf.UNITS_FILE, Unit)
        self.appointments = AppointmentRepository(conf.APPOINTMENTS_FILE, Appointment)
        self.favorites = FavoriteRepository(conf.FAVORITES_FILE, Favorite)
        self.stores = (self.projects, self.buildings, self.layouts, self.units,
                       self.appointments, self.favorites)
        if any(store.required for store in self.stores):
            for store in self.stores:
                store.required = True

    @classmethod
    def at(cls, directory: Path):
        """为测试或独立演示创建隔离的数据目录。"""
        from types import SimpleNamespace
        files = {name.upper() + "_FILE": directory / (name + ".json")
                 for name in ("buildings", "layouts", "units", "appointments", "favorites")}
        return cls(SimpleNamespace(DATA_DIR=directory, **files))

    def is_new(self) -> bool:
        return not any(store.required or store.path.exists() for store in self.stores)

    def warm_up(self) -> Dict[str, int]:
        """完整的六个空数组也是已有数据，不能根据项目数决定初始化。"""
        if not self.is_new():
            for store in self.stores:
                store.required = True
        return {store.path.stem: len(store.load_all()) for store in self.stores}

    def backup(self, path: Path):
        snapshot = {s.path.name: s.path.read_bytes() for s in self.stores}
        for store in self.stores:
            store.decode(snapshot[store.path.name])
        with ZipFile(path, "x") as archive:
            for name, raw in snapshot.items():
                archive.writestr(name, raw)
        return self.verify(path)

    def _snapshot(self, path):
        try:
            with ZipFile(path) as archive:
                if sorted(archive.namelist()) != sorted(s.path.name for s in self.stores):
                    raise DataError("备份应恰好包含六个集合，无重名文件")
                # 只读取预定义成员，逐个校验 CRC，不解压到外部路径。
                raw = {s: archive.read(s.path.name) for s in self.stores}
        except (BadZipFile, RuntimeError, EOFError) as exc:
            raise DataError("无法读取备份或校验失败") from exc
        counts = {s.path.stem: len(s.decode(content)) for s, content in raw.items()}
        return raw, counts

    def verify(self, path: Path):
        return self._snapshot(path)[1]

    def restore(self, path: Path):
        """停服后恢复。全量预检，写入失败时按原始字节逆序回滚。"""
        raw, counts = self._snapshot(path)
        before = {s: s.path.read_bytes() if s.path.exists() else None for s in self.stores}
        changed = []
        try:
            for store, content in raw.items():
                if before[store] != content:
                    _replace(store.path, content)
                    changed.append(store)
            for store, content in raw.items():
                if store.path.read_bytes() != content:
                    raise DataError(f"{store.path.name} 恢复后校验失败")
        except (OSError, DataError):
            failed = []
            for store in reversed(changed):
                try:
                    if before[store] is None:
                        store.path.unlink(missing_ok=True)
                    else:
                        _replace(store.path, before[store])
                except OSError:
                    failed.append(store.path.name)
            if failed:
                raise DataError("回滚失败，请保留备份并停服检查 " + ", ".join(failed))
            raise
        for store in self.stores:
            store.required = True
        return counts
