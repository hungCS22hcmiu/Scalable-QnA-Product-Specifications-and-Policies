"""Probe one candidate department with ADR-011's rule, unchanged (plan step 2.2).

Builds the department's leaves into a scratch directory with build_pqa.build (so Stops 0-3 run on
the pins), then runs select_pqa.generic_tokens and select_pqa.tally, the funnel `make pqa-select`
uses. Prints counts only. Usage: python3 -I probe.py <state.json> <department> <scratch dir>
"""

import json
import sys
from pathlib import Path

SCRIPTS = "/Users/hung/Desktop/Sem1/thesis/experiments/scripts"
sys.path.insert(0, SCRIPTS)

import build_pqa  # noqa: E402
import select_pqa  # noqa: E402

state = json.loads(Path(sys.argv[1]).read_text())
department = sys.argv[2]
work = Path(sys.argv[3])
raw_dir = Path("/Users/hung/Desktop/Sem1/thesis/data/raw/pqa")

specs = tuple(build_pqa.LeafSpec(**e) for e in state if e["department"] == department)
assert specs, f"no leaf of {department} in the state file"
interim = work / "interim"
manifest = work / "manifest.json"
work.mkdir(parents=True, exist_ok=True)

code = build_pqa.build(specs, raw_dir, interim, manifest)
if code != 0:
    print(json.dumps({"department": department, "build_exit": code}))
    sys.exit(code)

generic = select_pqa.generic_tokens(manifest, interim)
tallies = select_pqa.tally(manifest, interim, generic)
out = {"department": department, "leaves": {}}
total = 0
for spec in specs:
    t = tallies[spec.leaf]
    total += len(t.eligible)
    out["leaves"][spec.leaf] = {
        "products_in": t.products_in,
        "removed": {s: t.removed[s] for s in select_pqa.STEPS},
        "eligible": len(t.eligible),
        "capped": t.capped,
        "adr002": t.adr002,
        "dropped": {"dynamic": t.dropped["dynamic"], "carrier": t.dropped["carrier"]},
    }
out["eligible_total"] = total
print(json.dumps(out, indent=2))
