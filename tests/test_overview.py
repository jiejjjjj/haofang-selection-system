import tempfile
import unittest
from pathlib import Path

from backend import config
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService


class OverviewTests(unittest.TestCase):
    def test_dashboard_uses_same_counts_including_zeroes(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repository.at(Path(tmp))
            service = HaoFangService(repo)
            service.seed()
            units = repo.units.load_all()
            for rows in (units, units[:1], []):
                repo.units.save_all(rows)
                expected = {key: sum(u.status == key for u in rows) for key in config.UNIT_STATUSES}
                overview = service.overview()
                self.assertEqual(service.dashboard()["overview"], overview)
                self.assertEqual(overview["by_status"], expected)
                self.assertEqual(overview["unit_available"], expected["在售"])
                self.assertEqual(overview["unit_count"], len(rows))
