"""应用装配入口，保留既有 Python 调用接口。"""
from backend.repositories.json_store import Repository
from backend.services.catalog_service import CatalogService
from backend.services.unit_service import UnitService
from backend.services.evaluation_service import EvaluationService
from backend.services.appointment_service import AppointmentService
from backend.services.favorite_service import FavoriteService
from backend.services.statistics_service import StatisticsService


class HaoFangService:
    def __init__(self, repo: Repository | None = None):
        self.repo = repo or Repository()
        self.catalog = CatalogService(self.repo)
        self.unit = UnitService(self.repo, self.catalog)
        self.evaluation = EvaluationService(self.repo, self.catalog)
        self.appointment = AppointmentService(self.repo)
        self.favorite = FavoriteService(self.repo, self.unit)
        self.statistics = StatisticsService(self.repo, self.catalog, self.appointment)

        # 兼容旧脚本和直接使用服务的调用方。新路由直接依赖对应业务模块。
        self.list_projects = self.catalog.list_projects
        self.get_project = self.catalog.get_project
        self.list_buildings = self.catalog.list_buildings
        self.building_map = self.catalog.building_map
        self.list_layouts = self.catalog.list_layouts
        self.get_layout = self.catalog.get_layout
        self.layout_map = self.catalog.layout_map
        self.rank_layouts = self.catalog.rank_layouts
        self.list_units = self.unit.list_units
        self.get_unit = self.unit.get_unit
        self.unit_detail = self.unit.unit_detail
        self.building_grid = self.unit.building_grid
        self.evaluate_layout = self.evaluation.evaluate_layout
        self.evaluate_unit = self.evaluation.evaluate_unit
        self.compare_layouts = self.evaluation.compare_layouts
        self.rule_info = self.evaluation.rule_info
        self.advise = self.evaluation.advise
        self.create_appointment = self.appointment.create_appointment
        self.list_appointments = self.appointment.list_appointments
        self.update_appointment = self.appointment.update_appointment
        self.delete_appointment = self.appointment.delete_appointment
        self.list_favorites = self.favorite.list_favorites
        self.add_favorite = self.favorite.add_favorite
        self.remove_favorite = self.favorite.remove_favorite
        self.overview = self.statistics.overview
        self.dashboard = self.statistics.dashboard

    def seed(self) -> dict[str, int | bool]:
        """一键生成演示数据。"""
        from backend.seed import build_seed_data
        data = build_seed_data()
        self.repo.projects.save_all(data["projects"])
        self.repo.buildings.save_all(data["buildings"])
        self.repo.layouts.save_all(data["layouts"])
        self.repo.units.save_all(data["units"])
        self.repo.appointments.save_all(data["appointments"])
        self.repo.favorites.save_all(data["favorites"])
        return {
            "ok": True,
            "projects": len(data["projects"]),
            "buildings": len(data["buildings"]),
            "layouts": len(data["layouts"]),
            "units": len(data["units"]),
            "appointments": len(data["appointments"]),
        }
