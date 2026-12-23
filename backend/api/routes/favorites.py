from backend.core.response import ok, fail
from backend.core.validation import strings


def favorites(service, params, query, body):
    return ok(service.favorite.list_favorites("guest"))


def favorite_add(service, params, query, body):
    strings(body, "unit_id")
    uid = body.get("unit_id")
    if not uid:
        return fail("缺少 unit_id")
    r = service.favorite.add_favorite(uid, "guest")
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


def favorite_del(service, params, query, body):
    r = service.favorite.remove_favorite(params["uid"], "guest")
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


ROUTES = [
    ("GET", r"/api/favorites", favorites),
    ("POST", r"/api/favorites", favorite_add),
    ("DELETE", r"/api/favorites/(?P<uid>[\w\-]+)", favorite_del),
]
