"""Item 6.0: M15, decisions changed by provenance (docs/contracts/metrics.md M15), as a script.

    make provenance-join RUNS="<run_id of 3 or 3p> <run_id of 4>" DIGESTS="<digest file> <digest file>"

Joins the records of configuration 3 (or 3') with those of configuration 4 on the query's identity,
`(query_raw, product_id)`. A decision is `(cache, entry_id)`. A decision changed when the two runs' decisions on a
query differ. Rate = queries with a changed decision / queries in both runs, with a Wilson 95 % interval
(`scope_trial.wilson`). Whether a changed decision was right is not counted here: M08 gives each side's false-hit
rate. The output names both arms, because a 3 join 4 with the gate off is provenance alone and one with the gate on
mixes provenance with the support gate (interfaces.md H, "Joins name their arm").

M15 reads the static-cache arm only. Both runs must start from the same pre-populated, write-disabled cache: online,
a refusal causes a different write-back and the two caches drift apart, and the join would compare two different
caches and print a plausible rate. So the script REFUSES, naming the run and the reason:

  - a record whose `cache_writes` is not "off" (an old log with no such key reads as "on") or whose `mutation`
    is not "off";
  - a run whose arms differ from one record to the next, or whose records do not name their arm;
  - side A that is not configuration 3 or 3' (`config_id` 3 with `search_scope` `cache` or `product`), and side B
    that is not configuration 4;
  - an identity seen twice in one run;
  - fewer than two digest files (`make cache-digest`, taken at the start of each run), or digests that differ.

It reads `experiments/results/<run_id>/raw/requests.jsonl` and the digest files, and writes nothing unless `--out`
names a file that does not exist yet.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

from scope_trial import wilson

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(os.environ.get("RESULTS_DIR") or ROOT / "experiments" / "results")

# The keys that name a run's arm. `search_scope` and `cache_writes` exist from item 6.0 (interfaces.md H v0.39): an
# older log has neither, and its records then read as "namespace" and "on".
ARM_KEYS = (
    "config_id",
    "mutation",
    "support_gate",
    "mixed_lane",
    "scope_arm",
    "search_scope",
    "cache_writes",
)
READ_AS_WHEN_ABSENT = {"search_scope": "namespace", "cache_writes": "on"}
SIDE_A_SCOPES = ("cache", "product")  # configuration 3, and 3'


class JoinRefused(RuntimeError):
    """The join did not run, or its inputs cannot be joined. The message names the run and the reason."""


def _label(side: str, records: list[dict]) -> str:
    run_id = records[0].get("run_id") if records else None
    return f"run {run_id!r} (side {side})" if run_id else f"side {side}"


def _arm(side: str, records: list[dict]) -> dict:
    """The run's arm, read from its records. Raises when they disagree or one does not carry a key."""
    who = _label(side, records)
    arm: dict = {}
    for i, rec in enumerate(records):
        for key in ARM_KEYS:
            if key in rec:
                value = rec[key]
            elif key in READ_AS_WHEN_ABSENT:
                value = READ_AS_WHEN_ABSENT[key]
            elif key == "scope_arm":
                value = None  # a log from before item 6.0a: the arm did not exist
            else:
                raise JoinRefused(
                    f"{who} does not name its arm: record {i + 1} has no {key!r}"
                )
            if key in arm and arm[key] != value:
                raise JoinRefused(
                    f"{who} mixes arms: {key!r} is {arm[key]!r} in an earlier record and {value!r} in record {i + 1}"
                )
            arm[key] = value
    return arm


def _identities(side: str, records: list[dict]) -> dict[tuple, tuple]:
    """(query_raw, product_id) -> (cache, entry_id). Refuses an identity seen twice."""
    who = _label(side, records)
    out: dict[tuple, tuple] = {}
    for i, rec in enumerate(records):
        for key in ("query_raw", "cache"):
            if key not in rec:
                raise JoinRefused(f"{who}: record {i + 1} has no {key!r}")
        ident = (rec["query_raw"], rec.get("product_id"))
        if ident in out:
            raise JoinRefused(
                f"{who} has the identity {ident!r} twice (record {i + 1}): the join needs one decision per query"
            )
        out[ident] = (rec["cache"], rec.get("entry_id") or "")
    return out


def arm_name(arm: dict) -> str:
    """The configuration as the thesis names it: 3, 3p (3'), or 4 with its arm."""
    cid, scope = arm["config_id"], arm["search_scope"]
    if cid == 3 and scope == "product":
        return "3p"
    if cid == 4:
        return f"4 (gate {arm['support_gate']}, MIXED {arm['mixed_lane']})"
    return str(cid)


