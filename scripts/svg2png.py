# -*- coding: utf-8 -*-
"""把 docs/diagrams 下的 SVG 批量转成 PNG（供 Word 报告插图使用）。

实现方式：用 Edge/Chrome 无头模式打开 SVG 后截图。若本机没有 Edge/Chrome，
则跳过并在控制台说明（SVG 仍可直接插入 Word 2016+）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG_DIR = ROOT / "docs" / "diagrams"
PNG_DIR = ROOT / "docs" / "diagrams_png"

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser() -> str | None:
    for p in CANDIDATES:
        if Path(p).exists():
            return p
    for name in ("msedge", "chrome", "chromium"):
        w = shutil.which(name)
        if w:
            return w
    return None


def convert(browser: str, svg: Path, out: Path) -> bool:
    import re
    head = svg.read_text(encoding="utf-8", errors="ignore")[:600]
    m = re.search(r'width="(\d+)"\s+height="(\d+)"', head)
    if not m:
        return False
    w, h = int(m.group(1)), int(m.group(2))
    scale = 2  # 2 倍分辨率，保证 Word 打印清晰
    with tempfile.TemporaryDirectory() as td:
        prof = Path(td) / "prof"
        cmd = [
            browser,
            "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--default-background-color=FFFFFFFF",
            f"--user-data-dir={prof}",
            f"--screenshot={out}",
            f"--window-size={w},{h}",
            "--virtual-time-budget=2500",
            svg.as_uri(),
        ]
        r = subprocess.run(cmd, capture_output=True, timeout=90)
    return out.exists() and out.stat().st_size > 1000


def main() -> int:
    browser = find_browser()
    if not browser:
        print("[跳过] 未找到 Edge/Chrome，无法自动转 PNG。")
        print("       SVG 文件可直接插入 Word 2016 及以上版本。")
        return 0
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(SVG_DIR.glob("*.svg"))
    ok = 0
    for i, svg in enumerate(files, 1):
        out = PNG_DIR / (svg.stem + ".png")
        try:
            if convert(browser, svg, out):
                print(f"  [{i:2d}/{len(files)}] {out.name:44s} {out.stat().st_size/1024:7.1f} KB")
                ok += 1
            else:
                print(f"  [{i:2d}/{len(files)}] {svg.name} 转换失败")
        except Exception as e:
            print(f"  [{i:2d}/{len(files)}] {svg.name} 异常：{e}")
    print(f"\n成功转换 {ok}/{len(files)} 张，输出目录：{PNG_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
