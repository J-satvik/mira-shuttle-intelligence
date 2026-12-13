# Team submission · Will Mira catch her bus?

**Team** Satvik   **Members** Satvik Joshi

## How to reproduce
- Python 3.9+ (tested on 3.12.6), standard library only, no setup, no external model or cost.
- Run (macOS/Linux): `python3 chief.py DATA_DIR > out.jsonl`
- Run (Windows PowerShell): `cmd /c "py chief.py DATA_DIR > out.jsonl"`
- Demo: `py chief.py DATA_DIR --explain QUESTION_ID` (note text is hidden)
- Safety tests: `py -m unittest test_chief`
- Benchmark, both sizes: `py bench.py ..\Mira\data` (use `python3` outside Windows)
- Outputs: `pilot.jsonl` 1113/1113 complete, 20/20. `rollout.jsonl` 11125/11125 complete, 20/20.

## One decision in plain English

**Question:** Mira Sen (10,000 data) asks at 08:53: "I'm at Gate 4. Where should I go?"
(question `xc9e893804644`)

**Answer:** Walk to Gate 7. Route R017 leaves at 09:10.

**Why we are sure:**
- Her login matches exactly one employee: `xf85cdf044208`
- Her latest official boarding pass: `x2ca6055f4c19`
- The transport schedule says Gate 7: `xc415aa839e9f`
- The boarding staff also confirm Gate 7: `x0fe2de0de277`

**What we rejected:** A forwarded chat message saying Gate 2 (`xccde3e249ef5`).
It did not come from the official ticket sender.
Her pass email says Gate 4, but we never take the gate from an email.

**Before and after:** At 08:52 the schedule had changed, but staff had not confirmed it,
so Chief gave no gate (`xad6997011853`). At 08:53 they confirmed, so Chief said Gate 7.
Robin, on route R070, was told to stay at Gate 4 at 09:00 (`x85af90aa8608`).

**Changes and repeats:**
- The same record sent twice changes nothing.
- A forgotten note disappears at once and cannot be brought back by resending the old one.
- Two different records with the same ID are both ignored. This is our own safety rule.

## Performance
Machine: Windows 11 (10.0.26300), Intel64 Family 6 Model 186, 16 CPUs, Python 3.12.6.
Baseline: the same rules with a linear scan for every lookup.

| People | Approach | Total seconds | Peak memory MiB | Time after one update (ms) | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 15.84 | 46 | 13.139 | 20/20 |
| 1,000 | Entry | 0.10 | 40 | 0.021 | 20/20 |
| 10,000 | Baseline | 2359.89 | 290 | 72.937 | 20/20 |
| 10,000 | Entry | 0.98 | 242 | 0.021 | 20/20 |

Total covers loading, answering and writing output (Python start-up excluded). Memory is the peak
of a fresh process. Update time is the median of 5 schedule changes with data already loaded.

**Records read again after a change:** no input file is read again. The new record is added to the
index, and the answer is recomputed from that rider's indexed records.

## Limits and human judgement
Events are applied through `Store.add`; there is no live event feed. Messages are shown, never sent.
The main entry has no bulk 09:05 notification (rush is simulated in the optional practice only).
Sheet and marshal disagreements need the transport desk. Unseen changed cases could still fail.

## Optional practice: all four parts
- Run: `py parts.py people DATA_DIR` (or `memory`, `context`, `rush`); demo: `py demo.py DATA_DIR`
- All checks pass at both sizes: people, memory, context, rush.
- Rush at 10,000: 4,791 full briefs with 24 workers (upper bound 4,793); 3,530 with 20 (bound 3,530).
- Trade-off: open-page users get full briefs first; others get basic once time runs short.
- Decisions: deletions are rechecked on every cache hit; drafts and forwards never authorise a sign;
  duplicate records count once. If inputs doubled, rush would need more workers or later deadlines.