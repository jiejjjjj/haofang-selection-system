"""标准库 HTTP 适配层。每个服务器实例独立绑定应用与资源目录。"""
import json
import mimetypes
import threading
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from backend import config as C
from backend.api.routes import MODULES
from backend.core.response import InvalidRequest, fail
from backend.core.router import Router
from backend.services.haofang_service import HaoFangService

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")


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
            self._send_json(*fail("资源不存在", 404))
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

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 1048576 or self.headers.get("Transfer-Encoding"):
                self.close_connection = True
                raise InvalidRequest("请求长度无效或超过 1 MiB")
            data = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except InvalidRequest:
            raise
        except (ValueError, RecursionError) as exc:
            self.close_connection = True
            raise InvalidRequest("无效的请求长度或 JSON") from exc
        if not isinstance(data, dict):
            raise InvalidRequest("请求体必须为 JSON 对象")
        return data

    def _dispatch(self):
        try:
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            body = self._read_body()
            if path.startswith("/api/"):
                values = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                if any(len(v) != 1 for v in values.values()):
                    raise InvalidRequest("请勿重复传入同名参数")
                query = {k: v[0] for k, v in values.items()}
                with self.server.lock:
                    result = self.server.router.dispatch(self.command, path, query, body)
            else:
                return self._static(path)
        except InvalidRequest as exc:
            result = fail(str(exc))
        except Exception:
            traceback.print_exc()
            result = fail("服务器内部错误", 500)
        self._send_json(*result)

    def _static(self, path):
        root = self.server.frontend
        relative = path.removeprefix("/") or "index.html"
        try:
            if "\\" in relative or ":" in relative or ".." in Path(relative).parts:
                raise ValueError
            target = (root / relative).resolve()
            target.relative_to(root)
        except (ValueError, RuntimeError, OSError):
            return self._send_json(*fail("非法路径", 403))
        self._send_file(target)

    do_GET = do_POST = do_PUT = do_DELETE = _dispatch

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def serve(host=C.HOST, port=C.PORT, *, service=None, frontend=C.FRONTEND_DIR):
    service = service or HaoFangService()
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.router = Router(service, MODULES)
    httpd.lock = threading.RLock()
    httpd.frontend = Path(frontend).resolve()
    print(f"{C.APP_NAME} http://{host}:{httpd.server_port}/")
    return httpd
