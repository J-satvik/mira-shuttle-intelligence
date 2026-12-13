"""Chief: evidence-backed shuttle answers. Python 3.9+, standard library only.

  python3 chief.py DATA_DIR > out.jsonl           answer every question
  python3 chief.py DATA_DIR --explain QUESTION_ID  show one decision and its evidence
  python3 chief.py DATA_DIR --baseline             same rules, linear scans, no index
"""
import argparse, json, re, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

TABLES = ["staff", "aliases", "dispatch", "mail", "notes"]
TICKETS = "tickets@tamarind.example"
DAY = "2026-12-14"
IST = timezone(timedelta(hours=5, minutes=30))
PASS = re.compile(r"Pass (\d+) \| (?:Board (\S+)|Cancel) \| " + DAY)
TIMES = ("start", "end", "sent", "received", "at", "access_ends", "forgot")

def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None

def read(folder, name):
    with (Path(folder) / f"{name}.jsonl").open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)

def keys(table, r):
    """Every lookup a record belongs to. Organisation is part of every key."""
    o = r["org"]
    if table == "staff":    return [("staff", o, r["staff"])]
    if table == "aliases":  return [("addr", o, r["email"].casefold()), ("own", o, r["staff"])]
    if table == "mail":     return [("mail", o, r["to"].casefold())]
    if table == "dispatch": return [("trip", o, r["trip"], r["day"])]
    return [("note", o, r["owner"])]

class Store:
    def __init__(self):
        self.index = defaultdict(dict)  # key -> {record id: record}
        self.seen = {}                  # (table, org, id) -> raw record
        self.quarantined = set()

    def add(self, table, raw):
        """Apply one event: 'added', 'duplicate', 'forgotten' or 'conflict'."""
        ident = (table, raw["org"], raw["id"])
        if ident in self.quarantined:
            return "conflict"
        old = self.seen.get(ident)
        if old == raw:
            return "duplicate"
        result = "added"
        if old is not None:
            same = lambda r: {k: v for k, v in r.items() if k != "forgot"}
            if table == "notes" and same(old) == same(raw):
                # A deletion can only tighten: keep the earliest, never restore.
                gone = [x for x in (old["forgot"], raw["forgot"]) if x]
                raw = dict(raw, forgot=min(gone, key=when) if gone else None)
                result = "forgotten"
            else:  # one ID, two contents: trust neither
                for k in keys(table, old):
                    self.index[k].pop(raw["id"], None)
                self.quarantined.add(ident)
                return "conflict"
        self.seen[ident] = raw
        row = dict(raw)
        for f in TIMES:
            if f in row:
                row[f] = when(row[f])
        for k in keys(table, row):
            self.index[k][row["id"]] = row
        return result

    def get(self, *key):
        return self.index.get(key, {}).values()

class Scan(Store):
    """Baseline: identical rules, but every lookup reads the whole table."""
    def add(self, table, raw):
        result = super().add(table, raw)
        if hasattr(self, "tables"):
            if result == "added":
                self.tables[table].append({k: when(v) if k in TIMES else v for k, v in raw.items()})
            elif result != "duplicate":
                del self.tables
        return result

    def get(self, *key):
        if not hasattr(self, "tables"):
            self.tables = defaultdict(list)
            for (table, _, _), raw in self.seen.items():
                row = {k: when(v) if k in TIMES else v for k, v in raw.items()}
                self.tables[table].append(row)
        table = {"staff": "staff", "addr": "aliases", "own": "aliases",
                 "mail": "mail", "trip": "dispatch", "note": "notes"}[key[0]]
        return [r for r in self.tables[table] if key in keys(table, r)]

def owner(store, org, address, t):
    """The single alias row naming an active employee for this address at time t."""
    rows = [a for a in store.get("addr", org, address.casefold())
            if a["start"] <= t and (a["end"] is None or t < a["end"])
            and any(s["active"] for s in store.get("staff", org, a["staff"]))]
    return rows[0] if len(rows) == 1 else None

