from backend import config as C
from backend.algorithms.sort_bench import ALGORITHM_LABELS
from backend.core.response import ok, fail
from backend.core.validation import choice, positive


def projects(service, params, query, body):
    return ok(service.catalog.list_projects())


def project(service, params, query, body):
    p = service.catalog.get_project(params["pid"])
    return ok(p) if p else fail("楼盘不存在", 404)


def buildings(service, params, query, body):
    return ok(service.catalog.list_buildings(query.get("project_id")))


def building_grid(service, params, query, body):
    return ok(service.unit.building_grid(params["bid"]))


def layouts(service, params, query, body):
    return ok(service.catalog.list_layouts(query.get("project_id")))


def layout_rank(service, params, query, body):
    top = positive(query, "top", 10)
    algo = choice(query, "algorithm", C.DEFAULT_SORT_ALGORITHM, ALGORITHM_LABELS)
    return ok(service.catalog.rank_layouts(top_n=top, algorithm=algo))


def layout(service, params, query, body):
    l = service.catalog.get_layout(params["lid"])
    return ok(l) if l else fail("户型不存在", 404)


ROUTES = [
    ("GET", r"/api/projects", projects),
    ("GET", r"/api/projects/(?P<pid>[\w\-]+)", project),
    ("GET", r"/api/buildings", buildings),
    ("GET", r"/api/buildings/(?P<bid>[\w\-]+)/grid", building_grid),
    ("GET", r"/api/layouts", layouts),
    ("GET", r"/api/layouts/rank", layout_rank),
    ("GET", r"/api/layouts/(?P<lid>[\w\-]+)", layout),
]
