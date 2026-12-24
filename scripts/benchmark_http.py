"""用 python -m scripts.benchmark_http 运行单客户端 HTTP 回归基线。"""
import json
import math
import platform
import statistics
import tempfile
import threading
import time
from contextlib import redirect_stdout
from http.client import HTTPConnection
from pathlib import Path

from backend.api.server import serve
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService

WARMUP, SAMPLES = 5, 50


def measure(conn, path, body=None):
    raw = None if body is None else json.dumps(body).encode()
    samples = []
    for i in range(WARMUP + SAMPLES):
        start = time.perf_counter()
        conn.request("GET" if raw is None else "POST", path, raw,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        payload = response.read()
        elapsed = (time.perf_counter() - start) * 1000
        doc = json.loads(payload)
        if not (response.status == doc["code"] == 200 and doc["ok"] and doc["success"]
                and doc["message"] and doc["data"]["items" if raw is None else "recommendations"]):
            raise RuntimeError(f"{path} 响应异常")
        if i >= WARMUP:
            samples.append(elapsed)
    return {"median_ms": round(statistics.median(samples), 2),
            "p95_ms": round(sorted(samples)[math.ceil(0.95 * SAMPLES) - 1], 2),
            "samples_ms": [round(x, 3) for x in samples]}


def main():
    out = Path("output")
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp, (out / "requests.log").open("w", encoding="utf8") as log:
        service = HaoFangService(Repository.at(Path(tmp)))
        service.seed()
        result = dict(os=platform.platform(), python=platform.python_version(),
                      data=service.repo.warm_up(), warmup=WARMUP, samples=SAMPLES)
        with redirect_stdout(log), serve("127.0.0.1", 0, service=service) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            conn = HTTPConnection("127.0.0.1", http.server_port, timeout=10)
            try:
                result["units"] = measure(conn, "/api/units?page=1&page_size=20")
                result["advisor"] = measure(conn, "/api/advisor/recommend", {"profile": {}, "top_n": 5})
            finally:
                conn.close()
                http.shutdown()
                thread.join()
    text = json.dumps(result, indent=2, ensure_ascii=False)
    (out / "http-baseline.json").write_text(text, encoding="utf8")
    print(text)


if __name__ == "__main__":
    main()
