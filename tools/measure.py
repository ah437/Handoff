"""Time real handoffs against the running sandbox. WARNING: clears the hub database."""
import statistics
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent.parent))
from hub import config, db  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 50
times = []
for _ in range(N):
    db.run("TRUNCATE runs, steps, links, reviews RESTART IDENTITY CASCADE")
    httpx.post(f"{config.SANDBOX}/control/reset")
    start = time.perf_counter()
    httpx.post(f"{config.SANDBOX}/control/close/006SBX000000001")
    while db.one("SELECT status FROM runs")["status"] != "completed":
        time.sleep(0.005)
    times.append(time.perf_counter() - start)
print(f"{N} handoffs: median {statistics.median(times):.2f}s, slowest {max(times):.2f}s, all completed")
