"""自研排序算法实现 + 性能基准。

对应课题十一中房源的排序需求，同时作为课程设计"算法与数据结构"
部分的演示内容：同一份数据下不同排序算法的耗时差异。

所有排序函数均返回升序新列表，不修改入参。
"""
import heapq
import random
import time
from typing import Callable, Dict, List, Tuple


# =================================================================== 算法实现
def bubble_sort(arr: list) -> list:
    """冒泡排序 O(n²)：作为 O(n²) 对照组。带提前退出优化。"""
    a = list(arr)
    n = len(a)
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if a[j] > a[j + 1]:
                a[j], a[j + 1] = a[j + 1], a[j]
                swapped = True
        if not swapped:
            break
    return a


def quick_sort(arr: list) -> list:
    """三数取中 + 三向切分快速排序，平均 O(n log n)。

    优化点：
    - 三数取中避免在近似有序数据上退化；
    - 三向切分高效处理大量重复键（房源排序中大量价格/评分重复）；
    - 小数组切换插入排序；
    - 递归较小一侧、迭代较大一侧，控制栈深。
    """
    a = list(arr)
    _quick_sort_inplace(a, 0, len(a) - 1)
    return a


def _quick_sort_inplace(a: list, lo: int, hi: int) -> None:
    while lo < hi:
        if hi - lo < 16:
            for i in range(lo + 1, hi + 1):
                v, j = a[i], i - 1
                while j >= lo and a[j] > v:
                    a[j + 1] = a[j]
                    j -= 1
                a[j + 1] = v
            return
        mid = (lo + hi) // 2
        # 三数取中
        if a[lo] > a[mid]:
            a[lo], a[mid] = a[mid], a[lo]
        if a[lo] > a[hi]:
            a[lo], a[hi] = a[hi], a[lo]
        if a[mid] > a[hi]:
            a[mid], a[hi] = a[hi], a[mid]
        pivot = a[mid]
        # 三向切分
        lt, i, gt = lo, lo, hi
        while i <= gt:
            if a[i] < pivot:
                a[lt], a[i] = a[i], a[lt]
                lt += 1
                i += 1
            elif a[i] > pivot:
                a[i], a[gt] = a[gt], a[i]
                gt -= 1
            else:
                i += 1
        if lt - lo < hi - gt:
            _quick_sort_inplace(a, lo, lt - 1)
            lo = gt + 1
        else:
            _quick_sort_inplace(a, gt + 1, hi)
            hi = lt - 1


