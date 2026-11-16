"""Step 6.4: compare the two v2 gate reports field by field. Counts, digests and ids only; no PQA text."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
run1, run2 = root / "run1", root / "run2"
a = json.loads((run1 / "report.json").read_text())
b = json.loads((run2 / "report.json").read_text())


def diff(x, y, path=""):
    out = []
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y)):
            if k not in x or k not in y:
                out.append((f"{path}/{k}", "<missing>" if k not in x else "present", "<missing>" if k not in y else "present"))
            else:
                out += diff(x[k], y[k], f"{path}/{k}")
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y):
            out.append((path, f"len {len(x)}", f"len {len(y)}"))
        else:
            for i, (p, q) in enumerate(zip(x, y)):
                out += diff(p, q, f"{path}[{i}]")
    elif x != y:
        out.append((path, repr(x)[:80], repr(y)[:80]))
    return out


sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
print("# v2 gate, run 1 against run 2 (plan step 6.4). Counts and digests only.")
print()
print("## Whole reports, every field compared")
d = diff(a, b)
print(f"fields that differ: {len(d)}")
for p, x, y in d:
    print(f"  {p}: run1 {x} | run2 {y}")
print()
print("## Counts and digests")
rows = [
    ("dataset", a["dataset"], b["dataset"]),
    ("workload", a["workload"], b["workload"]),
    ("passed", a["passed"], b["passed"]),
    ("snapshot_digest", a["snapshot_digest"], b["snapshot_digest"]),
    ("files (count)", len(a["files"]), len(b["files"])),
    ("files (list equal)", a["files"] == b["files"], True),
    ("chunk_count", a["chunk_count"], b["chunk_count"]),
    ("chunk_digest", a["chunk_digest"], b["chunk_digest"]),
    ("stored_vector_digest", a["stored_vector_digest"], b["stored_vector_digest"]),
    ("embedding.digest", a["embedding"]["digest"], b["embedding"]["digest"]),
    ("embedding.ollama_version", a["embedding"]["ollama_version"], b["embedding"]["ollama_version"]),
    ("git.commit", a["git"]["commit"], b["git"]["commit"]),
    ("git.tree_clean", a["git"]["tree_clean"], b["git"]["tree_clean"]),
    ("query vectors differing from file", a["query_vectors_vs_file"]["differing"], b["query_vectors_vs_file"]["differing"]),
    ("pressure readings not green", sum(1 for r in a["memory_pressure"]["readings"] if r != 1), sum(1 for r in b["memory_pressure"]["readings"] if r != 1)),
    ("pressure readings (count)", len(a["memory_pressure"]["readings"]), len(b["memory_pressure"]["readings"])),
    ("stage2_seconds (not a count; differs by nature)", a["stage2_seconds"], b["stage2_seconds"]),
]
for name, x, y in rows:
    print(f"  {name}: run1 {x} | run2 {y} | {'equal' if x == y else 'DIFFERENT'}")
print()
print("## Retrieval exports (sha256)")
for f in ("retrieval-validation.json", "retrieval-test.json"):
    x, y = sha(run1 / f), sha(run2 / f)
    print(f"  {f}: run1 {x} | run2 {y} | {'equal' if x == y else 'DIFFERENT'}")
print()
print("## Criteria (run 1 | run 2)")
for c1, c2 in zip(a["criteria"], b["criteria"]):
    print(f"  {'PASS' if c1['passed'] else 'FAIL'} | {'PASS' if c2['passed'] else 'FAIL'} | {c1['name'].strip()}: {c1['summary'] if c1['summary'] == c2['summary'] else 'SUMMARIES DIFFER'}")
print()
print("## Statistics that carry counts (run 1 equals run 2 unless listed above)")
s = a["statistics"]
for k in ("g1_pairs_within_split", "g1_pairs_across_splits", "b_within", "b_cross", "b_unlabelled", "strata", "trap_fraction", "run_files", "g5_split_families"):
    print(f"  {k}: {json.dumps(s[k])}")
