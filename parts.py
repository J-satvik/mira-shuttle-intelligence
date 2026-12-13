"""The four parts of the 9:10 shuttle story. Python 3.9+, standard library only.

  python3 parts.py {people|memory|context|rush} DATA_DIR > out.jsonl
  (--scan: baseline without an index, for the first three)  (rush: --workers 20)
"""
import argparse, heapq, json
from collections import deque
from pathlib import Path

def read(folder, name):
    with (Path(folder) / f"{name}.jsonl").open(encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]

def index(rows, key, scan=False):
    """Return lookup(k). Duplicate records (same id) count once."""
    unique = list({(r["org"], r["id"]): r for r in rows}.values())
    if scan:
        return lambda k: [r for r in unique if key(r) == k]
    table = {}
    for r in unique:
        table.setdefault(key(r), []).append(r)
    return lambda k: table.get(k, [])

# 01: who should Dev contact?
def people(folder, scan=False):
    get = index(read(folder, "directory"), lambda r: (r["org"], r["route"]), scan)
    def answer(q):
        name = q["name"].strip().casefold()
        found = [r for r in get((q["org"], q["route"]))
                 if r["state"] == "member" and r["active"] and q["role"] in (None, r["role"])
                 and (r["id"] == q["caller"] if name == "me" else r["name"].strip().casefold() == name)]
        action = "match" if len(found) == 1 else "ask" if found else "none"
        return {"q": q["q"], "action": action, "user": found[0]["id"] if action == "match" else None}
    return answer

# 02: what should Chief remember?
def memory(folder, scan=False):
    get = index(read(folder, "facts"), lambda r: (r["org"], r["route"]), scan)
    cache = {}  # (org, route, viewer, plan time) -> facts true on that plan
    def live(f, now):
        return all(f[k] is None or now < f[k] for k in ("forgot_at", "revoked_at"))
    def answer(q):
        plan = q["as_of"] or q["at"]
        key = (q["org"], q["route"], q["viewer"], plan)
        if scan or key not in cache:
            cache[key] = [f for f in get(key[:2]) if f["owner"] in (None, q["viewer"])
                          and f["start"] <= plan and (f["end"] is None or plan < f["end"])]
        # Deletion and revocation are checked on every use, including cache hits.
        used = {f["field"]: f for f in cache[key] if live(f, q["at"])}
        return {"q": q["q"], "gate": used["gate"]["value"] if "gate" in used else None,
                "note": used["note"]["value"] if "note" in used else None,
                "sources": sorted(used[k]["id"] for k in ("gate", "note") if k in used)}
    return answer

# 03: can Dev print the sign?
def context(folder, scan=False):
    get = index(read(folder, "blocks"), lambda r: (r["org"], r["route"], r["day"]), scan)
    def answer(q):
        blocks = [b for b in get((q["org"], q["route"], q["day"])) if b["readable"]]
        def top(kind, state):
            return max((b for b in blocks if b["kind"] == kind and b["state"] == state),
                       key=lambda b: b["rev"], default=None)
        docs, board = top("docs", "approved"), top("board", "confirmed")
        cited = [b for b in (docs, board) if b]
        ok = len(cited) == 2 and docs["gate"] == board["gate"] and sum(b["cost"] for b in cited) <= q["budget"]
        packed = [b["id"] for b in cited]
        if ok:  # cheapest guide per topic first gives the most topics
            left, topics = q["budget"] - sum(b["cost"] for b in cited), set()
            for b in sorted(blocks, key=lambda b: (b["cost"], b["id"])):
                if (b["kind"] == "guide" and b["state"] == "approved" and b["gate"] == docs["gate"]
                        and b["topic"] not in topics and b["cost"] <= left):
                    packed.append(b["id"]); topics.add(b["topic"]); left -= b["cost"]
        return {"q": q["q"], "action": "print" if ok else "hold", "gate": docs["gate"] if ok else None,
                "citations": [b["id"] for b in cited], "packed": packed}
    return answer

# 04: can everyone get the update in time?
FULL, BASIC, FAIL, BACKOFF, OPEN_BY, ALL_BY = 1200, 250, 400, 2000, 120000, 300000

def simulate(jobs, opens, workers, full_others):
    """Open users first. Returns (attempts, on_time)."""
    order = sorted(jobs.values(), key=lambda j: (j["user"] not in opens, not j["fail_first"], j["user"]))
    others = [j["user"] for j in order if j["user"] not in opens]
    full = opens | set(others[:full_others])
    fresh = [deque(j for j in order if j["user"] in opens), deque(j for j in order if j["user"] not in opens)]
    retry = [deque(), deque()]  # (ready time, job); ready times only increase
    free = [(0, w) for w in range(workers)]
    log, on_time, left = [], True, len(jobs)
    while left:
        now, w = heapq.heappop(free)
        for p in (0, 1):
            if retry[p] and retry[p][0][0] <= now:
                job, again = retry[p].popleft()[1], True; break
            if fresh[p]:
                job, again = fresh[p].popleft(), False; break
        else:
            waiting = [r[0][0] for r in retry if r]
            # Nothing ready: wait for a retry, or for another worker to create one.
            heapq.heappush(free, (min(waiting) if waiting else free[0][0] + 1, w))
            continue
        user, mode = job["user"], "full" if job["user"] in full else "basic"
        failed = job["fail_first"] and not again
        end = now + (FAIL if failed else FULL if mode == "full" else BASIC)
        log.append({"user": user, "worker": w, "start_ms": now, "mode": mode,
                    "gate": None if failed else job["gate"]})
        if failed:
            retry[user not in opens].append((end + BACKOFF, job))
        else:
            left -= 1
            on_time &= end <= (OPEN_BY if user in opens else ALL_BY)
        heapq.heappush(free, (end, w))
    return log, on_time

def rush(folder, workers=24):
    jobs = {j["user"]: j for j in read(folder, "jobs")}  # one job per person
    opens = {e["user"] for e in read(folder, "events") if e["trigger"] == "open"} & set(jobs)
    low, high = 0, len(jobs) - len(opens)
    best, ok = simulate(jobs, opens, workers, 0)
    if not ok:
        raise SystemExit("Deadlines cannot be met by this scheduler")
    while low < high:  # most full briefs that still meets both deadlines
        mid = (low + high + 1) // 2
        log, ok = simulate(jobs, opens, workers, mid)
        if ok: low, best = mid, log
        else: high = mid - 1
    return best

QUERIES = {"people": "people_queries", "memory": "memory_queries", "context": "context_queries"}
PARTS = {"people": people, "memory": memory, "context": context}

def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("part", choices=[*PARTS, "rush"])
    cli.add_argument("folder")
    cli.add_argument("--scan", action="store_true")
    cli.add_argument("--workers", type=int, default=24)
    a = cli.parse_args()
    if a.part == "rush":
        rows = rush(a.folder, a.workers)
    else:
        answer = PARTS[a.part](a.folder, a.scan)
        rows = map(answer, read(a.folder, QUERIES[a.part]))
    for row in rows:
        print(json.dumps(row))

if __name__ == "__main__":
    main()