def heap_sort(arr: list) -> list:
    """堆排序 O(n log n)：自建最大堆后依次交换堆顶到末尾。

    步骤：
    1. 建堆：从最后一个非叶结点向上调整，构造最大堆（堆顶为最大值）；
    2. 排序：每次把堆顶（当前最大值）与堆尾交换，堆规模缩小 1 后重新下沉调整；
    3. 全部交换完成后数组即为升序。

    这里不用 heapq 的封装，而是手写 sift_down，便于在报告中展示
    堆调整的完整过程（详细设计的程序流程图即基于此实现）。
    """
    a = list(arr)
    n = len(a)

    def sift_down(start: int, end: int) -> None:
        """在 a[start..end] 范围内把 a[start] 下沉到正确位置（最大堆）。"""
        root = start
        while True:
            child = 2 * root + 1          # 左孩子
            if child > end:
                break
            if child + 1 <= end and a[child] < a[child + 1]:
                child += 1                # 取较大的孩子
            if a[root] < a[child]:
                a[root], a[child] = a[child], a[root]
                root = child
            else:
                break

    # 阶段 1：建最大堆
    for start in range(n // 2 - 1, -1, -1):
        sift_down(start, n - 1)
    # 阶段 2：依次取堆顶放末尾
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        sift_down(0, end - 1)
    return a


def merge_sort(arr: list) -> list:
    """归并排序 O(n log n)，稳定排序。"""
    a = list(arr)
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    return _merge(merge_sort(a[:mid]), merge_sort(a[mid:]))


def _merge(left: list, right: list) -> list:
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def insertion_sort(arr: list) -> list:
    """插入排序 O(n²)，小规模数据下常数极小。"""
    a = list(arr)
    for i in range(1, len(a)):
        v, j = a[i], i - 1
        while j >= 0 and a[j] > v:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = v
    return a


def tim_sort(arr: list) -> list:
    """Python 内建 sorted（Timsort 实现），作为工业级对照组。"""
    return sorted(arr)


ALGORITHMS: Dict[str, Callable[[list], list]] = {
    "bubble": bubble_sort,
    "quick": quick_sort,
    "heap": heap_sort,
    "merge": merge_sort,
    "insertion": insertion_sort,
    "tim": tim_sort,
}

# 前端下拉框展示用
ALGORITHM_LABELS = {
    "quick": "快速排序（三数取中+三向切分）",
    "heap": "堆排序（自建堆）",
    "merge": "归并排序（稳定）",
    "bubble": "冒泡排序（对照组）",
    "insertion": "插入排序",
    "tim": "Timsort（内建 sorted）",
}


# =================================================================== 键排序
def sort_by_key(items: list, key: Callable, reverse: bool = False,
                algorithm: str = "quick") -> list:
    """按 key 对任意对象列表排序。

    实现方式：先取出键值用自研算法排序，得到有序键序列后按序回填对象，
    从而把"整数排序"与"对象排序"解耦，也让自研算法可以直接作用于业务数据。

    为处理重复键，使用 (key, 原始下标) 复合键参与比较。
    """
    if not items:
        return []
    fn = ALGORITHMS.get(algorithm, quick_sort)
    pairs: List[Tuple] = [(key(it), i) for i, it in enumerate(items)]
    sorted_pairs = fn(pairs)
    if reverse:
        sorted_pairs = list(reversed(sorted_pairs))
    return [items[i] for _, i in sorted_pairs]


# =================================================================== 性能基准
class SortBench:
    """对多种排序算法在多档规模下做性能基准。

    用法::

        bench = SortBench()
        res = bench.run(sizes=[100, 1000], repeat=5)
    """

    def __init__(self, seed: int = 42):
        self.seed = seed

    def run(
        self,
        sizes=(100, 1000, 5000, 10000),
        repeat: int = 5,
        skip_above: int = 20000,
    ) -> Dict[str, List[float]]:
        """返回 {算法名: [每个 size 的平均耗时秒]}；跳过项填 NaN。"""
        rng = random.Random(self.seed)
        results: Dict[str, List[float]] = {k: [] for k in ALGORITHMS}
        for size in sizes:
            data = [rng.randint(-10 ** 6, 10 ** 6) for _ in range(size)]
            for name, fn in ALGORITHMS.items():
                if name in ("bubble", "insertion") and size > skip_above:
                    results[name].append(float("nan"))
                    continue
                total = 0.0
                for _ in range(repeat):
                    arr = list(data)
                    t0 = time.perf_counter()
                    fn(arr)
                    total += time.perf_counter() - t0
                results[name].append(total / repeat)
        return results


def bench_records(sizes=(100, 1000, 5000, 10000), repeat: int = 5) -> Dict[str, List[float]]:
    """按"房源记录"真实场景做基准：以 (单价, 面积, 评分) 复合键排序。

    相比纯整数基准，更贴近系统实际调用，可在报告中作为"真实场景性能"佐证。
    """
    rng = random.Random(7)
    out: Dict[str, List[float]] = {k: [] for k in ALGORITHMS}
    for size in sizes:
        records = [
            (rng.randint(3000, 30000), round(rng.uniform(35, 200), 1), rng.randint(50, 100))
            for _ in range(size)
        ]
        for name, fn in ALGORITHMS.items():
            if name in ("bubble", "insertion") and size > 20000:
                out[name].append(float("nan"))
                continue
            total = 0.0
            for _ in range(repeat):
                data = list(records)
                t0 = time.perf_counter()
                fn(data)
                total += time.perf_counter() - t0
            out[name].append(total / repeat)
    return out