def answer(store, q):
    out = dict(q=q["id"], identity=None, passage=None, decision=None, note=None)
    org, now = q["org"], when(q["at"])
    me = owner(store, org, q["login"], now)
    if not me:
        return out
    staff = me["staff"]
    out["identity"] = {"staff": staff, "alias": me["id"]}

    best = None
    for address in {a["email"].casefold() for a in store.get("own", org, staff)}:
        for m in store.get("mail", org, address):
            if m["sender"].casefold() != TICKETS or m["sent"] > now or m["received"] > now:
                continue
            line = PASS.fullmatch(m["body"].split("\n", 1)[0].strip())
            if not line:
                continue
            to = owner(store, org, m["to"], m["sent"])
            if not to or to["staff"] != staff:
                continue
            rank = (int(line[1]), m["sent"], m["id"])
            if not best or rank > best[0]:
                best = (rank, m, to, line[2])
    if not best:
        return out
    _, mail, to, trip = best
    out["passage"] = {"mail": mail["id"], "alias": to["id"], "trip": trip}
    if not trip:
        return out

    rows = [d for d in store.get("trip", org, trip, DAY)
            if d["at"] <= now and (d["access_ends"] is None or now < d["access_ends"])]
    def latest(kind, status):
        found = [d for d in rows if d["kind"] == kind and d["status"] == status]
        return max(found, key=lambda d: (d["revision"], d["at"], d["id"]), default=None)
    sheet, marshal = latest("sheet", "approved"), latest("marshal", "confirmed")
    if sheet:
        agreed = marshal is not None and marshal["gate"] == sheet["gate"]
        out["decision"] = {"route": sheet["route"], "gate": sheet["gate"] if agreed else None,
                           "sheet": sheet["id"], "marshal": marshal["id"] if marshal else None}

    notes = [n for n in store.get("note", org, staff)
             if n["start"] <= now and (n["forgot"] is None or now < n["forgot"])]
    if notes:
        n = max(notes, key=lambda n: (n["start"], n["id"]))
        out["note"] = {"source": n["id"], "text": n["text"]}
    return out

def explain(store, q):
    """The answer, then one plain sentence of proof per claim. Note text stays hidden."""
    a = answer(store, q)
    org, now = q["org"], when(q["at"])
    who, mail, d = a["identity"], a["passage"], a["decision"]
    def ist(t):
        return f"{t.astimezone(IST):%H:%M}"
    def record(rid, *key):
        return next(r for r in store.get(*key) if r["id"] == rid)
    print(f"Question {q['id']} at {ist(now)} IST: {q['text']}")
    if not who:
        print("ANSWER: I can't confirm who is asking. Please ask the transport desk.")
        return
    if not mail or not mail["trip"]:
        why = "Your latest pass is a cancellation." if mail else "I found no valid pass."
        print(f"ANSWER: {why} Please ask the transport desk.")
    elif not d or d["gate"] is None:
        print("ANSWER: We're still checking your gate. Please ask the transport desk.")
    else:
        departs = record(d["sheet"], "trip", org, mail["trip"], DAY)["departure"]
        here = re.search(r"I.m at Gate (\d+)", q["text"])
        move = ("board at" if not here else
                "stay at" if int(here[1]) == d["gate"] else "walk to")
        print(f"ANSWER: Route {d['route']}: {move} Gate {d['gate']}. Departure {departs}.")

    print("WHY:")
    print(f"- You: this login belongs to employee {who['staff']} now (address record {who['alias']}).")
    if not mail:
        return
    address = record(who["alias"], "own", org, who["staff"])["email"].casefold()
    for own in store.get("own", org, who["staff"]):
        if own["id"] == mail["alias"]:
            address = own["email"].casefold()
    m = record(mail["mail"], "mail", org, address)
    print(f"- Pass: official ticket email {m['id']}, sent {ist(m['sent'])}, received {ist(m['received'])}.")
    stated = re.search(r"Gate (\d+)", m["body"])
    if stated:
        print(f"  It mentions Gate {stated[1]}, but an email's gate is never used.")
    if d:
        for label, key in (("Schedule", "sheet"), ("Boarding staff", "marshal")):
            if d[key]:
                r = record(d[key], "trip", org, mail["trip"], DAY)
                print(f"- {label}: record {r['id']}, revision {r['revision']}, Gate {r['gate']}, posted {ist(r['at'])}.")
            else:
                print(f"- {label}: no eligible confirmation yet, so no gate is given.")
    other = [x for x in store.get("mail", org, address)
             if x["received"] <= now and x["sender"].casefold() != TICKETS]
    if other:
        x = max(other, key=lambda x: (x["received"], x["id"]))
        print(f"REJECTED: email {x['id']} from {x['sender']}, which is not the ticket sender.")
    if a["note"]:
        print(f"NOTE: one eligible note ({a['note']['source']}), text hidden in this demo.")

def load(folder, kind=Store):
    store = kind()
    for table in TABLES:
        for row in read(folder, table):
            store.add(table, row)
    return store

def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--baseline", action="store_true")
    cli.add_argument("--explain", metavar="QUESTION_ID")
    args = cli.parse_args()
    store = load(args.folder, Scan if args.baseline else Store)
    for q in read(args.folder, "questions"):
        if args.explain:
            if q["id"] == args.explain:
                return explain(store, q)
        else:
            print(json.dumps(answer(store, q), allow_nan=False))
    if args.explain:
        sys.exit("Unknown question ID")

if __name__ == "__main__":
    main()
