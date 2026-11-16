"""Print one check sheet compactly: each product's record, then its numbered tasks (no skeletons).

Usage: python3 -I cview.py <sheet.md> [first_product_index last_product_index]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sheet import parse  # noqa: E402

products, tasks = parse(Path(sys.argv[1]))
order = list(products)
lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, len(order) - 1)
for n, t in enumerate(tasks, 1):
    t["n"] = n
for i, doc in enumerate(order):
    if not lo <= i <= hi:
        continue
    p = products[doc]
    print(f"\n@{i} {doc} | {p['name']}")
    for f, text in p["fields"]:
        tag = "T" if f == "title" else ("B" if f == "Brand" else ("D" if f == "Description" else f.replace("Feature ", "F")))
        print(f" {tag}: {text}")
    for t in tasks:
        if t["product"] != doc:
            continue
        if t["type"] == "swap":
            print(f"{t['n']} S: {t['query']} || other: {t['other']}")
        else:
            print(f"{t['n']} B: {t['query']}")
