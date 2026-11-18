"""Item 6.1: the metrics of one sweep point (docs/work/2026-11-14-sweep-preregistration/design.md, 3.4).

    make point-metrics RUN_ID=<id> [WORKLOAD=data/workload-v1-validation.json]

A point is one judged run. `point` reads `manifest.yaml`, `raw/requests.jsonl`, `judge/records.jsonl` and
`judge/summary.json` of a run and returns its numbers as one dict. It loads no model, writes nothing under
`experiments/results/`, and every number it prints is `citable: no` unless the run is.

The headline (ADR-032, `metrics.md` M08, `counting-v2`) is form a':

    n    the judged hits (cache TIER1_HIT or TIER2_HIT, verdict CORRECT or INCORRECT)
    E    the judged hits whose entry's MISS was judged CORRECT, or UNPARSED (counted as right)
    k'   the hits in E judged INCORRECT, whatever their R7 layer
    judged a' = k' / n;  corrected a' = noise_floor.corrected_rate(k', |E|, floor) * |E| / n

The entry's MISS is the one the hit's judge record names in `entry_miss_request_id`. It is never found by
`entry_id`, which a later MISS can rewrite, and a Tier-1 hit is charged to the entry it copies. A hit whose
record names no MISS of the run stops `point` (invariant I9 says there is one).

Beside it, always: absolute M08 (judged and corrected, over all judged hits), the layer counts, `UNPARSED`, M20
(the miss-path error rate) and |E|. `UNPARSED` leaves the numerator and the denominator alike.

With a workload file, `point` also returns `slices` (Entry 11 of preregistration.md): the same fields for the
gold SPEC, gold POLICY and gold MIXED slices (from each query's `doc_ids`) and the B-within policy slice. Each
record joins to one workload query by `(query_raw, product_id)`; a record with no match, or with two, stops it.

`paired_b` is cross-check b: against a configuration-1 run, by `qa_id`.

Exit codes: 0 done; 1 an input is missing or a rule refused (`point-metrics FAILED: ...` on stderr).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import label_ablation as la
import noise_floor
import yaml

RESULTS_DIR = Path(la.RESULTS_DIR)
COST_RUN = "2026-11-01T21-17-56_cfg4_judgecost"
DEFAULT_FLOOR = RESULTS_DIR / COST_RUN / "ablation" / "floor.json"
ROOT = Path(__file__).resolve().parents[2]
VALIDATION_WORKLOAD = ROOT / "data" / "workload-v1-validation.json"

HITS = ("TIER1_HIT", "TIER2_HIT")
DECIDED = ("CORRECT", "INCORRECT")
LAYERS = ("retrieval", "generation", "inherited", "reuse", "undecided")
SLICES = ("SPEC", "POLICY", "MIXED", "B-within-policy")
POLICY_PROBES = ("policy-condition", "policy-region", "policy-kind")
SPLIT_FILES = {
    "workload-v1-validation.json": "validation",
    "workload-v1-test.json": "test",
    "workload-v2-validation.json": "validation",
    "workload-v2-test.json": "test",
}
Z = 1.96  # R8: 95 % Wilson, and Newcombe's paired interval


class PointError(RuntimeError):
    """An input is missing or breaks a rule. The message says which."""


# =================================================================================================
# Reading a run
# =================================================================================================
def _read_jsonl(path: Path) -> list[dict]:
    try:
        text = Path(path).read_text()
    except OSError as e:
        raise PointError(f"cannot read {path}: {e.strerror}") from None
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            raise PointError(f"{path} line {n} is not JSON") from None
    return rows


def _read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except OSError as e:
        raise PointError(f"cannot read {path}: {e.strerror}") from None
    except ValueError:
        raise PointError(f"{path} is not JSON") from None


def load_manifest(run_dir: Path) -> dict:
    path = Path(run_dir) / "manifest.yaml"
    try:
        doc = yaml.safe_load(path.read_text())
    except OSError as e:
        raise PointError(f"cannot read {path}: {e.strerror}") from None
    except yaml.YAMLError:
        raise PointError(f"{path} is not YAML") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("arms"), dict):
        raise PointError(f"{path} has no `arms` block")
    return doc


def load_floor(path: Path = DEFAULT_FLOOR) -> dict:
    """The `hits` block of `ablation/floor.json`: the floor `corrected_rate` reads (ADR-026)."""
    block = _read_json(path).get("hits")
    if not isinstance(block, dict) or "false_alarm" not in block or "miss" not in block:
        raise PointError(
            f"{path} has no `hits` block with a false_alarm and a miss rate"
        )
    return block


def split_of(workload_file: str | None) -> str | None:
    """`validation` or `test` by the manifest's workload file name; the bare name when it is neither."""
    if not workload_file:
        return None
    name = Path(workload_file).name
    return SPLIT_FILES.get(name, name)


