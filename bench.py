"""One command for all performance numbers. Windows, macOS and Linux.

  py bench.py ..\\Mira\\data            both sizes, baseline and entry
  py bench.py ..\\Mira\\data --quick    entry only (seconds, not many minutes)
"""
import json, os, platform, statistics, subprocess, sys, tempfile, time
from pathlib import Path
import chief

def peak_mib():
    if os.name != "nt":
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / (1 << 20 if sys.platform == "darwin" else 1 << 10)
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in "peak ws a b c d e f".split()]
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    c = Counters(cb=ctypes.sizeof(Counters))
    if not kernel.K32GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise OSError("Could not read peak memory")
    return c.peak / (1 << 20)

def child(folder, mode, output):
    """One clean process: full run, then 5 changes to one rider's schedule."""
    start = time.perf_counter()
    store = chief.load(folder, chief.Scan if mode == "Baseline" else chief.Store)
    questions = list(chief.read(folder, "questions"))
    with open(output, "w", encoding="utf-8") as f:
        for q in questions:
            f.write(json.dumps(chief.answer(store, q)) + "\n")
    total, peak = time.perf_counter() - start, peak_mib()

    for q in questions:  # first rider who currently has a confirmed gate
        a = chief.answer(store, q)
        if a["decision"] and a["decision"]["gate"] is not None:
            break
    else:
        return print(json.dumps([total, peak, None]))
    d = a["decision"]
    sheet = next(r for r in chief.read(folder, "dispatch") if r["id"] == d["sheet"] and r["org"] == q["org"])
    times = []
    for i in range(1, 6):
        change = dict(sheet, id=f"bench-{i}", revision=sheet["revision"] + i, gate=d["gate"] + i, at=q["at"])
        t = time.perf_counter()
        store.add("dispatch", change)
        after = chief.answer(store, q)
        times.append(time.perf_counter() - t)
        assert after["decision"]["gate"] is None, "an unconfirmed move must remove the gate"
        assert store.add("dispatch", change) == "duplicate"
    print(json.dumps([total, peak, statistics.median(times) * 1000]))

def main():
    if "--child" in sys.argv:
        return child(*sys.argv[sys.argv.index("--child") + 1:])
    data = Path(sys.argv[1])
    modes = ["Entry"] if "--quick" in sys.argv else ["Baseline", "Entry"]
    lines = [f"Machine: {platform.platform()}, {platform.processor()}, {os.cpu_count()} CPUs, "
             f"Python {platform.python_version()}", "",
             "| People | Approach | Total seconds | Peak memory MiB | Time after one update (ms) | Checker points |",
             "| ---: | --- | ---: | ---: | ---: | ---: |"]
    for size in ("1000", "10000"):
        folder = data / size / "shuttle"
        for mode in modes:
            slow = mode == "Baseline" and size == "10000"
            print(f"Running {mode} {size}..." + (" this can take 25 minutes or more" if slow else ""), flush=True)
            out = Path(tempfile.gettempdir()) / f"chief-{mode}-{size}.jsonl"
            raw = subprocess.check_output(
                [sys.executable, __file__, "--child", str(folder), mode, str(out)], text=True)
            total, peak, update = json.loads(raw)
            check = subprocess.run([sys.executable, str(data.parent / "check.py"), "shuttle", size, str(out)],
                                   capture_output=True, text=True).stdout
            score = next((s.split("|")[-1].strip() for s in check.splitlines()
                          if s.startswith("Correct groups")), "not checked")
            shown = "-" if update is None else f"{update:.3f}"
            lines.append(f"| {size} | {mode} | {total:.2f} | {peak:.0f} | {shown} | {score} |")
            print(lines[-1], flush=True)
    lines += ["", "Baseline: the same rules with a linear scan for every lookup.",
              "Total: loading, answering and writing output (Python start-up excluded).",
              "Memory: peak of a fresh process. Update: median of 5 schedule changes, data already loaded."]
    Path("bench_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved bench_results.md")

if __name__ == "__main__":
    main()
