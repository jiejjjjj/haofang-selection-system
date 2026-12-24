import tempfile
import unittest
from pathlib import Path

from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService


class GridTests(unittest.TestCase):
    def test_all_floors_match_units_and_details(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repository.at(Path(tmp))
            service = HaoFangService(repo)
            service.seed()
            units = {u.id: u for u in repo.units.load_all()}
            seen = set()
            for building in service.list_buildings():
                grid = service.building_grid(building["id"])
                self.assertEqual(grid["stats"]["available"], building["unit_available"])
                self.assertEqual(grid["stats"]["total"], building["unit_total"])
                floors = [row["floor"] for row in grid["floors"]]
                self.assertEqual(floors, sorted(set(floors), reverse=True))
                available = 0
                for row in grid["floors"]:
                    numbers = [cell["room_no"] for cell in row["units"]]
                    self.assertEqual(numbers, sorted(numbers))
                    for cell in row["units"]:
                        u = units[cell["unit_id"]]
                        self.assertNotIn(u.id, seen)
                        seen.add(u.id)
                        self.assertEqual((u.building_id, u.floor, u.room_no, u.status, u.layout_id),
                                         (building["id"], row["floor"], cell["room_no"],
                                          cell["status"], cell["layout_id"]))
                        available += u.status == "在售"
                self.assertEqual(available, grid["stats"]["available"])
                first = grid["floors"][0]["units"][0]
                detail = service.unit_detail(first["unit_id"])
                self.assertEqual(detail["unit"], units[first["unit_id"]].to_dict())
            self.assertEqual(seen, set(units))
            repo.units.save_all([])
            empty = service.building_grid(building["id"])
            self.assertEqual(empty["floors"], [])
            self.assertEqual(empty["stats"]["total"], 0)
            self.assertIn("error", service.building_grid("missing"))