# =================================================================================================
# One cell's numbers
# =================================================================================================
def _wilson(k: int, n: int, z: float = Z) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return centre - half, centre + half


def _entry_right(hit: dict, judged: dict[str, dict]) -> bool:
    """Whether the entry a hit was served from has an MISS judged CORRECT or UNPARSED (ADR-032). The MISS is
    the one the judge record names. A hit that names none, or one with no verdict, stops the run."""
    miss_id = hit.get("entry_miss_request_id")
    miss = judged.get(miss_id) if miss_id else None
    if miss is None:
        raise PointError(
            f"hit {hit.get('request_id')}: its judge record names no entry MISS in the run "
            "(invariant I9 says there is one)"
        )
    verdict = miss.get("verdict")
    if verdict not in (*DECIDED, "UNPARSED"):
        raise PointError(
            f"hit {hit.get('request_id')}: its entry MISS {miss_id} has verdict {verdict!r}"
        )
    return verdict != "INCORRECT"


def a_prime_block(hits: list[dict], judged: dict[str, dict], floor: dict) -> dict:
    """Form a' over `hits` (judge records of hits). `judged` is every judge record by request_id, so a hit's
    entry MISS may sit outside `hits` (another slice)."""
    decided = [h for h in hits if h.get("verdict") in DECIDED]
    n = len(decided)
    entry = [h for h in decided if _entry_right(h, judged)]
    k_prime = sum(1 for h in entry if h["verdict"] == "INCORRECT")
    within = noise_floor.corrected_rate(k_prime, len(entry), floor)
    corrected, interval = None, None
    if within["corrected"] is not None:
        scale = len(entry) / n
        corrected = round(within["corrected"] * scale, 4)
        interval = [round(x * scale, 4) for x in within["interval"]]
    entry_unparsed = sum(
        1 for h in entry if judged[h["entry_miss_request_id"]]["verdict"] == "UNPARSED"
    )
    return {
        "k_prime": k_prime,
        "E": len(entry),
        "n": n,
        "entry_miss_unparsed": entry_unparsed,
        "judged": la._rate(k_prime, n),
        "within_E": within,
        "corrected": corrected,
        "interval": interval,
        "consistent": within["consistent"],
    }


def m08_block(hits: list[dict], floor: dict) -> dict:
    """Absolute M08 over the judged hits: `k / n`, its correction, and `k` by R7 layer."""
    decided = [h for h in hits if h.get("verdict") in DECIDED]
    wrong = [h for h in decided if h["verdict"] == "INCORRECT"]
    block = noise_floor.corrected_rate(len(wrong), len(decided), floor)
    block["k"] = len(wrong)
    block["n"] = len(decided)
    block["layers"] = {
        name: sum(1 for h in wrong if h.get("layer") == name)
        for name in ("retrieval", "inherited", "reuse", "undecided")
    }
    return block


