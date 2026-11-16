"""Step 7.4: how many validation clusters retrieve each edited chunk of the update set.

Reads a probe file (`update_set.py probe` output, qa_id -> chunk_ids), the workload file it was
probed with (qa_id -> cluster_id), and the update set (edit_id -> chunk_id). Prints ids and counts
only, no text. Exit 1 if any edited chunk is retrieved by fewer than --min clusters.
Usage: python3 update_set_clusters.py --probe P --workload W --set S [--min 5]
"""

import argparse
import json
from collections import defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("--probe", required=True)
ap.add_argument("--workload", required=True)
ap.add_argument("--set", required=True, dest="set_path")
ap.add_argument("--min", type=int, default=5)
a = ap.parse_args()

probe = json.load(open(a.probe))
cluster = {r["qa_id"]: r["cluster_id"] for r in json.load(open(a.workload))}
edits = json.load(open(a.set_path))
missing = [q for q in probe if q not in cluster]
clusters, queries = defaultdict(set), defaultdict(int)
for q, chunks in probe.items():
    for c in set(chunks):
        queries[c] += 1
        if q in cluster:
            clusters[c].add(cluster[q])

print(f"# probe {a.probe}: {len(probe)} queries; workload {a.workload}: {len(cluster)} queries")
print(f"# probe queries not in the workload: {len(missing)}")
print(f"# update set {a.set_path}: {len(edits)} edits; floor: {a.min} clusters")
print("# edit_id\tchunk_id\tchange_type\tclusters\tqueries\tresult")
short = 0
for e in sorted(edits, key=lambda r: r["edit_id"]):
    n = len(clusters[e["chunk_id"]])
    ok = n >= a.min
    short += not ok
    print(f"{e['edit_id']}\t{e['chunk_id']}\t{e['change_type']}\t{n}\t{queries[e['chunk_id']]}\t{'ok' if ok else 'SHORT'}")
print(f"# edited chunks below {a.min} clusters: {short}")
raise SystemExit(1 if short or missing else 0)
