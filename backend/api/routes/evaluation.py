from backend import config as C
from backend.algorithms.evaluator import validate_rule_weights
from backend.core.response import ok, fail, InvalidRequest
from backend.core.validation import positive, number, strings, weights


def layout_evaluate(service, params, query, body):
    return ok(service.evaluation.evaluate_layout(params["lid"]))


def layout_compare(service, params, query, body):
    ids = body.get("layout_ids") or []
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        return fail("请选择要对比的户型")
    if len(ids) > C.MAX_COMPARE:
        return fail(f"最多对比 {C.MAX_COMPARE} 个户型")
    raw_weights = weights(body.get("weights"))
    if raw_weights is not None:
        try:
            raw_weights = validate_rule_weights(raw_weights)
        except ValueError as exc:
            raise InvalidRequest(str(exc))
    return ok(service.evaluation.compare_layouts(ids, raw_weights))


def unit_evaluate(service, params, query, body):
    return ok(service.evaluation.evaluate_unit(params["uid"]))


def advisor(service, params, query, body):
    profile = body.get("profile", {})
    if not isinstance(profile, dict):
        raise InvalidRequest("profile 必须为对象")
    profile = dict(profile)
    strings(profile, "family", "prefer_orientation", "floor_pref")
    for key in ("budget_min", "budget_max", "min_bedrooms"):
        if key in profile:
            profile[key] = number(profile[key], key)
    bedrooms = profile.get("min_bedrooms", 0)
    if bedrooms < 0 or int(bedrooms) != bedrooms:
        raise InvalidRequest("min_bedrooms 必须为非负整数")
    profile["min_bedrooms"] = int(bedrooms)
    if profile.get("budget_min", 0) > profile.get("budget_max", 300):
        raise InvalidRequest("预算下限不能高于上限")
    profile["weights"] = weights(profile.get("weights")) or {}
    return ok(service.evaluation.advise(profile, top_n=positive(body, "top_n", 6)))


ROUTES = [
    ("GET", r"/api/layouts/(?P<lid>[\w\-]+)/evaluate", layout_evaluate),
    ("POST", r"/api/layouts/compare", layout_compare),
    ("GET", r"/api/units/(?P<uid>[\w\-]+)/evaluate", unit_evaluate),
    ("POST", r"/api/advisor/recommend", advisor),
]