def summarise(raw: list[dict], judged: dict[str, dict], floor: dict) -> dict:
    """Every number of one cell (a run, or one slice of it) over its `raw` records."""
    rows = [judged[r["request_id"]] for r in raw]
    served = [r for r in raw if r.get("answer_sha256")]
    by_cache = Counter(r.get("cache") for r in raw)
    hit_rows = [row for row in rows if row.get("cache") in HITS]
    miss_rows = [row for row in rows if row.get("cache") == "MISS"]
    miss_decided = [row for row in miss_rows if row.get("verdict") in DECIDED]
    miss_wrong = sum(1 for row in miss_decided if row["verdict"] == "INCORRECT")
    verdicts = Counter(row.get("verdict") or "none" for row in rows)
    layers = Counter(row.get("layer") for row in rows if row.get("layer"))
    hits_total = sum(by_cache[c] for c in HITS)
    return {
        "requests": len(raw),
        "served": len(served),
        "hits": {"total": hits_total, **{c: by_cache[c] for c in HITS}},
        "misses": by_cache["MISS"],
        "other_cache": {c: v for c, v in by_cache.items() if c not in (*HITS, "MISS")},
        "hit_rate": la._rate(hits_total, len(served)),
        "a_prime": a_prime_block(hit_rows, judged, floor),
        "m08": m08_block(hit_rows, floor),
        "m20": la._rate(miss_wrong, len(miss_decided)),
        "verdicts": {
            v: verdicts[v] for v in ("CORRECT", "INCORRECT", "UNPARSED", "none")
        },
        "layers": {name: layers[name] for name in LAYERS},
        "unparsed": {
            "hits": sum(1 for row in hit_rows if row.get("verdict") == "UNPARSED"),
            "misses": sum(1 for row in miss_rows if row.get("verdict") == "UNPARSED"),
        },
    }


# =================================================================================================
# The slices of Entry 11
# =================================================================================================
def kind_of_docs(doc_ids: list[str]) -> str | None:
    """SPEC (every gold document a product), POLICY (every one a policy) or MIXED (both). None for an empty
    list or a document of neither kind."""
    if not doc_ids:
        return None
    kinds = set()
    for doc in doc_ids:
        if doc.startswith("product-"):
            kinds.add("SPEC")
        elif doc.startswith("policy-"):
            kinds.add("POLICY")
        else:
            return None
    return kinds.pop() if len(kinds) == 1 else "MIXED"


def slice_members(raw: list[dict], workload: list[dict]) -> dict[str, list[dict]]:
    """The request records of each slice. Each record joins to exactly one workload query by
    `(query_raw, product_id or "")`; one with no match, with two, or with no slice stops with an error naming
    its request_id. A record is in one of SPEC, POLICY, MIXED, and also in B-within-policy when its query has
    stratum `B-within` and a `policy-` probe kind."""
    index: dict[tuple[str, str], list[dict]] = {}
    for q in workload:
        index.setdefault((q.get("question"), q.get("product_id") or ""), []).append(q)
    out: dict[str, list[dict]] = {name: [] for name in SLICES}
    for r in raw:
        found = index.get((r.get("query_raw"), r.get("product_id") or ""), [])
        if len(found) != 1:
            raise PointError(
                f"request {r.get('request_id')}: {len(found)} workload queries match its "
                "(query_raw, product_id); it must be exactly one"
            )
        query = found[0]
        kind = kind_of_docs(query.get("doc_ids") or [])
        if kind is None:
            raise PointError(
                f"request {r.get('request_id')}: the workload query {query.get('qa_id')} has doc_ids "
                "that give no slice (empty, or neither product- nor policy-)"
            )
        out[kind].append(r)
        if (
            query.get("stratum") == "B-within"
            and query.get("probe_kind") in POLICY_PROBES
        ):
            out["B-within-policy"].append(r)
    return out


