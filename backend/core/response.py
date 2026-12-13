"""统一 HTTP 响应，兼容原有 ok/error 字段。"""


class InvalidRequest(ValueError):
    pass


def fail(message, status=400):
    return status, {"ok": False, "success": False, "code": status * 100 + 1,
                    "message": message, "error": message, "data": None}


def ok(data):
    if isinstance(data, dict) and "error" in data:
        return fail(data["error"], 404)
    return 200, {"ok": True, "success": True, "code": 200,
                 "message": "成功", "data": data}
