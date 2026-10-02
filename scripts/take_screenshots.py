"""自动化界面截图脚本。

用 Edge 无头模式访问系统的各功能页面（借助 #hash 深链直达），
将截图输出到 docs/screenshots/，供课程设计报告"软件实现"章节使用。

用法::

    python scripts/take_screenshots.py
"""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config as C

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

BASE = f"http://127.0.0.1:{C.PORT}"
OUT_DIR = C.BASE_DIR.parent / "docs" / "screenshots"

# (文件名, 地址hash, 窗口高度)
SHOTS = [
    ("01-home", "#home", 1400),
    ("02-projects", "#projects", 1900),
    ("03-pick", "#pick", 1250),
    ("04-evaluate", "#evaluate", 1950),
    ("05-advisor", "#advisor", 1900),
    ("06-compare", "#compare=L002,L004", 2500),
    ("07-appointment", "#appointment", 1100),
    ("08-favorites", "#favorites", 1000),
    ("09-admin", "#admin", 1450),
    ("10-unit-detail", "#unit=U00110101", 1500),
]


def find_browser() -> str:
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    raise SystemExit("未找到 Edge/Chrome 浏览器，请手动安装或修改 EDGE_CANDIDATES")


def shoot(browser: str, out_file: Path, url: str, height: int) -> None:
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--no-first-run",
        "--disable-extensions",
        f"--window-size=1440,{height}",
        "--virtual-time-budget=12000",
        f"--screenshot={out_file}",
        url,
    ]
    r = subprocess.run(cmd, capture_output=True, timeout=120)
    ok = out_file.exists() and out_file.stat().st_size > 10000
    print(f"  {'OK ' if ok else 'FAIL'} {out_file.name}  ({out_file.stat().st_size // 1024} KB)" if ok
          else f"  FAIL {out_file.name}")
    if not ok:
        print("    stderr:", r.stderr.decode("utf-8", "ignore")[-200:])


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    print(f"使用浏览器：{browser}")
    print(f"输出目录：{OUT_DIR}")
    print(f"目标站点：{BASE}")
    for name, frag, h in SHOTS:
        out = OUT_DIR / f"{name}.png"
        shoot(browser, out, BASE + "/" + frag, h)
        time.sleep(0.4)
    print("全部截图完成。")


if __name__ == "__main__":
    main()
