"""Item 6.1: the selection objective of Entry 11 and the H1 verdict of ADR-033, as code
(docs/work/2026-11-14-sweep-preregistration/design.md, 3.3 D and 3.4).

    make select-point RUNS="<run_id> <run_id> ..."

Entry 11 of `docs/preregistration.md` is the text. This file is its code, and Entry 11 holds this file's sha256, so
a different rule cannot be run under the same entry. Its functions read the dicts `point_metrics.point`
returns and are pure: no file, no model. Only `main` reads files.

Eligible       the manifest is admissible, the workload is validation, the RUN_ID does not end in `-explore`,
               and `rates_reportable` is true (`eligible`).
Holds delta    the rate a rule reads is at most delta. That rate is the corrected a' (ADR-032), or the judged a'
               when the correction is `consistent: false`. A point with no judged hits has no rate and does
               not hold delta. So does a point whose correction has no base (no hit has a right entry).
Per config     the eligible point that holds delta with the most hits. A tie goes to the higher tau, then to
               the lower rate. When none holds delta the status is "none holds δ": the frontier is reported
               and the test point is the one with the lowest rate (a tie goes to more hits). Configuration 4
               chooses only among the arms the H1 verdict allows. The same rule runs at 0.035 as a second row.
H1 verdict     `adopt`, `keep` or `open` (ADR-033), read on the judged a' and the judged absolute M08.
vs 3'          the gold POLICY slice of 4 against that of 3' (`vs_3prime`, ADR-034 and Entry 11).

Where Entry 11 is silent, the code takes the plainer or the safer reading, and says so in the docstring of the
function: a tie that is still a tie falls to the run_id; a hit rate or rate that does not exist counts as "not
within" and "not lower".
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import noise_floor
import point_metrics as pm

DELTA = 0.05
SECOND_ROW_DELTA = 0.035
H1_HITS_FACTOR = 1.5  # adopt: gate off has at least this many times the hits of gate on, at every tau
H1_WITHIN = 0.05  # adopt: gate off's judged rate is not higher than gate on's by more than this
H1_LOWER = 0.10  # keep: gate on's judged rate is lower by more than this

ARM_OFF_OFF = ("off", "off")  # (support_gate, mixed_lane)
ARM_ON_OFF = ("on", "off")
ARM_ON_ON = ("on", "on")
ARMS_BY_VERDICT = {
    "adopt": {ARM_OFF_OFF},
    "keep": {ARM_ON_OFF, ARM_ON_ON},
    "open": {ARM_OFF_OFF, ARM_ON_OFF, ARM_ON_ON},
}
HOLDS = "holds δ"
NONE_HOLDS = "none holds δ"
NO_POINT = "no eligible point"


def arm_of(p: dict) -> tuple[str | None, str | None]:
    """`(support_gate, mixed_lane)` of a point, as its manifest names them."""
    arms = p.get("arms") or {}
    return arms.get("support_gate"), arms.get("mixed_lane")


def eligible(p: dict) -> str | None:
    """Why a point may not enter the selection, or None when it may. Checked in this order: the manifest is
    not admissible; the workload is not the validation split; the RUN_ID ends in `-explore`; the judge's
    `rates_reportable` is not true."""
    if p.get("admissible") is not True:
        return "the manifest is not admissible"
    split = (p.get("workload") or {}).get("split")
    if split != "validation":
        return f"the workload is {split!r}, not validation"
    if str(p.get("run_id", "")).endswith("-explore"):
        return "the RUN_ID ends in -explore (an exploratory run)"
    if p.get("rates_reportable") is not True:
        return "judge/summary.json has rates_reportable false"
    return None


def rate_read(block: dict) -> float | None:
    """The rate a rule reads from an a' block of `point_metrics`: the corrected a', or the judged a' when the
    correction is `consistent: false`. None when the block has no judged hit, or when the correction has no
    base (`|E|` is 0), so no rate."""
    if not block.get("n"):
        return None
    if block.get("consistent") is False:
        return block["judged"]["rate"]
    return block.get("corrected")


def holds(block: dict, delta: float = DELTA) -> bool:
    """Whether an a' block holds delta (ADR-026's "holds": a rate of at most delta)."""
    rate = rate_read(block)
    return rate is not None and rate <= delta


def _tau_key(p: dict) -> float:
    tau = p.get("tau")
    return float("-inf") if tau is None else float(tau)


def _row(p: dict, delta: float) -> dict:
    block = p["a_prime"]
    return {
        "run_id": p.get("run_id"),
        "config": p.get("config"),
        "arm": list(arm_of(p)),
        "tau": p.get("tau"),
        "hits": p["hits"]["total"],
        "rate": rate_read(block),
        "judged_rate": block["judged"]["rate"],
        "consistent": block.get("consistent"),
        "m08_judged": p["m08"]["judged"]["rate"],
        "holds": holds(block, delta),
    }


def _choose(points: list[dict], delta: float) -> dict:
    """One configuration's choice over its eligible points (Entry 11, "per configuration")."""
    frontier = [
        _row(p, delta) for p in sorted(points, key=lambda p: (_tau_key(p), *map(str, arm_of(p)), str(p.get("run_id"))))
    ]
    if not points:
        return {
            "status": NO_POINT,
            "chosen": None,
            "test_point": None,
            "frontier": frontier,
        }
    holding = [p for p in points if holds(p["a_prime"], delta)]
    if holding:
        # most hits, then higher tau, then lower rate; a tie left over falls to the run_id
        best = min(
            holding,
            key=lambda p: (
                -p["hits"]["total"],
                -_tau_key(p),
                rate_read(p["a_prime"]),
                str(p.get("run_id")),
            ),
        )
        row = _row(best, delta)
        return {"status": HOLDS, "chosen": row, "test_point": row, "frontier": frontier}
    with_rate = [p for p in points if rate_read(p["a_prime"]) is not None]
    test = None
    if with_rate:
        # lowest rate, then more hits; a tie left over goes to the higher tau, then the run_id
        best = min(
            with_rate,
            key=lambda p: (
                rate_read(p["a_prime"]),
                -p["hits"]["total"],
                -_tau_key(p),
                str(p.get("run_id")),
            ),
        )
        test = _row(best, delta)
    return {
        "status": NONE_HOLDS,
        "chosen": None,
        "test_point": test,
        "frontier": frontier,
    }


