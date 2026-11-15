"""Item 6.1, review change 1: M22, the reuse oracle (docs/work/2026-11-14-sweep-preregistration/design.md, 3.10).

    make reuse-oracle RUN_ID=<id> WORKLOAD=data/workload-v1-validation.json

A judge-free view of each hit-or-miss decision of one run, read against the workload's labels. It reads
`raw/requests.jsonl` and the workload file. It reads no verdict, loads no model, and writes nothing under
`experiments/results/`. Every number it prints is `citable: no` unless the run is.

The oracle
    Records are sorted by `ts` (parsed, not compared as text), not by file order. A record is served when its
    `cache` is MISS, TIER1_HIT or TIER2_HIT. Each served record joins to exactly one workload query by
    `(query_raw, product_id or "")`; no match, or two, stops it with an error naming the record. The key is
    `(cluster_id, product_id)`. A served record SHOULD HIT when an earlier served record has the same key, and
    should miss otherwise. The same cluster on another product is should-miss. A record that was not served is
    counted beside and never makes a later one should-hit.

The counts, over the run and per `query_lane` and per stratum
    n served; S should-hit; H hits; TP hits that should hit; FM should-hit MISSes, by `refusal_cause` as logged
    (null is its own value, printed as "null"); label false hits = hits that should miss, split into same
    product (the entry was written for another cluster of the same product) and another product. The entry is
    found by R7's rule (`metrics.md`): the MISS record with the same `entry_id`, the leader when coalesced
    followers share it (`judge.entry_misses`). rho = S/n, h = H/n, recall = TP/S, precision = TP/H, each with
    Wilson on its own k and n; a rate with n = 0 is null. The check line is H - S.

The lane of a record is its logged `query_lane` (a record with none is "null"); its stratum is the workload
query's.

Limits: the clusters were built (ADR-013), so the labels are a proxy, and a label false hit can be judged
right. This says nothing about whether an answer is right; that is M08.

Exit codes: 0 done; 1 an input is missing or a rule refused (`reuse-oracle FAILED: ...` on stderr).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import judge
import label_ablation as la
import point_metrics as pm

SERVED = ("MISS", "TIER1_HIT", "TIER2_HIT")
HITS = ("TIER1_HIT", "TIER2_HIT")
SAME_PRODUCT = "same_product_other_cluster"
OTHER_PRODUCT = "other_product"


def _ts(record: dict) -> datetime:
    """The record's `ts` as a time. A missing or unreadable `ts` stops the run, naming the record."""
    try:
        return datetime.fromisoformat(record["ts"])
    except (KeyError, TypeError, ValueError):
        raise pm.PointError(
            f"request {record.get('request_id')}: `ts` is missing or not a time ({record.get('ts')!r})"
        ) from None


def _name(value) -> str:
    """A logged value as a JSON key: null is its own value, printed as "null"."""
    return "null" if value is None else str(value)


def _join(record: dict, index: dict[tuple, list[dict]]) -> dict:
    """The one workload query of a record, by `(query_raw, product_id or "")`; none or two stops."""
    found = index.get((record.get("query_raw"), record.get("product_id") or ""), [])
    if len(found) != 1:
        raise pm.PointError(
            f"request {record.get('request_id')}: {len(found)} workload queries match its "
            "(query_raw, product_id); it must be exactly one"
        )
    return found[0]


def rows_of(raw: list[dict], queries: list[dict]) -> tuple[list[dict], Counter]:
    """One row per served record, in `ts` order, with `should_hit`; and the count of records not served by their
    `cache` value. Sorting is stable, so two records with one `ts` keep their file order."""
    index: dict[tuple, list[dict]] = {}
    for q in queries:
        index.setdefault((q.get("question"), q.get("product_id") or ""), []).append(q)
    ordered = sorted(raw, key=_ts)
    not_served = Counter(
        _name(r.get("cache")) for r in ordered if r.get("cache") not in SERVED
    )
    served = [r for r in ordered if r.get("cache") in SERVED]
    writer = judge.entry_misses(served)
    seen: set[tuple[str, str]] = set()
    rows = []
    for r in served:
        query = _join(r, index)
        key = (query.get("cluster_id"), r.get("product_id") or "")
        should_hit = key in seen
        seen.add(key)
        hit = r["cache"] in HITS
        row = {
            "request_id": r.get("request_id"),
            "lane": _name(r.get("query_lane")),
            "stratum": _name(query.get("stratum")),
            "cache": r["cache"],
            "should_hit": should_hit,
            "hit": hit,
            "cause": _name(r.get("refusal_cause")),
            "false_hit_kind": None,
        }
        if hit and not should_hit:
            made = writer.get(r.get("entry_id"))
            if made is None:
                raise pm.PointError(
                    f"hit {r.get('request_id')}: no MISS in the run wrote its entry {r.get('entry_id')!r} "
                    "(R7; invariant I9 says there is one)"
                )
            same = (made.get("product_id") or "") == (r.get("product_id") or "")
            row["false_hit_kind"] = SAME_PRODUCT if same else OTHER_PRODUCT
        rows.append(row)
    return rows, not_served


def tally(rows: list[dict]) -> dict:
    """The counts, the rates and the check line of one group of rows."""
    n = len(rows)
    should = [r for r in rows if r["should_hit"]]
    hits = [r for r in rows if r["hit"]]
    tp = [r for r in should if r["hit"]]
    false_misses = [r for r in should if not r["hit"]]
    false_hits = [r for r in hits if not r["should_hit"]]
    return {
        "n": n,
        "S": len(should),
        "H": len(hits),
        "TP": len(tp),
        "FM": {
            "total": len(false_misses),
            "by_refusal_cause": dict(
                sorted(Counter(r["cause"] for r in false_misses).items())
            ),
        },
        "label_false_hits": {
            "total": len(false_hits),
            SAME_PRODUCT: sum(
                1 for r in false_hits if r["false_hit_kind"] == SAME_PRODUCT
            ),
            OTHER_PRODUCT: sum(
                1 for r in false_hits if r["false_hit_kind"] == OTHER_PRODUCT
            ),
        },
        "rho": la._rate(len(should), n),
        "h": la._rate(len(hits), n),
        "recall": la._rate(len(tp), len(should)),
        "precision": la._rate(len(tp), len(hits)),
        "H_minus_S": len(hits) - len(should),
    }


def oracle(run_dir: Path, workload: Path) -> dict:
    """M22 for one run: the counts over the run, per `query_lane` and per stratum, and what was not served."""
    run_dir = Path(run_dir)
    raw = pm._read_jsonl(run_dir / "raw" / "requests.jsonl")
    queries = pm._read_json_list(Path(workload))
    rows, not_served = rows_of(raw, queries)
    groups = {"by_lane": "lane", "by_stratum": "stratum"}
    out = {
        "run_id": run_dir.name,
        "workload": str(workload),
        "requests": len(raw),
        "join": {"served": len(rows), "joined": len(rows)},
        "not_served": {
            "count": sum(not_served.values()),
            "by_cache": dict(sorted(not_served.items())),
        },
        "all": tally(rows),
    }
    for name, field in groups.items():
        out[name] = {
            value: tally([r for r in rows if r[field] == value])
            for value in sorted({r[field] for r in rows})
        }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--workload", type=Path, required=True)
    ap.add_argument("--results-dir", type=Path, default=pm.RESULTS_DIR)
    args = ap.parse_args(argv)
    try:
        result = oracle(args.results_dir / args.run_id, args.workload)
    except pm.PointError as e:
        print(f"reuse-oracle FAILED: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
