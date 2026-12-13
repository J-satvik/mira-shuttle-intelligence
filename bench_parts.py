"""python3 bench_parts.py PRACTICE_DATA_DIR : load, total, p95 and peak memory."""
import json, math, subprocess, sys, time
import parts

def one(part, folder, scan):
    import resource
    start = time.perf_counter()
    if part == "rush":
        parts.rush(folder); load, p95 = None, None
    else:
        answer = parts.PARTS[part](folder, scan)
        queries = parts.read(folder, parts.QUERIES[part])
        load = time.perf_counter() - start
        for q in queries: json.dumps(answer(q))
    total = time.perf_counter() - start
    if part != "rush":  # five warm passes, after the single-run total
        times = []
        for _ in range(5):
            for q in queries:
                t = time.perf_counter(); answer(q); times.append(time.perf_counter() - t)
        p95 = sorted(times)[math.ceil(.95 * len(times)) - 1] * 1000
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1 << 20 if sys.platform == "darwin" else 1 << 10)
    ms = lambda v, f: "-" if v is None else format(v, f)
    print(f"{part:8}{'scan' if scan else 'entry':6} load {ms(load, '.3f')} s | total {total:.3f} s | p95 {ms(p95, '.4f')} ms | peak {peak:.0f} MiB")

if __name__ == "__main__":
    if len(sys.argv) > 2:
        one(sys.argv[1], sys.argv[2], sys.argv[3] == "1")
    else:
        for size in ("1000", "10000"):
            print("==", size, flush=True)
            for part in [*parts.PARTS, "rush"]:
                for scan in ([0] if part == "rush" else [0, 1]):
                    subprocess.run([sys.executable, __file__, part, f"{sys.argv[1]}/{size}", str(scan)], check=True)
