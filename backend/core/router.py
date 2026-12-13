import re

from backend.core.response import InvalidRequest, fail


class Router:
    def __init__(self, service, modules):
        self.service = service
        self.routes = [(method, re.compile(pattern), handler)
                       for module in modules for method, pattern, handler in module.ROUTES]

    def dispatch(self, method, path, query, body):
        for verb, pattern, handler in self.routes:
            match = pattern.fullmatch(path)
            if method == verb and match:
                try:
                    return handler(self.service, match.groupdict(), query, body)
                except InvalidRequest as exc:
                    return fail(str(exc))
        return fail("接口不存在", 404)
