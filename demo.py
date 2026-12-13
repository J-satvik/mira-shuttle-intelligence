"""python3 demo.py PRACTICE_DATA_DIR : the R017 story across all four parts."""
import sys
import parts

d = sys.argv[1]
ask = parts.people(d)
q = dict(q="demo", org="TW", caller="", name="Priya Rao", route="R017", role=None)
print("01 Who should Dev contact?")
print("   'Priya Rao' on R017:", ask(q)["action"], "-> which role do you mean?")
print("   'the marshal':", ask(dict(q, role="marshal")))

mira = ask(dict(q, name="Mira Sen"))["user"]
recall = parts.memory(d)
m = dict(q="demo", org="TW", route="R017", viewer=mira, at="08:43", as_of=None)
print("02 What should Chief remember?")
for at, as_of in (("08:43", None), ("08:58", "08:43")):
    r = recall(dict(m, at=at, as_of=as_of))
    print(f"   asked {at}: Gate {r['gate']}, note: {'shown to owner (hidden here)' if r['note'] else None}")

r = parts.context(d)(dict(q="demo", org="TW", route="R017", day="2026-12-14", budget=800, viewer=mira))
print("03 Can Dev print the sign?")
print(f"   {r['action']} Gate {r['gate']}; evidence {r['citations']}")

log = parts.rush(d)
jobs = {j["user"]: j for j in parts.read(d, "jobs")}
print("04 Can everyone get the update?")
print(f"   {len(jobs)} people, {len(log)} attempts, last attempt starts at {max(a['start_ms'] for a in log)} ms")
job = jobs.get(mira)
if job:
    gate = f"Gate {job['gate']}, departs 09:10" if job["gate"] else "We're still checking your gate. Please ask the transport desk."
    print(f"   Mira's brief: {job['route']}: {gate}")
