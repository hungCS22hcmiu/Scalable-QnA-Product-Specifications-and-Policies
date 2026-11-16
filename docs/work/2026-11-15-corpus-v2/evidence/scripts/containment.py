"""Containment check of `v2 ⊇ v1` (plan step 4.3, done condition 3). Prints to stdout; exit 1 on any miss.

Each of `v1`'s 164 files (data/v1/ holds 152 products and the 12 policy documents) is compared by
sha256 with its copy in data/v2/, and data/policies-v1/'s 12 files with theirs, then the
per-department counts of data/v2/ are printed.
Counts and hashes only: no product text is printed.
"""

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
V1, V1_POLICIES, V2 = (
    ROOT / "data" / "v1",
    ROOT / "data" / "policies-v1",
    ROOT / "data" / "v2",
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


v1_files = sorted(V1.glob("*.json"))
n_policy = sum(1 for p in v1_files if p.name.startswith("policy-"))
print(f"v1 files (data/v1): {len(v1_files)} = {len(v1_files) - n_policy} products + {n_policy} policy documents")
equal, bad = 0, []
lines = []
for src in v1_files:
    dst = V2 / src.name
    if not dst.is_file():
        bad.append(f"MISSING {src.name}")
        lines.append(f"MISSING  {src.name}")
        continue
    a, b = sha(src), sha(dst)
    if a == b:
        equal += 1
        lines.append(f"equal    {a}  {src.name}")
    else:
        bad.append(f"DIFFERS {src.name} v1 {a} v2 {b}")
        lines.append(f"DIFFERS  {src.name}  v1 {a}  v2 {b}")
print(f"v1 files equal in data/v2 by sha256: {equal} of {len(v1_files)}")
for b in bad:
    print(b)

products = collections.Counter()
policies = collections.Counter()
v2_names = {p.name for p in V2.glob("*.json")}
for p in sorted(V2.glob("*.json")):
    rec = json.loads(p.read_text(encoding="utf-8"))
    (policies if p.name.startswith("policy-") else products)[rec.get("category")] += 1
v1_products = collections.Counter()
for p in sorted(V1.glob("*.json")):
    if not p.name.startswith("policy-"):
        v1_products[json.loads(p.read_text(encoding="utf-8")).get("category")] += 1
v1_policy_dir = sorted(V1_POLICIES.glob("*.json"))
v1_policy_equal = sum((V2 / p.name).is_file() and sha(p) == sha(V2 / p.name) for p in v1_policy_dir)
print(f"data/policies-v1 files equal in data/v2 by sha256: {v1_policy_equal} of {len(v1_policy_dir)}")
if v1_policy_equal != len(v1_policy_dir):
    bad.append("data/policies-v1 differs from data/v2")

print()
print(
    f"data/v2 files: {len(v2_names)} = {sum(products.values())} products + {sum(policies.values())} policy documents"
)
print(f"{'department':<12} {'v1 products':>11} {'v2 products':>11} {'v2 policies':>11}")
for dep in sorted(products | policies, key=lambda d: (-v1_products.get(d, 0), d)):
    print(
        f"{dep:<12} {v1_products.get(dep, 0):>11} {products.get(dep, 0):>11} {policies.get(dep, 0):>11}"
    )
print(
    f"{'total':<12} {sum(v1_products.values()):>11} {sum(products.values()):>11} {sum(policies.values()):>11}"
)
print(f"departments in v2: {len(products)}")
extra = sorted(v2_names - {p.name for p in v1_files})
print(
    f"files in data/v2 that are not v1's: {len(extra)} ({sum(1 for n in extra if not n.startswith('policy-'))} products, {sum(1 for n in extra if n.startswith('policy-'))} policy documents)"
)
print()
print("per file:")
print("\n".join(lines))
sys.exit(1 if bad else 0)
