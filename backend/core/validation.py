import math
import re
from datetime import datetime

from backend.core.response import InvalidRequest


_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def date_text(values, key, default=None):
    """校验 YYYY-MM-DD 日期查询参数；缺省或空串返回默认值。"""
    value = values.get(key)
    if value in (None, ""):
        return default
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        raise InvalidRequest(f"{key} 必须是 YYYY-MM-DD 格式的日期")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise InvalidRequest(f"{key} 不是有效的日期")
    return value


def positive(values, key, default):
    value = str(values.get(key, default))
    if not re.fullmatch(r"[0-9]{1,10}", value) or int(value) == 0:
        raise InvalidRequest(f"{key} 必须是最多 10 位的正整数")
    return int(value)


def choice(values, key, default, allowed):
    value = values.get(key, default)
    if value not in allowed:
        raise InvalidRequest(f"{key} 不在允许范围内")
    return value


def number(value, key):
    try:
        if not isinstance(value, bool) and math.isfinite(float(value)):
            return float(value)
    except (TypeError, ValueError, OverflowError):
        pass
    raise InvalidRequest(f"{key} 必须为有限数字")


def strings(values, *keys):
    for key in keys:
        if key in values and not isinstance(values[key], str):
            raise InvalidRequest(f"{key} 必须是字符串")


def weights(values):
    if values is None:
        return None
    if not isinstance(values, dict):
        raise InvalidRequest("weights 必须为对象")
    return {k: number(v, k) for k, v in values.items()}
