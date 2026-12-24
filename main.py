"""程序入口：启动 Web 服务。

用法::

    python -m main               # 默认 127.0.0.1:8760
    python -m main --port 9000   # 指定端口
    python -m main --seed        # 启动前重新生成演示数据
"""
import argparse
import sys
import webbrowser
from pathlib import Path

from backend.repositories.json_store import DataError

from backend import config as C
from backend.api.server import serve
from backend.services.haofang_service import HaoFangService


def main(argv=None):
    parser = argparse.ArgumentParser(description=C.APP_NAME)
    parser.add_argument("--host", default=C.HOST, help="监听地址")
    parser.add_argument("--port", type=int, default=C.PORT, help="监听端口")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--seed", action="store_true", help="启动前重新生成演示数据")
    action.add_argument("--backup", type=Path, help="停服备份到新 ZIP 后退出")
    action.add_argument("--verify", type=Path, help="仅校验 ZIP 备份")
    action.add_argument("--restore", type=Path, help="停服校验并恢复 ZIP 后退出")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args(argv)

    service = HaoFangService()
    repo = service.repo
    try:
        for path, operation in ((args.backup, repo.backup), (args.verify, repo.verify),
                                (args.restore, repo.restore)):
            if path:
                print("[数据]", operation(path))
                return 0
        if args.seed or repo.is_new():
            print("[初始化]", service.seed())
        else:
            repo.warm_up()
    except (DataError, OSError) as exc:
        print(f"[数据错误] {exc}。请检查数据目录或使用 --restore 恢复备份。", file=sys.stderr)
        return 1

    httpd = serve(args.host, args.port, service=service)
    url = f"http://{args.host}:{args.port}/"
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[退出] 服务已停止")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
