"""Independent count of the parse pins of one PQA leaf file (plan step 2.1/2.3).

Written separately from build_pqa.parse_leaf on purpose: the builder's Stop 3 compares its parser
with these numbers, as item 3.1 compared it with the 2026-10-03 probe. Prints one JSON object.
Run as: python3 -I count_pins.py <file>
"""

import json
import sys
from collections import Counter

BULLETS = [f"bullet_point{n}" for n in range(1, 6)]


def text(obj, name):
    v = obj.get(name)
    return v if isinstance(v, str) else ""


def main(path):
    lines = parsed = skipped = 0
    qtype, agg = Counter(), Counter()
    first = {}  # asin -> prose length, from the first parsed record of the asin
    with open(path, "rb") as f:
        for raw in f:
            lines += 1
            if not raw.strip():
                skipped += 1
                continue
            try:
                obj = json.loads(raw)
            except ValueError:
                skipped += 1
                continue
            if not isinstance(obj, dict):
                skipped += 1
                continue
            asin = obj.get("asin")
            if not isinstance(asin, str) or not asin:
                skipped += 1
                continue
            q = obj.get("question_text")
            if not isinstance(q, str) or not q.strip():
                skipped += 1
                continue
            parsed += 1
            qtype[text(obj, "question_type")] += 1
            agg[text(obj, "answer_aggregated")] += 1
            if asin not in first:
                parts = [text(obj, b).strip() for b in BULLETS]
                parts.append(text(obj, "product_description").strip())
                first[asin] = len(" ".join(parts).strip())
    lengths = sorted(first.values())
    out = {
        "lines_read": lines,
        "parsed": parsed,
        "products": len(first),
        "skipped_total": skipped,
        "question_type": dict(sorted(qtype.items())),
        "answer_aggregated": dict(sorted(agg.items())),
        "prose_median_chars": lengths[len(lengths) // 2] if lengths else 0,
    }
    print(json.dumps(out))


main(sys.argv[1])
