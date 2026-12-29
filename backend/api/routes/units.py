from backend import config as C
from backend.algorithms.sort_bench import ALGORITHM_LABELS
from backend.core.response import ok, fail, InvalidRequest
from backend.core.validation import choice, positive, number

SORT_FIELDS = ("score", "price", "unit_price", "area", "floor", "bedrooms", "efficiency")


def units(service, params, query, body):
    def num(key):
        return number(query[key], key) if key in query else None

    for field in ("area", "price"):
        lo, hi = num(field + "_min"), num(field + "_max")
        if lo is not None and hi is not None and lo > hi:
            raise InvalidRequest(f"{field} 下限不能高于上限")

    res = service.unit.list_units(
        project_id=query.get("project_id") or None,
        building_id=query.get("building_id") or None,
        layout_id=query.get("layout_id") or None,
        status=query.get("status") or None,
        orientation=query.get("orientation") or None,
        price_min=num("price_min"), price_max=num("price_max"),
        area_min=num("area_min"), area_max=num("area_max"),
        bedrooms=positive(query, "bedrooms", None) if "bedrooms" in query else None,
        keyword=query.get("keyword") or None,
        sort_by=choice(query, "sort_by", "score", SORT_FIELDS),
        order=choice(query, "order", "desc", ("asc", "desc")),
        algorithm=choice(query, "algorithm", C.DEFAULT_SORT_ALGORITHM, ALGORITHM_LABELS),
        distinct_layout=choice(query, "distinct_layout", "0", ("0", "1")) == "1",
        page=positive(query, "page", 1),
        page_size=positive(query, "page_size", C.PAGE_SIZE),
    )
    return ok(res)


def unit_detail(service, params, query, body):
    d = service.unit.unit_detail(params["uid"])
    return ok(d) if d else fail("房源不存在", 404)


def intentions(service, params, query, body):
    return ok(service.unit.intentions())


def set_intention(selected):
    def handler(service, params, query, body):
        result = service.unit.set_intent(params["uid"], selected)
        return fail(result["error"]) if "error" in result else ok(result)
    return handler


ROUTES = [
    ("GET", r"/api/intentions", intentions),
    ("PUT", r"/api/intentions/(?P<uid>[\w\-]+)", set_intention(True)),
    ("DELETE", r"/api/intentions/(?P<uid>[\w\-]+)", set_intention(False)),
    ("GET", r"/api/units", units),
    ("GET", r"/api/units/(?P<uid>[\w\-]+)", unit_detail),
]