def _by_config(points: list[dict], configs: list[str], delta: float) -> dict:
    return {
        c: _choose([p for p in points if p.get("config") == c], delta) for c in configs
    }


def select(
    points: list[dict], delta: float = DELTA, allowed_arms: set | None = None
) -> dict:
    """The objective of Entry 11 over `points` (dicts of `point_metrics.point`). Pure.

    `allowed_arms` is a set of `(support_gate, mixed_lane)` pairs and limits configuration 4 only (the arms
    the H1 verdict allows, `ARMS_BY_VERDICT`); `None` allows every arm. A refused point is listed in
    `refused` with its reason and is in no frontier. The result holds `configs` (by configuration: `status`,
    `chosen`, `test_point`, `frontier`) at `delta`, and `second_row` with the same at 0.035 (the 3.5 % row).
    """
    refused, usable = [], []
    for p in points:
        why = eligible(p)
        if (
            why is None
            and allowed_arms is not None
            and p.get("config") == "4"
            and arm_of(p) not in allowed_arms
        ):
            why = "the arm is not allowed by the H1 verdict"
        if why is None:
            usable.append(p)
        else:
            refused.append(
                {"run_id": p.get("run_id"), "config": p.get("config"), "reason": why}
            )
    configs = sorted({str(p.get("config")) for p in points})
    return {
        "delta": delta,
        "configs": _by_config(usable, configs, delta),
        "second_row": {
            "delta": SECOND_ROW_DELTA,
            "configs": _by_config(usable, configs, SECOND_ROW_DELTA),
        },
        "refused": refused,
    }


# =================================================================================================
# H1 (ADR-033)
# =================================================================================================
def _by_tau(points: list[dict], arm: tuple[str, str]) -> dict[float, dict]:
    out: dict[float, dict] = {}
    for p in points:
        if arm_of(p) != arm:
            continue
        if p["tau"] in out:
            raise ValueError(
                f"two points for arm {arm} at tau {p['tau']}: one run per cell"
            )
        out[p["tau"]] = p
    return out


def _gaps(
    off: dict[float, dict], on: dict[float, dict], taus: list[float], metric: str
) -> list:
    """Per tau, gate off's judged rate minus gate on's on `metric` (`a_prime` or `m08`), or None when
    either has no judged hit."""
    out = []
    for tau in taus:
        r_off = off[tau][metric]["judged"]["rate"]
        r_on = on[tau][metric]["judged"]["rate"]
        # rounded, so that a gap of exactly 5 or 10 points is not pushed over by float noise (0.55 - 0.50)
        out.append(None if r_off is None or r_on is None else round(r_off - r_on, 6))
    return out


def _majority(count: int, taus: int) -> bool:
    return 2 * count > taus


def h1_verdict(points: list[dict]) -> str:
    """ADR-033's verdict: `adopt`, `keep` or `open`.

    It compares (gate off, MIXED off) with (gate on, MIXED off) of configuration 4 at each tau where both
    have an eligible point, on the judged a' and the judged absolute M08.
    - Each metric is "adopt-level" when, at a majority of tau values (more than half), gate off's rate is not
      higher than gate on's by more than 5 points; and "keep-level" when, at a majority, gate on's rate is
      lower by more than 10 points. A tau where a rate does not exist counts as neither.
    - `adopt`: gate off has at least 1.5x the hits at every tau, and both metrics are adopt-level.
    - `keep`: either metric is keep-level, and the other is not adopt-level.
    - `open`: everything else, including no common tau, and one metric adopt-level while the other is
      keep-level (the metrics disagree).
    """
    usable = [p for p in points if p.get("config") == "4" and eligible(p) is None]
    off, on = _by_tau(usable, ARM_OFF_OFF), _by_tau(usable, ARM_ON_OFF)
    taus = sorted(set(off) & set(on))
    if not taus:
        return "open"
    hits_ok = all(
        off[t]["hits"]["total"] >= H1_HITS_FACTOR * on[t]["hits"]["total"] for t in taus
    )
    level = {}
    for metric in ("a_prime", "m08"):
        gaps = _gaps(off, on, taus, metric)
        within = sum(1 for g in gaps if g is not None and g <= H1_WITHIN)
        # gap = gate off minus gate on, so "gate on is lower by more than 10 points" is gap > H1_LOWER
        lower = sum(1 for g in gaps if g is not None and g > H1_LOWER)
        level[metric] = (
            "adopt"
            if _majority(within, len(taus))
            else "keep"
            if _majority(lower, len(taus))
            else "between"
        )
    levels = set(level.values())
    if levels == {"adopt"} and hits_ok:
        return "adopt"
    if levels == {"adopt", "keep"}:
        return "open"
    if "keep" in levels:
        return "keep"
    return "open"


