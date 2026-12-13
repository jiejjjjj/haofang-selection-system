from backend import config as C
from backend.core.response import ok


def health(service, params, query, body):
    return ok({"status": "up", "app": C.APP_NAME, "version": C.APP_VERSION,
               "counts": service.repo.warm_up()})


def overview(service, params, query, body):
    return ok(service.statistics.overview())


def meta(service, params, query, body):
    """前端初始化所需的全部枚举与规则元信息。"""
    projects = service.catalog.list_projects()
    districts = sorted({p["district"] for p in projects})
    layouts = service.catalog.list_layouts()
    return ok({
        "app": {"name": C.APP_NAME, "short": C.APP_SHORT, "version": C.APP_VERSION},
        "projects": projects,
        "districts": districts,
        "statuses": C.UNIT_STATUSES,
        "appointment_statuses": C.APPOINTMENT_STATUSES,
        "orientations": list(C.ORIENTATIONS.keys()),
        "bedrooms": sorted({l["bedrooms"] for l in layouts}),
        "area_range": {
            "min": min((l["building_area"] for l in layouts), default=0),
            "max": max((l["building_area"] for l in layouts), default=0),
        },
        "rules": service.evaluation.rule_info(),
        "page_size": C.PAGE_SIZE,
        "max_compare": C.MAX_COMPARE,
    })


def admin_dashboard(service, params, query, body):
    return ok(service.statistics.dashboard())


def admin_seed(service, params, query, body):
    return ok(service.seed())


ROUTES = [
    ("GET", r"/api/health", health),
    ("GET", r"/api/overview", overview),
    ("GET", r"/api/meta", meta),
    ("GET", r"/api/admin/dashboard", admin_dashboard),
    ("POST", r"/api/admin/seed", admin_seed),
]
