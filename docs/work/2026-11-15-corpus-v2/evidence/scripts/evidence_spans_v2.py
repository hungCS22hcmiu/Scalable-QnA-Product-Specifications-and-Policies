"""Plan step 16.1: which evidence string belongs to which workload qa_id, for v1 or v2.

A copy of `docs/work/2026-10-22-corpus-freeze/tools/evidence_spans.py` (v1's trail is not edited), with
`--dataset v1|v2` (default v1). Paths come from `dataset_profile.profile(version)`. Read-only.

The evidence is in the model layer (gitignored), keyed by the model layer's own keys; the workload is
keyed by qa_id. `build_workload.construct` joins them with fixed id stems, and this follows the same
stems, so a record gets the evidence its row has:

    q-{doc}-{line}-seed           the seed's first label       (an answerable seed)
    q-{doc}-{line}-para-{kind}    the same label: a paraphrase asks the same thing. v1: close, far.
                                  v2 adds R13's far2, far3 for a new department (`para_kinds`).
    q-{doc}-{line}-look           the lookalike row's own evidence
    q-{b}-x-{a}-{line}            the name-swap row's evidence, in the swapped-to product b. v1's R6 and
                                  v2's R12 build the same id from `swap:{ref}:{b}`; only the partner
                                  R12 chose is in the workload, the other candidates are dropped below.
    q-{doc}-{line}-natural        the natural pair's a_ or b_ evidence

These carry no evidence span, by design (v1 and v2): a policy cell (R7, and R10 (v2)'s re-targeted
wordings, which keep their ids), a D query (`-d`, and R13's `-d2`), and an unanswerable seed.

A workload qa_id whose stem matches no pattern above, or whose stem should carry a span and has none, is
counted and printed as unmapped. It is never guessed.

Writes <draft dir>/gate/evidence-spans.json (gitignored: qa_ids and PQA text). Prints counts only.

    python3 docs/work/2026-11-15-corpus-v2/evidence/scripts/evidence_spans_v2.py --dataset v2
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "experiments" / "scripts"))
import build_workload as bw
import corpus_gate
import dataset_profile

# The id stems `construct` builds, each with whether the stem carries a span. First match wins.
STEMS = (
    ("unanswerable seed", re.compile(r"^q-product-.+-\d+-u-seed$"), False),
    (
        "unanswerable paraphrase",
        re.compile(r"^q-product-.+-\d+-u-para-[a-z0-9]+$"),
        False,
    ),
    ("seed", re.compile(r"^q-product-.+-\d+-seed$"), True),
    ("paraphrase", re.compile(r"^q-product-.+-\d+-para-(close|far\d*)$"), True),
    ("lookalike", re.compile(r"^q-product-.+-\d+-look$"), True),
    ("name swap", re.compile(r"^q-product-.+-x-product-.+-\d+$"), True),
    ("natural", re.compile(r"^q-product-.+-\d+-natural$"), True),
    ("D query", re.compile(r"^q-product-.+-d2?$"), False),
    ("policy cell", re.compile(r"^q-policy-"), False),
)


def stem_class(qa_id: str) -> tuple[str | None, bool]:
    """`(class name, carries a span)` for a qa_id, or `(None, False)` when no stem matches."""
    for name, pattern, carries in STEMS:
        if pattern.match(qa_id):
            return name, carries
    return None, False


def evidence_by_qa_id(inputs, layer) -> dict[str, dict]:
    labels = bw.first_labels(layer)
    out: dict[str, dict] = {}

    def put(qa_id: str, doc_id: str, evidence: str) -> None:
        if evidence:
            out[qa_id] = {"doc_id": doc_id, "evidence": evidence}

    for doc_id, refs in bw.seed_refs(inputs, layer).items():
        for ref in refs:
            line, label = inputs.pool[ref], labels[ref]
            stem = f"q-{doc_id}-{line.line_no}"
            if label["answerable"]:
                put(f"{stem}-seed", doc_id, label["evidence"])
                for kind in bw.para_kinds(inputs, doc_id):
                    put(f"{stem}-para-{kind}", doc_id, label["evidence"])
            row = layer.get(f"lookalike:{ref}")
            if row:
                put(f"{stem}-look", doc_id, row["evidence"])

    for row in bw.rows_of(layer, "swap"):
        line = inputs.pool[row["ref"]]
        put(
            f"q-{row['doc_id']}-x-{row['from']}-{line.line_no}",
            row["doc_id"],
            row["evidence"],
        )

    for row in bw.natural_pairs_kept(layer):
        for side in ("a", "b"):
            line = inputs.pool[row[side]]
            put(
                f"q-{row['doc_id']}-{line.line_no}-natural",
                row["doc_id"],
                row[f"{side}_evidence"],
            )
    return out


def stem_table(records: list[dict], kept: dict) -> tuple[dict[str, Counter], int]:
    """Per stem class: records, with a span, without one, and how many of the span-less ones should have
    had it. The second value is the unmapped count: no stem matched, or a span-carrying stem has none."""
    table: dict[str, Counter] = {}
    unmapped = 0
    for r in records:
        name, carries = stem_class(r["qa_id"])
        row = table.setdefault(name or "(no stem matches)", Counter())
        row["records"] += 1
        has = r["qa_id"] in kept
        row["with span" if has else "without span"] += 1
        if name is None or (carries and r["answerable"] and not has):
            row["unmapped"] += 1
            unmapped += 1
    return table, unmapped


def load_inputs_for(prof: dataset_profile.Profile):
    if prof.version == "v2":
        return bw.read_inputs(
            prof.selection, prof.draft_dir, prof.policy_dir, bw.V2Plan()
        )
    return bw.read_inputs(prof.selection, prof.draft_dir, prof.policy_dir)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument(
        "--dataset",
        choices=dataset_profile.DATASETS,
        default=dataset_profile.DEFAULT_DATASET,
    )
    ap.add_argument("--workload", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    prof = dataset_profile.profile(args.dataset)
    workload = args.workload or REPO / "data" / f"{prof.workload_stem}.json"
    out_path = args.out or prof.draft_dir / "gate" / "evidence-spans.json"

    inputs = load_inputs_for(prof)
    layer = bw.load_layer(prof.layer_path)
    found = evidence_by_qa_id(inputs, layer)

    records = json.loads(workload.read_text())
    in_workload = {r["qa_id"]: r for r in records}
    kept = {qa_id: v for qa_id, v in found.items() if qa_id in in_workload}
    corpus_gate.require_git_ignored(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(dict(sorted(kept.items())), indent=0)
    out_path.write_text(body)

    print(f"dataset {args.dataset}; workload records: {len(records)}")
    print(f"evidence strings the model layer gives: {len(found)}")
    print(f"  of those, qa_ids in the workload   : {len(kept)}")
    print(f"  not in the workload (dropped)      : {len(found) - len(kept)}")
    by_kind: Counter = Counter()
    for r in records:
        by_kind[(r["role"], r["probe_kind"] or "-", r["qa_id"] in kept)] += 1
    print("\nworkload records by role and probe kind: with evidence / without")
    for role, kind in sorted({(a, b) for a, b, _ in by_kind}):
        print(
            f"  {role:<10} {kind:<22} {by_kind[(role, kind, True)]:>4} / {by_kind[(role, kind, False)]:>4}"
        )

    table, unmapped = stem_table(records, kept)
    print(
        "\nworkload records by id stem: records / with span / without span / unmapped"
    )
    for name in sorted(table):
        c = table[name]
        print(
            f"  {name:<24} {c['records']:>5} / {c['with span']:>5} / {c['without span']:>5} / {c['unmapped']:>4}"
        )
    print(
        f"\nunmapped qa_ids (no stem matches, or a stem that carries a span has none): {unmapped}"
    )

    shown = out_path.resolve()
    try:
        shown = shown.relative_to(REPO)
    except ValueError:
        pass
    print(f"wrote {shown}; sha256 {hashlib.sha256(body.encode()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
