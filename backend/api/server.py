"""基于标准库 http.server 的 REST 接口与静态资源服务。

选型说明（对应可行性分析的技术可行性部分）：
- 直接使用 Python 标准库 http.server，系统零第三方依赖，
  在教学机房、评阅老师电脑上均可直接运行，不存在装包失败的问题；
- 前端使用原生 HTML/CSS/JavaScript，无需构建工具；
- 前后端通过 JSON 接口通信，接口层与业务层解耦，便于后续替换为
  Flask/Django 或前后端分离部署。
"""
import json
import mimetypes
import posixpath
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, Optional, Tuple

from backend import config as C
from backend.services.haofang_service import HaoFangService

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")

# 全局服务实例（单进程内存态 + JSON 文件持久化）
SERVICE = HaoFangService()
_LOCK = threading.RLock()

OWNER = "guest"   # 演示环境用固定会话主体代替登录用户


class Router:
    """极简路由表：method + path 正则 -> 处理函数。"""

    def __init__(self):
        self.routes: list = []

    def add(self, method: str, pattern: str, fn: Callable):
        self.routes.append((method.upper(), re.compile("^" + pattern + "$"), fn))

    def match(self, method: str, path: str):
        for m, rx, fn in self.routes:
            if m != method.upper():
                continue
            mt = rx.match(path)
            if mt:
                return fn, mt.groupdict()
        return None, None


router = Router()


def route(method: str, pattern: str):
    """装饰器：注册路由。"""
    def deco(fn):
        router.add(method, pattern, fn)
        return fn
    return deco


def ok(data: Any, **extra) -> Tuple[int, Dict[str, Any]]:
    body = {"ok": True, "data": data}
    body.update(extra)
    return 200, body


def fail(msg: str, code: int = 400) -> Tuple[int, Dict[str, Any]]:
    return code, {"ok": False, "error": msg}


# =================================================================== 路由定义
@route("GET", r"/api/health")
def _health(params, query, body):
    return ok({"status": "up", "app": C.APP_NAME, "version": C.APP_VERSION,
               "counts": SERVICE.repo.warm_up()})


@route("GET", r"/api/overview")
def _overview(params, query, body):
    return ok(SERVICE.overview())


@route("GET", r"/api/meta")
def _meta(params, query, body):
    """前端初始化所需的全部枚举与规则元信息。"""
    service = SERVICE
    projects = service.list_projects()
    districts = sorted({p["district"] for p in projects})
    layouts = service.list_layouts()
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
        "rules": service.rule_info(),
        "page_size": C.PAGE_SIZE,
        "max_compare": C.MAX_COMPARE,
    })


# ---------------------------------------------------------------- 楼盘 / 楼栋
@route("GET", r"/api/projects")
def _projects(params, query, body):
    return ok(SERVICE.list_projects())


@route("GET", r"/api/projects/(?P<pid>[\w\-]+)")
def _project(params, query, body):
    p = SERVICE.get_project(params["pid"])
    return ok(p) if p else fail("楼盘不存在", 404)


@route("GET", r"/api/buildings")
def _buildings(params, query, body):
    return ok(SERVICE.list_buildings(query.get("project_id")))


@route("GET", r"/api/buildings/(?P<bid>[\w\-]+)/grid")
def _building_grid(params, query, body):
    return ok(SERVICE.building_grid(params["bid"]))


# ---------------------------------------------------------------- 户型
@route("GET", r"/api/layouts")
def _layouts(params, query, body):
    return ok(SERVICE.list_layouts(query.get("project_id")))


@route("GET", r"/api/layouts/rank")
def _layout_rank(params, query, body):
    top = int(query.get("top", 10))
    algo = query.get("algorithm", C.DEFAULT_SORT_ALGORITHM)
    return ok(SERVICE.rank_layouts(top_n=top, algorithm=algo))


@route("GET", r"/api/layouts/(?P<lid>[\w\-]+)")
def _layout(params, query, body):
    l = SERVICE.get_layout(params["lid"])
    return ok(l) if l else fail("户型不存在", 404)


@route("GET", r"/api/layouts/(?P<lid>[\w\-]+)/evaluate")
def _layout_evaluate(params, query, body):
    return ok(SERVICE.evaluate_layout(params["lid"]))


@route("POST", r"/api/layouts/compare")
def _layout_compare(params, query, body):
    ids = body.get("layout_ids") or []
    if not isinstance(ids, list) or not ids:
        return fail("请选择要对比的户型")
    weights = body.get("weights")
    return ok(SERVICE.compare_layouts(ids, weights))


# ---------------------------------------------------------------- 房源
@route("GET", r"/api/units")
def _units(params, query, body):
    def num(key, cast=float):
        v = query.get(key)
        if v in (None, ""):
            return None
        try:
            return cast(v)
        except ValueError:
            return None

    res = SERVICE.list_units(
        project_id=query.get("project_id") or None,
        building_id=query.get("building_id") or None,
        layout_id=query.get("layout_id") or None,
        status=query.get("status") or None,
        orientation=query.get("orientation") or None,
        price_min=num("price_min"), price_max=num("price_max"),
        area_min=num("area_min"), area_max=num("area_max"),
        bedrooms=num("bedrooms", int),
        keyword=query.get("keyword") or None,
        sort_by=query.get("sort_by", "score"),
        order=query.get("order", "desc"),
        algorithm=query.get("algorithm", C.DEFAULT_SORT_ALGORITHM),
        page=num("page", int) or 1,
        page_size=num("page_size", int) or C.PAGE_SIZE,
    )
    return ok(res)


