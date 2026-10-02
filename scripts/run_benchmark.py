"""离线运行排序算法基准 + 评估引擎基准，结果写入 docs/benchmark_results.md。

用法::

    python scripts/run_benchmark.py
"""
import sys
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import config as C
from backend.seed import build_seed_data
from backend.services.evaluator import LayoutEvaluator
from backend.services.sort_bench import SortBench, bench_records

OUT = Path(__file__).resolve().parent.parent / "docs" / "benchmark_results.md"


def bench_sort_pure():
    """纯整数排序基准。"""
    sizes = [100, 1000, 5000, 10000, 50000]
    res = SortBench().run(sizes=sizes, repeat=5)
    return sizes, res


def bench_sort_records():
    """房源记录排序基准（贴近真实场景）。"""
    sizes = [100, 1000, 5000, 10000, 50000]
    return sizes, bench_records(sizes=sizes, repeat=5)


def bench_evaluator():
    """评估引擎吞吐基准。"""
    d = build_seed_data()
    layouts = d["layouts"]
    units = d["units"]
    ev = LayoutEvaluator()

    # 单次评估耗时
    n_loop = 500
    t0 = time.perf_counter()
    for _ in range(n_loop):
        for l in layouts:
            ev.evaluate(l)
    per_eval = (time.perf_counter() - t0) / (n_loop * len(layouts)) * 1000

    # 全量房源列表查询（含逐户型评估缓存 + 排序 + 分页）
    from backend.services.haofang_service import HaoFangService
    rows = []
    for n in (100, 780):
        us = units[:n]
        tracemalloc.start()
        t0 = time.perf_counter()
        ev_all = {l.id: ev.evaluate(l) for l in layouts}
        items = sorted(
            ([u, ev_all.get(u.layout_id, {}).get("total", 0)] for u in us),
            key=lambda x: -x[1],
        )
        elapsed = (time.perf_counter() - t0) * 1000
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append((n, elapsed, peak / 1024))
    return per_eval, rows


def main():
    print("[1/3] 纯整数排序基准 ...")
    sizes, res = bench_sort_pure()
    print("[2/3] 房源记录排序基准 ...")
    r_sizes, r_res = bench_sort_records()
    print("[3/3] 评估引擎基准 ...")
    per_eval, eval_rows = bench_evaluator()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        f.write("# “好房子”选房系统 性能基准结果\n\n")
        f.write("> 自动生成。环境：Python 3.10+ / Windows / 仅标准库。\n\n")
        f.write("## 1. 纯整数排序基准（毫秒，5 次平均）\n\n")
        f.write("| 规模 | bubble | insertion | quick | heap | merge | tim |\n")
        f.write("|------|--------|-----------|-------|------|-------|-----|\n")
        for i, sz in enumerate(sizes):
            cells = []
            for k in ["bubble", "insertion", "quick", "heap", "merge", "tim"]:
                v = res[k][i]
                cells.append("跳过" if v != v else f"{v * 1000:.3f}")
            f.write(f"| {sz} | " + " | ".join(cells) + " |\n")

        f.write("\n## 2. 房源记录排序基准（毫秒，按 (单价, 面积, 评分) 复合键）\n\n")
        f.write("| 规模 | bubble | insertion | quick | heap | merge | tim |\n")
        f.write("|------|--------|-----------|-------|------|-------|-----|\n")
        for i, sz in enumerate(r_sizes):
            cells = []
            for k in ["bubble", "insertion", "quick", "heap", "merge", "tim"]:
                v = r_res[k][i]
                cells.append("跳过" if v != v else f"{v * 1000:.3f}")
            f.write(f"| {sz} | " + " | ".join(cells) + " |\n")

        f.write(f"\n## 3. 户型评估引擎基准\n\n")
        f.write(f"- 单次六维度评估平均耗时：**{per_eval:.3f} ms**\n\n")
        f.write("| 房源数 | 全量评估+排序耗时(ms) | 内存峰值(KB) |\n")
        f.write("|--------|----------------------|--------------|\n")
        for n, t, kb in eval_rows:
            f.write(f"| {n} | {t:.2f} | {kb:.0f} |\n")

        f.write("\n## 4. 结论\n\n")
        try:
            q10k = res["quick"][3] * 1000
            b10k = res["bubble"][3] * 1000
            t10k = res["tim"][3] * 1000
            f.write(
                f"- 1 万条数据下，自研快速排序耗时约 {q10k:.1f} ms，"
                f"冒泡排序约 {b10k:.0f} ms，相差约 **{b10k / q10k:.0f} 倍**；"
                f"Python 内建 Timsort 约 {t10k:.2f} ms。\n"
            )
        except (IndexError, ZeroDivisionError):
            pass
        f.write(
            f"- 评估引擎单户型评估 {per_eval:.3f} ms，意味着即使"
            f"几百套房源同时在线评估，总耗时也在百毫秒级，满足交互式查询需求。\n"
        )
    print("[OK] 基准结果已写入", OUT)


if __name__ == "__main__":
    main()