# =================================================================================================
# A point
# =================================================================================================
def config_label(arms: dict) -> str:
    """The configuration as `select_point.py` reads it: `"3p"` for configuration 3' (a run with `config_id` 3
    whose records say `search_scope` `product`, item 6.0, ADR-034), else `config_id` as text. Configurations 3
    and 3' are two baselines and are never pooled. A manifest with no `search_scope` (a run from before item
    6.0) is read as it always was. Counting does not change: this is a label."""
    config_id = arms.get("config_id")
    if str(config_id) == "3" and arms.get("search_scope") == "product":
        return "3p"
    return str(config_id)


def point(run_dir: Path, floor: dict, workload: Path | None = None) -> dict:
    """Every number of one run: its arms and tau, the requests, hits by tier, a' and absolute M08 (each with
    its correction), M20, the layers, `UNPARSED`, `rates_reportable` and, with a `workload` file, `slices`.
    `floor` is the `hits` block of `floor.json` (`load_floor`)."""
    run_dir = Path(run_dir)
    manifest = load_manifest(run_dir)
    summary = _read_json(run_dir / "judge" / "summary.json")
    raw = _read_jsonl(run_dir / "raw" / "requests.jsonl")
    records = _read_jsonl(run_dir / "judge" / "records.jsonl")
    judged = {row["request_id"]: row for row in records}
    if len(judged) != len(records):
        raise PointError("judge/records.jsonl repeats a request_id")
    if {r["request_id"] for r in raw} != set(judged):
        raise PointError(
            "raw/requests.jsonl and judge/records.jsonl name different requests"
        )
    arms = manifest["arms"]
    wl = manifest.get("workload") or {}
    out = {
        "run_id": manifest.get("run_id") or run_dir.name,
        "config": config_label(arms),
        "arms": arms,
        "tau": (manifest.get("cache") or {}).get("tau_run"),
        "workload": {
            "file": wl.get("file"),
            "sha256": wl.get("sha256"),
            "split": split_of(wl.get("file")),
        },
        "admissible": (manifest.get("admissibility") or {}).get("admissible") is True,
        "rates_reportable": summary.get("rates_reportable") is True,
        **summarise(raw, judged, floor),
    }
    if workload is not None:
        members = slice_members(raw, _read_json_list(workload))
        out["join"] = {"records": len(raw), "joined": len(raw)}
        out["slices"] = {
            name: summarise(members[name], judged, floor) for name in SLICES
        }
    return out


def _read_json_list(path: Path) -> list[dict]:
    doc = _read_json(path)
    if not isinstance(doc, list):
        raise PointError(f"{path} is not a list of workload queries")
    return doc


# =================================================================================================
# Cross-check b: the paired difference against configuration 1
# =================================================================================================
def newcombe_paired(a: int, b: int, c: int, d: int, z: float = Z) -> dict:
    """Newcombe's method 10 (Stat Med 1998; 17: 2635) for the difference of two paired proportions.

    The 2x2 table is a = both, b = the first only, c = the second only, d = neither. The difference is
    p1 - p2 = (b - c) / N with p1 = (a + b) / N and p2 = (a + c) / N. The limits square-and-add the Wilson
    limits of p1 and p2, with the correlation estimate phi (A = (a+b)(c+d)(a+c)(b+d), B = ad - bc, C = B - N/2
    if B > N/2, 0 if 0 <= B <= N/2, B if B < 0, phi = C / sqrt(A), or 0 when A is 0)."""
    n = a + b + c + d
    if n == 0:
        return {"n": 0, "difference": None, "interval": None}
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = _wilson(a + b, n, z)
    l2, u2 = _wilson(a + c, n, z)
    big_a = (a + b) * (c + d) * (a + c) * (b + d)
    big_b = a * d - b * c
    big_c = big_b - n / 2 if big_b > n / 2 else min(0, big_b)
    phi = big_c / math.sqrt(big_a) if big_a > 0 else 0.0
    delta = p1 - p2
    lower = delta - math.sqrt(
        max(0.0, (p1 - l1) ** 2 + (u2 - p2) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2))
    )
    upper = delta + math.sqrt(
        max(0.0, (u1 - p1) ** 2 + (p2 - l2) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2))
    )
    return {
        "n": n,
        "difference": round(delta, 4),
        "interval": [round(max(-1.0, lower), 4), round(min(1.0, upper), 4)],
        "phi": round(phi, 4),
    }


