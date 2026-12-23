"""程序入口：启动 Web 服务。

用法::

    python -m main               # 默认 127.0.0.1:8760
    python -m main --port 9000   # 指定端口
    python -m main --seed        # 启动前重新生成演示数据
"""
import argparse
import sys
import webbrowser

from backend import config as C
from backend.api.server import serve
from backend.services.haofang_service import HaoFangService


def main(argv=None):
    parser = argparse.ArgumentParser(description=C.APP_NAME)
    parser.add_argument("--host", default=C.HOST, help="监听地址")
    parser.add_argument("--port", type=int, default=C.PORT, help="监听端口")
    parser.add_argument("--seed", action="store_true", help="启动前重新生成演示数据")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = parser.parse_args(argv)

    service = HaoFangService()
    counts = service.repo.warm_up()
    if args.seed or counts["projects"] == 0:
        print("[初始化] 正在生成演示数据 ...")
        print("[初始化]", service.seed())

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
