import json
import statistics
import time
from pathlib import Path

from src.codelens.config import QUESTIONS_PATH, TOP_K
from src.codelens.search import CodeSearch

LATENCY_LIMIT_MS = 3000


def main() -> int:
    questions = json.loads(Path(QUESTIONS_PATH).read_text(encoding="utf-8"))

    t0 = time.perf_counter()
    searcher = CodeSearch()
    cold_init_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    searcher.search(questions[0]["query"], top_k=TOP_K)
    first_search_ms = (time.perf_counter() - t1) * 1000
    cold_total_ms = (time.perf_counter() - t0) * 1000

    warm_times: list[float] = []
    for item in questions:
        start = time.perf_counter()
        rows = searcher.search(item["query"], top_k=TOP_K)
        elapsed_ms = (time.perf_counter() - start) * 1000
        warm_times.append(elapsed_ms)
        if len(rows) != TOP_K:
            raise RuntimeError(f"{item['question_id']}: expected {TOP_K} results, got {len(rows)}")

    sample_path = Path("dataset_case3_v1.0_fix/sample_queries.txt")
    sample_lines = sample_path.read_text(encoding="utf-8").strip().splitlines()[:10]
    sample_times: list[float] = []
    for line in sample_lines:
        start = time.perf_counter()
        searcher.search(line, top_k=TOP_K)
        sample_times.append((time.perf_counter() - start) * 1000)

    print("=== CodeLens Latency Benchmark ===")
    print()
    print(f"Cold init (CodeSearch load):     {cold_init_ms:.0f} ms")
    print(f"First search after init:         {first_search_ms:.0f} ms")
    print(f"Cold init + first search total:  {cold_total_ms:.0f} ms")
    print()
    print("Warm search (15 eval questions):")
    print(f"  min:    {min(warm_times):.0f} ms")
    print(f"  max:    {max(warm_times):.0f} ms")
    print(f"  mean:   {statistics.mean(warm_times):.0f} ms")
    print(f"  median: {statistics.median(warm_times):.0f} ms")
    print(f"  p95:    {sorted(warm_times)[max(0, int(0.95 * len(warm_times)) - 1)]:.0f} ms")
    print()
    print("Warm search (10 sample queries):")
    print(f"  min:    {min(sample_times):.0f} ms")
    print(f"  max:    {max(sample_times):.0f} ms")
    print(f"  mean:   {statistics.mean(sample_times):.0f} ms")
    print()
    print("Per eval question:")
    for item, elapsed_ms in zip(questions, warm_times):
        status = "OK" if elapsed_ms < LATENCY_LIMIT_MS else "SLOW"
        print(f"  {item['question_id']} [{item['language']}]: {elapsed_ms:.0f} ms  {status}")
    print()
    all_ok = all(ms < LATENCY_LIMIT_MS for ms in warm_times)
    print(f"Target: < {LATENCY_LIMIT_MS} ms per warm query")
    print(f"All 15 eval queries under 3s: {'YES' if all_ok else 'NO'}")
    print(f"Worst warm query: {max(warm_times):.0f} ms")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
