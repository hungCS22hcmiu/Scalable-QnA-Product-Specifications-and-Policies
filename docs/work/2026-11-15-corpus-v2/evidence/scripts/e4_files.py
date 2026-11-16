"""Batch E4, step 14.3: writes E/v1-fields-diff.txt and E/bcross-reach.md from the built v2 workload.

Reads data/workload-v1.json, data/workload-v2.json and the existing query vectors. Loads no model.
Writes counts and ids only: no question, no answer, no record text. The only ids written are the
qa_ids that differ from v1, which are policy-cell ids.

Run: python3 -I docs/work/2026-11-15-corpus-v2/evidence/scripts/e4_files.py
"""

import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "experiments" / "scripts"))
import build_workload as bw
import corpus_gate
import dataset_profile

E = REPO / "docs" / "work" / "2026-11-15-corpus-v2" / "evidence"
FIELDS = (
    "split",
    "question",
    "product_id",
    "doc_ids",
    "cluster_id",
    "stratum",
    "pair_of",
)


def main() -> None:
    prof = dataset_profile.profile("v2")
    v1 = {
        r["qa_id"]: r
        for r in json.loads((REPO / "data" / "workload-v1.json").read_text())
    }
    v2_records = json.loads((REPO / "data" / "workload-v2.json").read_text())
    v2 = {r["qa_id"]: r for r in v2_records}

    # ---- E/v1-fields-diff.txt
    missing = sorted(set(v1) - set(v2))
    differ: dict[str, list[str]] = {}
    per_field = Counter()
    for q, r1 in v1.items():
        r2 = v2.get(q)
        if r2 is None:
            continue
        bad = [f for f in FIELDS if r1[f] != r2[f]]
        for f in bad:
            per_field[f] += 1
        if bad:
            differ[q] = bad
    unit_moved = sum(
        1 for q, r1 in v1.items() if q in v2 and r1["split_unit"] != v2[q]["split_unit"]
    )
    shape = Counter(tuple(v) for v in differ.values())
    lines = [
        "# v1 queries against data/workload-v1.json, field by field (counts and qa_ids only)",
        "",
        f"v1 queries: {len(v1)} · found in v2: {len(v1) - len(missing)} · missing from v2: {len(missing)}",
        f"v2 queries: {len(v2)} · new (not in v1): {len(set(v2) - set(v1))}",
        "",
    ]
    for f in FIELDS:
        lines.append(
            f"{f}: equal {len(v1) - len(missing) - per_field[f]} · differ {per_field[f]}"
        )
    lines += [
        f"split_unit (not a done-condition field): differ {unit_moved}",
        "",
        f"v1 queries that differ in any field: {len(differ)}",
        "by the fields that differ: "
        + (
            ", ".join(f"{'+'.join(k)} x {n}" for k, n in sorted(shape.items()))
            or "none"
        ),
        (
            "all of them R10's department-level laptops wordings (':dept-w' in the id): "
            f"{all(':dept-w' in q for q in differ)}"
        ),
        (
            f"R10's re-targeted queries expected: {2 * bw.TWIN_WORDINGS_DEPT}; "
            f"found {len(differ)}; each gained a product_id: "
            f"{all(v1[q]['product_id'] is None and v2[q]['product_id'] for q in differ)}"
        ),
        "",
        "qa_ids that differ:",
        *[f"  {q}  ({'+'.join(f)})" for q, f in sorted(differ.items())],
    ]
    (E / "v1-fields-diff.txt").write_text("\n".join(lines) + "\n")

    # ---- E/bcross-reach.md
    vectors = json.loads(
        prof.draft_dir.joinpath("workload", "vectors.json").read_text()
    )
    inputs = bw.read_inputs(
        prof.selection, prof.draft_dir, prof.policy_dir, bw.V2Plan()
    )
    corpus_max = bw.bcross_corpus_max(inputs, v2_records)
    probes = {s: {"v1": [], "new": []} for s in bw.SPLITS}
    for r in v2_records:
        if r["stratum"] == "B-cross":
            probes[r["split"]]["v1" if r["qa_id"] in v1 else "new"].append(r)

    def cos(r: dict) -> float:
        return corpus_gate.cosine(
            vectors[r["qa_id"]]["vector"], vectors[r["pair_of"]]["vector"]
        )

    md = [
        "# B-cross reach (item 6.0b, plan step 14.3)",
        "",
        "Counts only. Built by `evidence/scripts/e4_files.py` from `data/workload-v2.json` and the existing",
        "query vectors; no model was loaded. `citable: no`.",
        "",
        (
            "Reach is a B-cross probe whose query cosine with its `pair_of` query is at least "
            f"{corpus_gate.SIM_FLOOR}."
        ),
        "",
        "| split | B-cross | v1 | new | reach v1 | reach new | reach all | floor | corpus max (title cosine) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in bw.SPLITS:
        reach = {
            k: sum(cos(r) >= corpus_gate.SIM_FLOOR for r in v)
            for k, v in probes[s].items()
        }
        n = len(probes[s]["v1"]) + len(probes[s]["new"])
        md.append(
            f"| {s} | {n} | {len(probes[s]['v1'])} | {len(probes[s]['new'])} | {reach['v1']} | "
            f"{reach['new']} | {reach['v1'] + reach['new']} | {bw.BCROSS_REACH_MIN} | {corpus_max[s]} |"
        )
    md += [
        "",
        "Median query cosine with the `pair_of` query, new probes: "
        + ", ".join(
            f"{s} "
            f"{sorted(cos(r) for r in probes[s]['new'])[len(probes[s]['new']) // 2]:.2f}"
            for s in bw.SPLITS
            if probes[s]["new"]
        )
        + ".",
        "",
        (
            "**The corpus maximum** is R12's *Reach* measure: ordered same-leaf product pairs at "
            f"title cosine >= {corpus_gate.SIM_FLOOR} where the first has a kept spec seed, counted "
            "in the second's split (`bcross_corpus_max`)."
        ),
        "",
        (
            "**The query-cosine recount was dropped** (design.md §4, the author's decision of "
            "2026-11-16): it needs an embed run and cannot add a probe. The corpus maximum above is "
            "the title-cosine one, so `floors` asks for min(20, corpus max) probes at reach, and "
            "they fall short of it."
        ),
        "",
        (
            "The shortfall is accepted as measured, not tuned (design.md §4). The split follows the "
            "merge of design.md §4, option (e): each new name-swap probe and its seed are in one "
            "split, so no pair crosses."
        ),
    ]
    (E / "bcross-reach.md").write_text("\n".join(md) + "\n")
    print("\n".join(lines[:16]))
    print("\n".join(md[6:14]))


if __name__ == "__main__":
    main()