# =================================================================================================
# 4 against 3' by slice (ADR-034, Entry 11)
# =================================================================================================
def vs_3prime(slice4: dict, slice3p: dict, delta: float = DELTA) -> str:
    """The gold POLICY slice of configuration 4 against that of 3' (dicts of `point_metrics`' `slices`):
    `beats` when both hold delta and 4's hit-rate interval lies wholly above 3''s; `holds where 3′ cannot`
    when only 4 holds delta; else `null`. A slice holds delta by the rule of a point (`holds`)."""
    holds4, holds3p = holds(slice4["a_prime"], delta), holds(slice3p["a_prime"], delta)
    if holds4 and holds3p:
        low4 = (slice4["hit_rate"]["wilson95"] or [None])[0]
        high3p = (slice3p["hit_rate"]["wilson95"] or [None, None])[1]
        if low4 is not None and high3p is not None and low4 > high3p:
            return "beats"
        return "null"
    if holds4:
        return "holds where 3′ cannot"
    return "null"


# =================================================================================================
# The command
# =================================================================================================
def _fmt(x: float | None) -> str:
    return "none" if x is None else f"{x:.4f}"


def _print_row(label: str, result: dict, log) -> None:
    log(f"{label} (δ {result['delta']}):")
    for config, c in result["configs"].items():
        log(f"  configuration {config}: {c['status']}")
        for key in ("chosen", "test_point"):
            row = c[key]
            if row and not (key == "test_point" and c["status"] == HOLDS):
                log(
                    f"    {key.replace('_', ' ')}: {row['run_id']}  arm {tuple(row['arm'])}  "
                    f"tau {row['tau']}  hits {row['hits']}  rate {_fmt(row['rate'])}"
                )
        log("    frontier (tau, arm, hits, rate read, judged a', judged M08, holds):")
        for row in c["frontier"]:
            log(
                f"      {row['tau']}  {tuple(row['arm'])}  {row['hits']}  {_fmt(row['rate'])}  "
                f"{_fmt(row['judged_rate'])}  {_fmt(row['m08_judged'])}  {row['holds']}  {row['run_id']}"
            )


def main(argv: list[str] | None = None, log=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("runs", nargs="+", metavar="RUN_ID")
    ap.add_argument("--floor", type=Path, default=pm.DEFAULT_FLOOR)
    ap.add_argument("--workload", type=Path, default=pm.VALIDATION_WORKLOAD)
    ap.add_argument("--results-dir", type=Path, default=pm.RESULTS_DIR)
    args = ap.parse_args(argv)
    try:
        floor = pm.load_floor(args.floor)
        points = [
            pm.point(args.results_dir / r, floor, args.workload) for r in args.runs
        ]
    except (pm.PointError, noise_floor.la.AblationRefused) as e:
        print(f"select-point FAILED: {e}", file=sys.stderr)
        return 1
    try:
        verdict = h1_verdict(points)
    except ValueError as e:
        print(f"select-point FAILED: {e}", file=sys.stderr)
        return 1
    result = select(points, allowed_arms=ARMS_BY_VERDICT[verdict])
    log(f"H1 verdict: {verdict}  (arms allowed: {sorted(ARMS_BY_VERDICT[verdict])})")
    _print_row("objective", result, log)
    _print_row("second row", result["second_row"], log)
    for r in result["refused"]:
        log(f"refused: {r['run_id']} (configuration {r['config']}): {r['reason']}")
    by_id = {p["run_id"]: p for p in points}
    chosen = {
        c: by_id[v["test_point"]["run_id"]]
        for c, v in result["configs"].items()
        if v["test_point"] is not None
    }
    if "4" in chosen and "3p" in chosen:
        s4, s3p = chosen["4"]["slices"], chosen["3p"]["slices"]
        log(
            f"slice reading, gold POLICY, 4 against 3': {vs_3prime(s4['POLICY'], s3p['POLICY'])}"
        )
        for name in ("B-within-policy", "SPEC", "MIXED"):
            log(
                f"  {name}: requests 4 {s4[name]['requests']}, 3' {s3p[name]['requests']} (printed, not read)"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