def join(a: list[dict], b: list[dict]) -> dict:
    """M15 for side A (configuration 3 or 3') against side B (configuration 4), over their request records."""
    for side, records in (("A", a), ("B", b)):
        if not records:
            raise JoinRefused(f"side {side} has no records")
        who = _label(side, records)
        for i, rec in enumerate(records):
            writes = rec.get("cache_writes", READ_AS_WHEN_ABSENT["cache_writes"])
            if writes != "off":
                raise JoinRefused(
                    f"{who} is not write-disabled: record {i + 1} has cache_writes {writes!r}. M15 reads the "
                    "static-cache arm only, because an online refusal causes a different write-back and the "
                    "two caches drift apart"
                )
            if rec.get("mutation") != "off":
                raise JoinRefused(
                    f"{who}: record {i + 1} has mutation {rec.get('mutation')!r}; M15 is read at mutation 'off'"
                )

    arm_a, arm_b = _arm("A", a), _arm("B", b)
    if arm_a["config_id"] != 3 or arm_a["search_scope"] not in SIDE_A_SCOPES:
        raise JoinRefused(
            f"{_label('A', a)} is config_id {arm_a['config_id']!r} with search_scope {arm_a['search_scope']!r}; "
            "side A must be configuration 3 (search_scope 'cache') or 3' ('product')"
        )
    if arm_b["config_id"] != 4:
        raise JoinRefused(
            f"{_label('B', b)} is config_id {arm_b['config_id']!r}; side B must be configuration 4"
        )

    da, db = _identities("A", a), _identities("B", b)
    both = sorted(da.keys() & db.keys(), key=repr)
    changed = sum(1 for ident in both if da[ident] != db[ident])
    return {
        "arm_a": {"name": arm_name(arm_a), **arm_a},
        "arm_b": {"name": arm_name(arm_b), **arm_b},
        "queries_a": len(da),
        "queries_b": len(db),
        "queries_in_both": len(both),
        "only_in_a": len(da.keys() - db.keys()),
        "only_in_b": len(db.keys() - da.keys()),
        "changed": changed,
        "changed_rate": changed / len(both) if both else None,
        "wilson_95": wilson(changed, len(both)),
        # What each side decided, so a reader sees at once if a run shed or failed requests.
        "outcomes_a": dict(Counter(v[0] for v in da.values())),
        "outcomes_b": dict(Counter(v[0] for v in db.values())),
    }


def check_digests(paths: list[str]) -> str:
    """The shared cache digest of the two runs' starts. Refuses fewer than two files, or two that differ."""
    if len(paths) < 2:
        raise JoinRefused(
            f"{len(paths)} digest file(s) given; the join needs one per run, taken with `make cache-digest` at "
            "the start of each, so that it can show both runs began on the same cache"
        )
    shas = {}
    for p in paths:
        try:
            shas[p] = json.loads(Path(p).read_text())["sha256"]
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise JoinRefused(f"digest file {p!r} cannot be read as a cache digest: {e!r}") from None
    if len(set(shas.values())) != 1:
        listing = "; ".join(f"{p}: {s[:12]}" for p, s in shas.items())
        raise JoinRefused(
            f"the runs did not start on the same cache: the digests differ ({listing})"
        )
    return next(iter(shas.values()))


def _read_requests(run_id: str, results_dir: Path) -> list[dict]:
    path = Path(results_dir) / run_id / "raw" / "requests.jsonl"
    try:
        text = path.read_text()
    except OSError as e:
        raise JoinRefused(f"run {run_id!r}: cannot read {path}: {e.strerror}") from None
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                raise JoinRefused(f"run {run_id!r}: {path} line {n} is not JSON") from None
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("run_a", help="run_id of configuration 3 or 3'")
    parser.add_argument("run_b", help="run_id of configuration 4")
    parser.add_argument(
        "--digests", nargs="+", default=[], help="the cache digest taken at the start of each run"
    )
    parser.add_argument("--results-dir", default=str(RESULTS_DIR))
    parser.add_argument("--out", help="write the result here; the file must not exist")
    args = parser.parse_args(argv)

    try:
        if args.out and os.path.exists(args.out):
            raise JoinRefused(f"{args.out} already exists; a result is a record and is never overwritten")
        sha = check_digests(args.digests)
        result = join(
            _read_requests(args.run_a, Path(args.results_dir)),
            _read_requests(args.run_b, Path(args.results_dir)),
        )
    except JoinRefused as e:
        print(f"provenance-join REFUSED: {e}", file=sys.stderr)
        return 1
    result["run_a"], result["run_b"], result["cache_digest_at_start"] = args.run_a, args.run_b, sha
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.out:
        with open(args.out, "x", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