def paired_b(run_dir: Path, config1_dir: Path) -> dict:
    """Cross-check b (ADR-032): `mean([hit wrong] - [config-1 answer wrong])`, paired by `qa_id`.

    Pairs every judged hit of `run_dir` with the judged answer of the same `qa_id` in the configuration-1 run.
    A hit with no judged configuration-1 answer is counted in `unpaired_hits`, never dropped silently; the
    configuration-1 answers with no hit in the run are counted in `config1_without_hit`. A `qa_id` that
    repeats among the hits or among the configuration-1 answers stops it, and so does a `config1_dir` whose
    manifest is not configuration 1."""
    run_dir, config1_dir = Path(run_dir), Path(config1_dir)
    config1 = load_manifest(config1_dir)["arms"].get("config_id")
    if config1 != 1:
        raise PointError(f"{config1_dir.name} is configuration {config1!r}, not 1")
    run_rows = _read_jsonl(run_dir / "judge" / "records.jsonl")
    c1_rows = _read_jsonl(config1_dir / "judge" / "records.jsonl")
    c1: dict[str, str] = {}
    for row in c1_rows:
        if row.get("verdict") not in DECIDED:
            continue
        if row["qa_id"] in c1:
            raise PointError(f"qa_id {row['qa_id']} repeats in the configuration-1 run")
        c1[row["qa_id"]] = row["verdict"]
    cells = {"a": 0, "b": 0, "c": 0, "d": 0}
    seen: set[str] = set()
    unpaired: list[str] = []
    for row in run_rows:
        if row.get("cache") not in HITS or row.get("verdict") not in DECIDED:
            continue
        qa_id = row["qa_id"]
        if qa_id in seen:
            raise PointError(f"qa_id {qa_id} repeats among the hits of {run_dir.name}")
        seen.add(qa_id)
        if qa_id not in c1:
            unpaired.append(qa_id)
            continue
        hit_wrong, c1_wrong = row["verdict"] == "INCORRECT", c1[qa_id] == "INCORRECT"
        if hit_wrong and c1_wrong:
            cells["a"] += 1  # both wrong
        elif hit_wrong:
            cells["b"] += 1  # the hit wrong only
        elif c1_wrong:
            cells["c"] += 1  # the configuration-1 answer wrong only
        else:
            cells["d"] += 1  # both right
    paired = newcombe_paired(cells["a"], cells["b"], cells["c"], cells["d"])
    return {
        "run_id": run_dir.name,
        "config1_run_id": config1_dir.name,
        "method": "newcombe-10",
        "pairs": paired["n"],
        "mean_difference": paired["difference"],
        "interval": paired["interval"],
        "wrong_both": cells["a"],
        "hit_wrong_only": cells["b"],
        "config1_wrong_only": cells["c"],
        "right_both": cells["d"],
        "discordant": {"hit_wrong_only": cells["b"], "config1_wrong_only": cells["c"]},
        "unpaired_hits": {"count": len(unpaired), "qa_ids": unpaired},
        "config1_without_hit": len(set(c1) - seen),
    }


# =================================================================================================
# The command
# =================================================================================================
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument(
        "--workload", type=Path, default=None, help="also return the slices of Entry 11"
    )
    ap.add_argument(
        "--floor",
        type=Path,
        default=DEFAULT_FLOOR,
        help="the cost run's ablation/floor.json",
    )
    ap.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = ap.parse_args(argv)
    try:
        result = point(
            args.results_dir / args.run_id, load_floor(args.floor), args.workload
        )
    except (PointError, noise_floor.la.AblationRefused) as e:
        print(f"point-metrics FAILED: {e}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