@route("GET", r"/api/units/(?P<uid>[\w\-]+)")
def _unit_detail(params, query, body):
    d = SERVICE.unit_detail(params["uid"])
    return ok(d) if d else fail("房源不存在", 404)


@route("GET", r"/api/units/(?P<uid>[\w\-]+)/evaluate")
def _unit_evaluate(params, query, body):
    return ok(SERVICE.evaluate_unit(params["uid"]))


# ---------------------------------------------------------------- 智能顾问
@route("POST", r"/api/advisor/recommend")
def _advisor(params, query, body):
    profile = body.get("profile") or {}
    top_n = int(body.get("top_n") or 6)
    return ok(SERVICE.advise(profile, top_n=top_n))


# ---------------------------------------------------------------- 收藏
@route("GET", r"/api/favorites")
def _favorites(params, query, body):
    return ok(SERVICE.list_favorites(OWNER))


@route("POST", r"/api/favorites")
def _favorite_add(params, query, body):
    uid = body.get("unit_id")
    if not uid:
        return fail("缺少 unit_id")
    r = SERVICE.add_favorite(uid, OWNER)
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


@route("DELETE", r"/api/favorites/(?P<uid>[\w\-]+)")
def _favorite_del(params, query, body):
    r = SERVICE.remove_favorite(params["uid"], OWNER)
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


# ---------------------------------------------------------------- 预约看房
@route("GET", r"/api/appointments")
def _appointments(params, query, body):
    return ok(SERVICE.list_appointments(query.get("status") or None))


@route("POST", r"/api/appointments")
def _appointment_add(params, query, body):
    r = SERVICE.create_appointment(body)
    return ok(r) if r.get("ok") else fail(r.get("error", "预约失败"))


@route("PUT", r"/api/appointments/(?P<aid>[\w\-]+)")
def _appointment_update(params, query, body):
    r = SERVICE.update_appointment(params["aid"], body.get("status", ""))
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


@route("DELETE", r"/api/appointments/(?P<aid>[\w\-]+)")
def _appointment_del(params, query, body):
    r = SERVICE.delete_appointment(params["aid"])
    return ok(r) if r.get("ok") else fail(r.get("error", "记录不存在"))


# ---------------------------------------------------------------- 后台
@route("GET", r"/api/admin/dashboard")
def _admin_dashboard(params, query, body):
    return ok(SERVICE.dashboard())


@route("POST", r"/api/admin/seed")
def _admin_seed(params, query, body):
    with _LOCK:
        return ok(SERVICE.seed())


# =================================================================== 请求处理
class Handler(BaseHTTPRequestHandler):
    server_version = "HaoFangServer/1.0"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------ 日志
    def log_message(self, fmt, *args):
        # 静默模式：避免控制台被静态资源请求刷屏
        if "/api/" in (self.path or ""):
            print(f"[API] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    # ------------------------------------------------------ 工具
    def _send_json(self, code: int, payload: Any):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, path):
        if not path.exists() or not path.is_file():
            self._send_json(404, {"ok": False, "error": "资源不存在"})
            return
        ctype, _ = mimetypes.guess_type(str(path))
        raw = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", (ctype or "application/octet-stream") + "; charset=utf-8"
                         if ctype and ctype.startswith("text") else (ctype or "application/octet-stream"))
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    # ------------------------------------------------------ 分发
    def _dispatch(self, method: str):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}

        if path.startswith("/api/"):
            fn, params = router.match(method, path)
            if fn is None:
                self._send_json(404, {"ok": False, "error": f"接口不存在：{method} {path}"})
                return
            body = self._read_body() if method in ("POST", "PUT", "PATCH") else {}
            try:
                with _LOCK:
                    code, payload = fn(params or {}, query, body)
            except Exception as e:  # 兜底：任何异常都转成 500 而不是中断连接
                import traceback
                traceback.print_exc()
                code, payload = 500, {"ok": False, "error": f"服务器内部错误：{e}"}
            self._send_json(code, payload)
            return

        # ---------------- 静态资源 ----------------
        if path in ("/", ""):
            path = "/index.html"
        safe = posixpath.normpath(path).lstrip("/")
        if ".." in safe:
            self._send_json(403, {"ok": False, "error": "非法路径"})
            return
        target = C.FRONTEND_DIR / safe
        self._send_file(target)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def serve(host: str = C.HOST, port: int = C.PORT):
    """启动服务。返回 server 实例，便于测试中关闭。"""
    httpd = ThreadingHTTPServer((host, port), Handler)
    print("=" * 66)
    print(f"  {C.APP_NAME}")
    print(f"  服务地址：http://{host}:{port}")
    print(f"  数据规模：{SERVICE.repo.warm_up()}")
    print("  按 Ctrl+C 停止服务")
    print("=" * 66)
    return httpd
