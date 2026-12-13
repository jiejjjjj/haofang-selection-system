import time
from typing import Any, Dict, List
from backend.models.entities import Favorite
from backend.repositories.json_store import Repository
from backend.repositories.base import next_id
from backend.services.unit_service import UnitService


class FavoriteService:
    def __init__(self, repo: Repository, unit: UnitService):
        self.repo = repo
        self.unit = unit

    # ============================================================ 收藏
    def list_favorites(self, owner: str = "guest") -> List[Dict[str, Any]]:
        favs = self.repo.favorites.for_owner(owner)
        favs.sort(key=lambda f: -f.create_time)
        out = []
        for f in favs:
            detail = self.unit.unit_detail(f.unit_id)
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
        fid = next_id("F", [f.id for f in favs])
        self.repo.favorites.upsert(Favorite(fid, owner, unit_id, time.time()))
        return {"ok": True, "favorite_id": fid, "duplicated": False}

    def remove_favorite(self, unit_id: str, owner: str = "guest") -> Dict[str, Any]:
        favs = self.repo.favorites.load_all()
        left = [f for f in favs if not (f.unit_id == unit_id and f.owner == owner)]
        if len(left) == len(favs):
            return {"error": "未收藏该房源"}
        self.repo.favorites.save_all(left)
        return {"ok": True}
