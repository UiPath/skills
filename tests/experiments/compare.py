#!/usr/bin/env python3
"""TEST ONLY, not for main: scores a comparison as PROTOCOL.md says. Usage: compare.py <base> <candidate> <job log>..."""

import json
import random
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

base, cand, *logs = sys.argv[1:]
NAMES = (Path(__file__).parent / "test-set-1.txt").read_text().split()
STARTUP, BUILD, TRIES, NONE = 1.75, 1.9, 6, float("inf")
tries = defaultdict(list)
for log in logs:
    for line in re.findall(r"Z FLAME (\{.*)", Path(log).read_text(errors="replace")):
        x = json.loads(line)
        built = [r for r in x["rows"] if r[0] == "model.mjs" and r[3] == "success"]
        first = built[0][1] / 1e3 - STARTUP + BUILD if built else NONE
        last = built[-1][1] / 1e3 - STARTUP + BUILD - sum(r[2] / 1e3 - BUILD for r in built[:-1]) if built else NONE
        raw = (built[-1][1] + built[-1][2]) / 1e3 if built else NONE
        tries[x["arm"], x["task"].rsplit("-", 1)[1]].append((x["status"], first, last, raw, x["zero"]))
for v in tries.values():
    v.sort(key=lambda t: t[-1])
wrong = [f"{a} {n}: {len(tries[a, n])} tries" for a in (base, cand) for n in NAMES if len(tries[a, n]) != TRIES]
died = [f"{a} {n} try {i + 1}" for (a, n), v in sorted(tries.items()) for i, t in enumerate(v) if t[0] in ("ERROR", "BUILD_FAILED", "OTHER")]
print("not complete:", wrong or "nothing", "| died:", died or "nothing")
if wrong or died:
    sys.exit("repeat these for both versions before reading any score")

right = {(a, n): sum(t[0] == "SUCCESS" for t in tries[a, n]) / TRIES for a in (base, cand) for n in NAMES}
rng, diffs, mids = random.Random(53), [], {base: [], cand: []}
for _ in range(10_000):
    draw = rng.choices(NAMES, k=len(NAMES))
    diffs.append(statistics.mean(right[cand, n] - right[base, n] for n in draw))
    for a in mids:
        mids[a].append(statistics.median(t[2] for n in draw for t in tries[a, n]))
at = lambda values, share: sorted(values)[int(share * len(values))]
for a in (base, cand):
    every = [t for n in NAMES for t in tries[a, n]]
    print(f"{a}: right {sum(t[0] == 'SUCCESS' for t in every)} of {len(every)} ({100 * statistics.mean(right[a, n] for n in NAMES):.1f}%)"
          f" | median to the finished model {statistics.median(t[2] for t in every):.1f} s, 95% bound {at(mids[a], .95):.1f} s, under 10 s: {sum(t[2] < 10 for t in every)}"
          f" | to the first model {statistics.median(t[1] for t in every):.1f} s | on GitHub {statistics.median(t[3] for t in every):.1f} s")
low, high, middle = at(diffs, .05), at(diffs, .95), statistics.mean(right[cand, n] - right[base, n] for n in NAMES)
print(f"accuracy, {cand} minus {base}: {100 * middle:+.1f} points, 90% interval {100 * low:+.1f} to {100 * high:+.1f}")
fast = statistics.median(t[2] for n in NAMES for t in tries[cand, n]) < 10 and at(mids[cand], .95) < 10
print("speed:", "pass" if fast else "fail", "| accuracy:", "pass" if low > -.05 else "fail")
