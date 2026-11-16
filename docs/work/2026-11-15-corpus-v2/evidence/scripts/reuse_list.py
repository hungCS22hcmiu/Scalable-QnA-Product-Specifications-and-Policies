"""Step 7.1: list every reused qa_id with the sha256 of its v1 and v2 answer files.

A row counts as reused under judge_references' rule: the v1 row with the same qa_id has the
same question, product_id and gold_doc_ids. Prints ids and hashes only, no question text.
Usage: python3 reuse_list.py <v1 set dir> <v2 set dir>
"""

import hashlib
import json
import sys
from pathlib import Path


def rows(d):
    return {
        r["qa_id"]: r
        for r in map(json.loads, (Path(d) / "index.jsonl").read_text().splitlines())
    }


def file_sha(d, ref):
    return hashlib.sha256((Path(d) / "answers" / f"{ref}.txt").read_bytes()).hexdigest()


v1d, v2d = sys.argv[1], sys.argv[2]
v1, v2 = rows(v1d), rows(v2d)
keys = ("question", "product_id", "gold_doc_ids")
reused = sorted(
    q for q, r in v2.items() if q in v1 and all(v1[q][k] == r[k] for k in keys)
)
bad = 0
lines = []
for q in reused:
    a = file_sha(v1d, v1[q]["reference_sha256"])
    b = file_sha(v2d, v2[q]["reference_sha256"])
    bad += a != b
    lines.append(f"{q}\t{a}\t{b}\t{'equal' if a == b else 'DIFFERENT'}")
changed_with_v1 = [
    q
    for q, r in v2.items()
    if q not in set(reused) and q in v1 and r["reference_sha256"] == v1[q]["reference_sha256"]
]
print(f"# step 7.1 reuse list: v1 {v1d} ({len(v1)} rows) -> v2 {v2d} ({len(v2)} rows)")
print(f"# reused (same qa_id, question, product_id, gold_doc_ids): {len(reused)}")
print(f"# reused rows whose v1 and v2 answer files differ: {bad}")
# reference_sha256 is sha256 of the answer text, so a changed row the writer wrote again can get
# v1's hash when the new text is the same. It was not copied if the rule count above equals
# version.json's "reused" count, which this check compares.
built = json.loads((Path(v2d) / "version.json").read_text()).get("reused")
print(f"# version.json reused: {built}  (must equal the rule count above)")
print(f"# changed rows written again whose text equals v1's (same content hash): {len(changed_with_v1)}")
for q in sorted(changed_with_v1):
    diff = [k for k in keys if v1[q][k] != v2[q][k]]
    print(f"#   {q}  changed: {','.join(diff)}")
print("# qa_id\tv1_answer_sha256\tv2_answer_sha256\tcompare")
print("\n".join(lines))
sys.exit(1 if bad or built != len(reused) else 0)
