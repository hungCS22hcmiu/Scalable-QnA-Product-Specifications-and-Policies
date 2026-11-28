"""Item 6.2: the test plan and the reading of Headline B (docs/work/2026-11-18-config-sweep/design.md).

    make test-plan      # the choice of the validation sweep, written to experiments/sweep/cells-v2-test.json
    make headline-b     # Entry 11's reading of Headline B on the test runs

It imports `select_point` and `point_metrics` and copies no rule from them, so the choice and the reading are
the pinned code's (Entry 11, Entry 20). `plan` runs `select_point.h1_verdict` and `select_point.select` over the
52 validation runs and takes each configuration's `test_point` at delta 0.05 and at the 3.5 % row, so no one types
a tau by hand. `read` recomputes that plan from the validation runs and refuses when the committed
`cells-v2-test.json` differs (done condition 9), or when a test run is not the one the plan names.

Exit codes: 0 done; 1 a rule refused (the message says which).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

import noise_floor
import point_metrics as pm
import run_manifest as rm
import select_point as sp
import sweep

DELTA = sp.DELTA
SECOND = sp.SECOND_ROW_DELTA
ROLE_DELTA, ROLE_SECOND, ROLE_BASELINE = "delta-0.05", "row-0.035", "baseline"
CHOSEN_CONFIGS = ("3", "3p", "4")
BASELINE_CONFIGS = ("1", "2")
# The two readings Entry 11 does not name (design.md section 3); the test-plan entry says both are nulls.
NULL_3_ABOVE_4 = "3 above 4"
NULL_3_HOLDS = "3 holds δ where 4 cannot"
TEST_CAPACITY = 344
ROOT = sweep.ROOT


class HeadlineError(RuntimeError):
    """A rule refused the plan or the reading. The message says which."""


# =================================================================================================
# The plan
# =================================================================================================
def _cell_of(point: dict, roles: list[str]) -> dict:
    arms = point.get("arms") or {}
    gate, mixed = arms.get("support_gate"), arms.get("mixed_lane")
    config, tau = point["config"], point.get("tau")
    if config in BASELINE_CONFIGS:
        tau = None
    return {
        "cell": sweep.cell_id(config, gate, mixed, tau),
        "config": config,
        "support_gate": gate,
        "mixed_lane": mixed,
        "tau": tau,
        "roles": sorted(roles),
        "validation_run_id": point["run_id"],
    }


def plan(validation_points: list[dict]) -> list[dict]:
    """The test cells, from the validation points. Pure.

    The H1 verdict decides which arms of configuration 4 may be chosen. For configurations 3, 3' and 4, the
    `test_point` of the delta-0.05 row and of the 3.5 % row; a point that both rows choose is one cell with two
    roles. Configurations 1 and 2 are added as they are (their one eligible run each). Each cell carries the
    `validation_run_id` it came from. The cells are in the order of configuration (1, 2, 3, 3', 4), then tau."""
    verdict = sp.h1_verdict(validation_points)
    result = sp.select(validation_points, allowed_arms=sp.ARMS_BY_VERDICT[verdict])
    by_id = {p["run_id"]: p for p in validation_points}
    rows = (
        (ROLE_DELTA, result["configs"]),
        (ROLE_SECOND, result["second_row"]["configs"]),
    )
    chosen: dict[str, tuple[dict, list[str]]] = {}
    for role, configs in rows:
        for config in CHOSEN_CONFIGS:
            entry = configs.get(config)
            if entry is None or entry["test_point"] is None:
                continue
            run_id = entry["test_point"]["run_id"]
            point = by_id[run_id]
            chosen.setdefault(run_id, (point, []))[1].append(role)
    for config in BASELINE_CONFIGS:
        usable = [
            p
            for p in validation_points
            if p.get("config") == config and sp.eligible(p) is None
        ]
        if len(usable) != 1:
            raise HeadlineError(
                f"configuration {config} has {len(usable)} eligible validation runs; the plan needs exactly one"
            )
        chosen[usable[0]["run_id"]] = (usable[0], [ROLE_BASELINE])
    cells = [_cell_of(p, roles) for p, roles in chosen.values()]
    order = {c: i for i, c in enumerate(sweep.CONFIGS)}
    cells.sort(
        key=lambda c: (
            order[c["config"]],
            -1.0 if c["tau"] is None else c["tau"],
            c["support_gate"],
            c["mixed_lane"],
        )
    )
    return cells


def write_plan(cells: list[dict], out: Path) -> None:
    """Write the test cells, one object a line. Refuses an existing file."""
    out = Path(out)
    if out.exists():
        raise HeadlineError(f"{out} exists; the test plan is written once")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x") as f:
        f.write("[\n" + ",\n".join(json.dumps(c) for c in cells) + "\n]\n")


# =================================================================================================
# A test run
# =================================================================================================
def check_test_run(
    point: dict,
    manifest: dict,
    cell: dict,
    entry_time: datetime.datetime | str,
    capacity: int = TEST_CAPACITY,
) -> list[str]:
    """Why a run may not be a test run of `cell`, as messages (empty: it may). `point` is `point_metrics.point`
    of the run, `manifest` its manifest. Checked: the split is test; capacity is the test split's; the tau and
    the arms are the cell's; the run is admissible and green; `rates_reportable`; no `UNPARSED`; and the run
    started after the pre-registration entry. The start is the run's first pressure sample, which the driver
    takes before the first request."""
    problems = []
    if (point.get("workload") or {}).get("split") != "test":
        problems.append(
            f"the workload is {(point.get('workload') or {}).get('split')!r}, not test"
        )
    cache_capacity = (manifest.get("cache") or {}).get("capacity")
    if cache_capacity != capacity:
        problems.append(f"cache.capacity is {cache_capacity!r}, not {capacity}")
    if point.get("config") != cell["config"]:
        problems.append(
            f"the configuration is {point.get('config')!r}, the cell's is {cell['config']!r}"
        )
    arms = point.get("arms") or {}
    for key in ("support_gate", "mixed_lane"):
        if arms.get(key) != cell[key]:
            problems.append(f"{key} is {arms.get(key)!r}, the cell's is {cell[key]!r}")
    if cell["tau"] is not None and not sweep._same_tau(point.get("tau"), cell["tau"]):
        problems.append(f"tau is {point.get('tau')!r}, the cell's is {cell['tau']!r}")
    if point.get("admissible") is not True:
        problems.append("the manifest is not admissible")
    if (manifest.get("admissibility") or {}).get("green") is not True:
        problems.append("the run is not green")
    if point.get("rates_reportable") is not True:
        problems.append("judge/summary.json has rates_reportable false")
    if (point.get("verdicts") or {}).get("UNPARSED") != 0:
        problems.append(
            f"UNPARSED is {(point.get('verdicts') or {}).get('UNPARSED')!r}, not 0"
        )
    first = (manifest.get("pressure") or {}).get("first_at")
    try:
        started = rm.parse_time(first)
        entry = rm.parse_time(entry_time) if isinstance(entry_time, str) else entry_time
        if started <= entry:
            problems.append(
                f"the run started {first}, not after the entry's commit {entry.isoformat()}"
            )
    except (ValueError, TypeError):
        problems.append(
            "the run has no readable first pressure sample to date its start"
        )
    return problems


# =================================================================================================
# The readings
# =================================================================================================
def _interval(point: dict) -> tuple[float, float] | None:
    w = (point.get("hit_rate") or {}).get("wilson95")
    return None if not w else (w[0], w[1])


def read_b(p4: dict, p3: dict, delta: float) -> str:
    """Entry 11's reading of Headline B on the hit-rate Wilson intervals and `select_point.holds`.

    Both hold delta: `beats` when 4's interval lies wholly above 3's; `3 above 4` when 3's lies wholly above
    4's (a null, Entry 11 does not name it); else `coincident` (a pre-registered null). A hit rate with no
    interval overlaps, so it reads `coincident`. Only 4 holds: `4 holds δ where 3 cannot`. Only 3: `3 holds δ
    where 4 cannot` (a null, not named). Neither: `neither holds δ` (a null, printed with both frontiers)."""
    h4, h3 = sp.holds(p4["a_prime"], delta), sp.holds(p3["a_prime"], delta)
    if h4 and h3:
        i4, i3 = _interval(p4), _interval(p3)
        if i4 and i3 and i4[0] > i3[1]:
            return "beats"
        if i4 and i3 and i3[0] > i4[1]:
            return NULL_3_ABOVE_4
        return "coincident"
    if h4:
        return "4 holds δ where 3 cannot"
    if h3:
        return NULL_3_HOLDS
    return "neither holds δ"


def read_partition(p4: dict, p3p: dict, delta: float) -> str:
    """`select_point.vs_3prime` on the gold POLICY slice of the two test points."""
    return sp.vs_3prime(p4["slices"]["POLICY"], p3p["slices"]["POLICY"], delta)


# =================================================================================================
# Printing
# =================================================================================================
def _rate_text(block: dict | None) -> str:
    if not block or block.get("rate") is None:
        return "none"
    lo, hi = block["wilson95"]
    return f"{block['k']}/{block['n']} = {block['rate']:.4f} [{lo:.4f}, {hi:.4f}]"


def _a_text(block: dict) -> str:
    corrected, interval = block.get("corrected"), block.get("interval")
    c = "none" if corrected is None else f"{corrected:.4f}"
    i = "" if not interval else f" [{interval[0]:.4f}, {interval[1]:.4f}]"
    return f"judged {_rate_text(block.get('judged'))}; corrected {c}{i} (consistent {block.get('consistent')})"


def _cell_lines(cell: dict, point: dict, out: list[str]) -> None:
    arm = (point["arms"].get("support_gate"), point["arms"].get("mixed_lane"))
    out.append(
        f"configuration {cell['config']}  arm {arm}  tau {cell['tau']}  roles {cell['roles']}  "
        f"test run {point['run_id']}  (validation run {cell['validation_run_id']})"
    )
    out.append(
        f"    requests {point['requests']}  hits {point['hits']['total']}  hit rate {_rate_text(point['hit_rate'])}"
    )
    block = point["a_prime"]
    out.append(f"    a' {_a_text(block)}")
    out.append(
        f"    holds delta 0.05: {sp.holds(block, DELTA)}   holds 0.035: {sp.holds(block, SECOND)}   "
        f"M20 {_rate_text(point['m20'])}"
    )


def _frontier_lines(label: str, entry: dict, out: list[str]) -> None:
    out.append(
        f"    validation frontier of {label} (tau, arm, hits, rate read, judged a', judged M08, holds):"
    )
    for row in entry["frontier"]:
        rate = "none" if row["rate"] is None else f"{row['rate']:.4f}"
        out.append(
            f"      {row['tau']}  {tuple(row['arm'])}  {row['hits']}  {rate}  {row['holds']}  {row['run_id']}"
        )


def _slice_line(name: str, s4: dict, s3p: dict | None) -> str:
    def one(s: dict) -> str:
        return f"requests {s['requests']}, hits {s['hits']['total']}, hit rate {_rate_text(s['hit_rate'])}, a' {_a_text(s['a_prime'])}"

    line = f"  {name}: 4: {one(s4)}"
    return line if s3p is None else f"{line}\n  {'':<{len(name)}}  3': {one(s3p)}"


def render(
    cells: list[dict], points: dict[str, dict], select_result: dict, verdict: str
) -> list[str]:
    """The text of `make headline-b`: every configuration, the readings at 0.05 and at the 3.5 % row, the slice
    reading and the B-within, SPEC and MIXED slices beside it."""
    out = [f"H1 verdict (from the 52 validation runs): {verdict}", ""]
    out.append("Test runs, one per cell (hit rate and a' with Wilson intervals):")
    for c in cells:
        _cell_lines(c, points[c["cell"]], out)
    for label, delta, role, frontier_of in (
        ("delta 0.05", DELTA, ROLE_DELTA, select_result["configs"]),
        ("the 3.5 % row", SECOND, ROLE_SECOND, select_result["second_row"]["configs"]),
    ):
        out += ["", f"Readings at {label} (delta {delta}):"]
        chosen = {
            c["config"]: points[c["cell"]]
            for c in cells
            if role in c["roles"] and c["config"] in CHOSEN_CONFIGS
        }
        if "4" in chosen and "3" in chosen:
            reading = read_b(chosen["4"], chosen["3"], delta)
            out.append(f"  Headline B, 4 against 3: {reading}")
            if reading == "neither holds δ":
                _frontier_lines("3", frontier_of["3"], out)
                _frontier_lines("4", frontier_of["4"], out)
        else:
            out.append(
                "  Headline B, 4 against 3: not read (a configuration has no test point)"
            )
        if "4" in chosen and "3p" in chosen:
            out.append(
                f"  gold POLICY slice, 4 against 3': {read_partition(chosen['4'], chosen['3p'], delta)}"
            )
            s4, s3p = chosen["4"]["slices"], chosen["3p"]["slices"]
            out.append("  B-within policy, SPEC and MIXED slices (printed, not read):")
            for name in ("B-within-policy", "SPEC", "MIXED"):
                out.append(_slice_line(name, s4[name], s3p[name]))
            out.append(_slice_line("POLICY", s4["POLICY"], s3p["POLICY"]))
        else:
            out.append(
                "  gold POLICY slice, 4 against 3': not read (a configuration has no test point)"
            )
    return out


# =================================================================================================
# MIXED, described (design.md D2): validation only, decides nothing
# =================================================================================================
MIXED_HEADING = "MIXED, described (validation, decides nothing)"
LANE_SLICES = ("SPEC", "POLICY", "MIXED")


def mixed_points(points: list[dict]) -> dict[float, dict[str, dict]]:
    """Configuration 4, gate on, of each MIXED arm, by `tau` (the run's `cache.tau_run`): `{tau: {"off": p, "on": p}}`.
    Two runs of one arm at one tau stop it: one run per cell."""
    arms = {sp.ARM_ON_OFF: "off", sp.ARM_ON_ON: "on"}
    out: dict[float, dict[str, dict]] = {}
    for p in points:
        arm = arms.get(sp.arm_of(p))
        if p.get("config") != "4" or arm is None or p.get("tau") is None:
            continue
        slot = out.setdefault(float(p["tau"]), {})
        if arm in slot:
            raise HeadlineError(
                f"two runs of (4, gate on, MIXED {arm}) at tau {p['tau']}: one run per cell"
            )
        slot[arm] = p
    return out


def _lane_counts(raw: list[dict], workload: list[dict]) -> dict[str, int]:
    """The requests whose `query_lane` is MIXED, counted by gold slice (through `point_metrics.slice_members`)."""
    members = pm.slice_members(raw, workload)
    return {
        name: sum(1 for r in members[name] if r.get("query_lane") == "MIXED")
        for name in LANE_SLICES
    }


def _diff(on: float | None, off: float | None) -> str:
    return "none" if on is None or off is None else f"{(on - off) * 100:+.1f} points"


def describe_mixed(
    points: list[dict], raws: dict[str, list[dict]], workload: list[dict]
) -> list[str]:
    """The MIXED arm described at each tau, the two arms side by side, validation only. Pure; decides nothing.

    `points` are validation points (`point_metrics.point` with slices), `raws` the raw records by run_id and
    `workload` the validation queries. The arms are paired by tau, never by list order; a tau with one arm prints
    `missing` and no difference. On minus off is in points, for the hit rate and a' (read as `select_point.rate_read`)
    of the run and of the gold MIXED slice, with no interval and no verdict."""
    out = [MIXED_HEADING]
    pairs = mixed_points(points)
    if not pairs:
        return [
            *out,
            "  no validation run of (4, gate on, MIXED off) or (4, gate on, MIXED on)",
        ]
    for tau in sorted(pairs):
        arms = pairs[tau]
        out.append(f"  tau {tau}")
        for name in ("off", "on"):
            p = arms.get(name)
            if p is None:
                out.append(f"    MIXED {name}: missing")
                continue
            sl = p["slices"]["MIXED"]
            lanes = _lane_counts(raws[p["run_id"]], workload)
            out.append(
                f"    MIXED {name}: run {p['run_id']}  hits {p['hits']['total']}  hit rate {_rate_text(p['hit_rate'])}"
            )
            out.append(f"      a' {_a_text(p['a_prime'])}")
            out.append(
                f"      gold MIXED slice: requests {sl['requests']}  hit rate {_rate_text(sl['hit_rate'])}  a' {_a_text(sl['a_prime'])}"
            )
            out.append(
                "      requests in the MIXED lane, by gold slice: "
                + ", ".join(f"{k} {v}" for k, v in lanes.items())
            )
        if len(arms) < 2:
            out.append("    on minus off: missing (one arm only), not paired")
            continue
        off, on = arms["off"], arms["on"]
        out.append(
            f"    on minus off: run hit rate {_diff(on['hit_rate']['rate'], off['hit_rate']['rate'])}, "
            f"run a' {_diff(sp.rate_read(on['a_prime']), sp.rate_read(off['a_prime']))}, "
            f"slice hit rate {_diff(on['slices']['MIXED']['hit_rate']['rate'], off['slices']['MIXED']['hit_rate']['rate'])}, "
            f"slice a' {_diff(sp.rate_read(on['slices']['MIXED']['a_prime']), sp.rate_read(off['slices']['MIXED']['a_prime']))}"
        )
    return out


# =================================================================================================
# The commands
# =================================================================================================
def _validation_points(args, deps) -> list[dict]:
    cells = sweep.load_cells(args.validation_cells)
    _rows, problems = sweep.status(cells, "validation", args.results_dir, deps)
    if problems:
        raise HeadlineError(
            "the validation sweep is not complete: " + "; ".join(problems[:3])
        )
    floor = pm.load_floor(args.floor)
    workload = ROOT / "data" / f"workload-{sweep.DATASET}-validation.json"
    return [
        pm.point(args.results_dir / r, floor, workload)
        for r in sweep.done_ids(cells, "validation", args.results_dir)
    ]


def do_plan(args, deps, out) -> int:
    points = _validation_points(args, deps)
    cells = plan(points)
    write_plan(cells, args.test_cells)
    sha = hashlib.sha256(Path(args.test_cells).read_bytes()).hexdigest()
    out(f"wrote {len(cells)} test cells to {args.test_cells}")
    for c in cells:
        out(
            f"  {c['cell']:<18} roles {c['roles']}  validation run {c['validation_run_id']}"
        )
    out(f"sha256 {sha}")
    return 0


def do_read(args, deps, out) -> int:
    points = _validation_points(args, deps)
    expected = plan(points)
    test_cells = sweep.load_cells(args.test_cells)
    if test_cells != expected:
        raise HeadlineError(
            f"{Path(args.test_cells).name} is not the plan recomputed from the validation runs "
            f"(a cell, a tau, an arm or a role differs)"
        )
    entry_time, problems = sweep.check_test_guard(
        args.test_cells, args.preregistration, deps
    )
    if problems:
        raise HeadlineError(
            "the test plan is not pre-registered: " + "; ".join(problems)
        )
    floor = pm.load_floor(args.floor)
    workload = ROOT / "data" / f"workload-{sweep.DATASET}-test.json"
    test_points: dict[str, dict] = {}
    for cell in test_cells:
        runs = [
            r
            for r in sweep.runs_of(cell, "test", args.results_dir)
            if sweep.state_of(r) == sweep.DONE
        ]
        if len(runs) != 1:
            raise HeadlineError(
                f"cell {cell['cell']}: {len(runs)} done test runs, not exactly one"
            )
        point = pm.point(runs[0], floor, workload)
        manifest = sweep._load_manifest(runs[0]) or {}
        bad = check_test_run(
            point, manifest, cell, entry_time, sweep.capacity_for("test")
        )
        if bad:
            raise HeadlineError(f"{runs[0].name}: " + "; ".join(bad))
        test_points[cell["cell"]] = point
    verdict = sp.h1_verdict(points)
    result = sp.select(points, allowed_arms=sp.ARMS_BY_VERDICT[verdict])
    for line in render(test_cells, test_points, result, verdict):
        out(line)
    paired = [p for pair in mixed_points(points).values() for p in pair.values()]
    raws, mixed_workload = {}, []
    if (
        paired
    ):  # read the 20 validation runs' records only when there is something to describe
        mixed_workload = pm._read_json_list(
            ROOT / "data" / f"workload-{sweep.DATASET}-validation.json"
        )
        raws = {
            p["run_id"]: pm._read_jsonl(
                args.results_dir / p["run_id"] / "raw" / "requests.jsonl"
            )
            for p in paired
        }
    out("")
    for line in describe_mixed(points, raws, mixed_workload):
        out(line)
    return 0


def main(argv: list[str] | None = None, deps=None, out=print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    for name, text in (
        (
            "plan",
            "write the test cells from the validation runs (refuses an existing file)",
        ),
        ("read", "read Headline B on the test runs"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument(
            "--validation-cells", type=Path, default=sweep.default_cells("validation")
        )
        p.add_argument("--test-cells", type=Path, default=sweep.default_cells("test"))
        p.add_argument("--results-dir", type=Path, default=sweep.RESULTS_DIR)
        p.add_argument("--floor", type=Path, default=pm.DEFAULT_FLOOR)
        p.add_argument("--preregistration", type=Path, default=sweep.PREREGISTRATION)
    args = ap.parse_args(argv)
    deps = deps or sweep.Deps()
    try:
        return (do_plan if args.command == "plan" else do_read)(args, deps, out)
    except (
        HeadlineError,
        sweep.SweepStop,
        pm.PointError,
        noise_floor.la.AblationRefused,
        ValueError,
    ) as e:
        print(f"headline-b FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
