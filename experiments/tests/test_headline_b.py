"""Item 6.2, done conditions 7, 9 and 10 (docs/work/2026-11-18-config-sweep/design.md): the test plan and the
reading of Headline B.

Entry 11 says how Headline B is read. `headline_b.py` imports the pinned selection code, so these tests cover
only what it adds: the six rows of the reading (the four Entry 11 names and the two it does not), the partition
reading on the gold POLICY slice, the plan that a test run must follow, and the refusal of a test run that is not
the plan's. The failure that matters is silent: a test point that is not the selection's, or a reading made on
a run that was never admissible. Every point is a hand-made dict of `point_metrics.point`'s shape. No files
except a temp plan, no model, no real run.
"""

import json
from pathlib import Path

import headline_b as hb
import pytest
import select_pqa
import sweep

OFF_OFF, ON_OFF = ("off", "off"), ("on", "off")


def rate(k, n):
    return {
        "k": k,
        "n": n,
        "rate": round(k / n, 4) if n else None,
        "wilson95": select_pqa.wilson(k, n),
    }


def a_block(corrected, n=50, consistent=True):
    if corrected is None:  # no judged hit: no rate, so it does not hold delta
        n = 0
    judged = rate(0 if corrected is None else round(corrected * n), n)
    return {
        "n": n,
        "E": n,
        "judged": judged,
        "corrected": corrected,
        "interval": None
        if corrected is None
        else [max(0.0, corrected - 0.02), corrected + 0.02],
        "consistent": consistent,
    }


def slice_of(hits, corrected=0.03, requests=200):
    return {
        "requests": requests,
        "hits": {"total": hits},
        "hit_rate": rate(hits, requests),
        "a_prime": a_block(corrected),
    }


def pt(
    run_id,
    config="4",
    arm=OFF_OFF,
    tau=0.85,
    hits=100,
    requests=400,
    corrected=0.03,
    split="validation",
    **extra,
):
    """A point of `point_metrics.point`'s shape, with the fields `select_point` and `headline_b` read."""
    out = {
        "run_id": run_id,
        "config": config,
        "arms": {"support_gate": arm[0], "mixed_lane": arm[1]},
        "tau": None if config in ("1", "2") else tau,
        "requests": requests,
        "hits": {"total": hits},
        "hit_rate": rate(hits, requests),
        "a_prime": a_block(corrected),
        "m08": {"n": 50, "judged": {"rate": 0.3}},
        "m20": rate(5, 100),
        "admissible": True,
        "workload": {"split": split},
        "rates_reportable": True,
        "verdicts": {"UNPARSED": 0},
    }
    out.update(extra)
    return out


# =================================================================================================
# read_b: one case per row of the table
# =================================================================================================
def test_both_hold_and_4s_hit_rate_interval_is_wholly_above_3s_is_beats():
    assert hb.read_b(pt("a", hits=300), pt("b", config="3", hits=100), 0.05) == "beats"


def test_both_hold_and_the_intervals_overlap_is_coincident():
    assert (
        hb.read_b(pt("a", hits=105), pt("b", config="3", hits=100), 0.05)
        == "coincident"
    )


def test_both_hold_and_3s_interval_is_wholly_above_4s_is_3_above_4_a_null_entry_11_does_not_name():
    reading = hb.read_b(pt("a", hits=100), pt("b", config="3", hits=300), 0.05)
    assert reading == hb.NULL_3_ABOVE_4 == "3 above 4"


def test_only_4_holds_is_4_holds_delta_where_3_cannot():
    p4, p3 = pt("a", corrected=0.03), pt("b", config="3", corrected=0.12)
    assert hb.read_b(p4, p3, 0.05) == "4 holds δ where 3 cannot"


def test_only_3_holds_is_3_holds_delta_where_4_cannot_a_null_entry_11_does_not_name():
    p4, p3 = pt("a", corrected=0.12), pt("b", config="3", corrected=0.03)
    assert hb.read_b(p4, p3, 0.05) == hb.NULL_3_HOLDS == "3 holds δ where 4 cannot"


def test_neither_holding_is_neither_holds_delta():
    p4, p3 = pt("a", corrected=0.12), pt("b", config="3", corrected=0.2)
    assert hb.read_b(p4, p3, 0.05) == "neither holds δ"


def test_a_point_with_no_rate_does_not_hold_and_a_hit_rate_with_no_interval_reads_coincident():
    nothing = pt("a", corrected=None)
    nothing["a_prime"]["n"] = 0
    assert hb.read_b(nothing, pt("b", config="3"), 0.05) == hb.NULL_3_HOLDS
    both = [pt("a"), pt("b", config="3")]
    for p in both:
        p["hit_rate"]["wilson95"] = None
    assert hb.read_b(*both, 0.05) == "coincident"


def test_the_same_pair_reads_differently_at_the_3_5_percent_row():
    p4, p3 = (
        pt("a", hits=300, corrected=0.04),
        pt("b", config="3", hits=100, corrected=0.02),
    )
    assert hb.read_b(p4, p3, 0.05) == "beats"
    assert hb.read_b(p4, p3, 0.035) == hb.NULL_3_HOLDS  # 4 no longer holds at 3.5 %


def test_the_two_names_entry_11_does_not_give_are_not_beats_or_holds_where():
    assert {hb.NULL_3_ABOVE_4, hb.NULL_3_HOLDS}.isdisjoint(
        {"beats", "4 holds δ where 3 cannot"}
    )


# =================================================================================================
# read_partition: the gold POLICY slice, 4 against 3'
# =================================================================================================
def with_policy(point, hits, corrected=0.03):
    point["slices"] = {"POLICY": slice_of(hits, corrected)}
    return point


def test_the_partition_beats_when_both_hold_and_4s_policy_interval_is_wholly_above():
    p4 = with_policy(pt("a", corrected=0.03), 150)
    p3p = with_policy(pt("b", config="3p"), 30)
    assert hb.read_partition(p4, p3p, 0.05) == "beats"


def test_the_partition_holds_where_3p_cannot_when_only_4_holds():
    p4 = with_policy(pt("a"), 150, 0.03)
    p3p = with_policy(pt("b", config="3p"), 150, 0.2)
    assert hb.read_partition(p4, p3p, 0.05) == "holds where 3′ cannot"


@pytest.mark.parametrize(
    "hits4, c4, hits3p, c3p",
    [(100, 0.03, 100, 0.03), (100, 0.2, 100, 0.03), (100, 0.2, 100, 0.2)],
)
def test_the_partition_is_a_null_when_the_intervals_overlap_or_only_3p_holds_or_neither(
    hits4, c4, hits3p, c3p
):
    p4, p3p = (
        with_policy(pt("a"), hits4, c4),
        with_policy(pt("b", config="3p"), hits3p, c3p),
    )
    assert hb.read_partition(p4, p3p, 0.05) == "null"


# =================================================================================================
# plan
# =================================================================================================
def validation_points():
    return [
        pt("v1", config="1", hits=0, corrected=None),
        pt("v2", config="2", hits=20),
        pt("v3-90", config="3", tau=0.90, hits=80, corrected=0.02),
        pt("v3p-90", config="3p", tau=0.90, hits=70, corrected=0.02),
        pt("v4-80", tau=0.80, hits=100, corrected=0.04),  # holds 0.05, not 0.035
        pt("v4-90", tau=0.90, hits=60, corrected=0.03),  # holds both
    ]


def keyed(cells):
    return [(c["config"], c["tau"], c["roles"], c["validation_run_id"]) for c in cells]


def test_the_plan_takes_the_test_point_of_each_row_joins_a_shared_point_and_adds_1_and_2():
    cells = hb.plan(validation_points())
    assert keyed(cells) == [
        ("1", None, ["baseline"], "v1"),
        ("2", None, ["baseline"], "v2"),
        (
            "3",
            0.9,
            ["delta-0.05", "row-0.035"],
            "v3-90",
        ),  # both rows choose it: one cell, two roles
        ("3p", 0.9, ["delta-0.05", "row-0.035"], "v3p-90"),
        ("4", 0.8, ["delta-0.05"], "v4-80"),  # the two rows choose different points
        ("4", 0.9, ["row-0.035"], "v4-90"),
    ]


def test_every_cell_of_the_plan_has_the_keys_the_driver_reads_and_a_cell_id_from_its_arms():
    cells = hb.plan(validation_points())
    assert all(set(sweep.CELL_KEYS) <= set(c) for c in cells)
    assert [c["cell"] for c in cells] == [
        "1",
        "2",
        "3-off-off-0.90",
        "3p-off-off-0.90",
        "4-off-off-0.80",
        "4-off-off-0.90",
    ]


def test_the_plan_gives_the_cell_the_arm_the_selection_chose():
    points = [
        *validation_points(),
        pt("v4on", arm=ON_OFF, tau=0.90, hits=300, corrected=0.01),
    ]
    chosen = [
        c for c in hb.plan(points) if c["config"] == "4"
    ]  # the H1 verdict is open: every arm may win
    assert [
        (c["support_gate"], c["mixed_lane"], c["validation_run_id"]) for c in chosen
    ] == [("on", "off", "v4on")]
    assert chosen[0]["cell"] == "4-on-off-0.90" and chosen[0]["roles"] == [
        "delta-0.05",
        "row-0.035",
    ]


def test_the_plan_refuses_a_configuration_with_no_eligible_run_and_with_two():
    no_c1 = [p for p in validation_points() if p["config"] != "1"]
    with pytest.raises(hb.HeadlineError, match="configuration 1 has 0"):
        hb.plan(no_c1)
    two_c2 = [*validation_points(), pt("v2b", config="2")]
    with pytest.raises(hb.HeadlineError, match="configuration 2 has 2"):
        hb.plan(two_c2)


def test_a_configuration_with_no_point_is_left_out_of_the_plan_not_invented():
    cells = hb.plan([p for p in validation_points() if p["config"] != "3p"])
    assert "3p" not in {c["config"] for c in cells}


def test_the_plan_is_the_same_whatever_order_the_runs_are_read_in():
    points = validation_points()
    assert hb.plan(points) == hb.plan(list(reversed(points)))


def test_write_plan_writes_once_and_refuses_an_existing_file(tmp_path):
    out = tmp_path / "cells-v2-test.json"
    hb.write_plan(hb.plan(validation_points()), out)
    assert len(json.loads(out.read_text())) == 6
    before = out.read_text()
    with pytest.raises(hb.HeadlineError, match="exists"):
        hb.write_plan([], out)
    assert out.read_text() == before


# =================================================================================================
# check_test_run
# =================================================================================================
CELL = {
    "cell": "4-off-off-0.86",
    "config": "4",
    "support_gate": "off",
    "mixed_lane": "off",
    "tau": 0.86,
}
ENTRY = "2026-12-02T09:00:00+00:00"


def good_manifest():
    return {
        "cache": {"capacity": 344},
        "admissibility": {"green": True},
        "pressure": {"first_at": "2026-12-03T08:00:00+00:00"},
    }


def good_point(**over):
    return pt("t", tau=0.86, split="test", **over)


def test_a_good_test_run_has_no_problem():
    assert hb.check_test_run(good_point(), good_manifest(), CELL, ENTRY) == []


@pytest.mark.parametrize(
    "point_edit, manifest_edit, text",
    [
        (lambda p: p.update(workload={"split": "validation"}), None, "not test"),
        (None, lambda m: m["cache"].update(capacity=346), "not 344"),
        (lambda p: p["arms"].update(support_gate="on"), None, "support_gate"),
        (lambda p: p["arms"].update(mixed_lane="on"), None, "mixed_lane"),
        (lambda p: p.update(tau=0.88), None, "tau is 0.88"),
        (lambda p: p.update(config="3"), None, "configuration"),
        (lambda p: p.update(admissible=False), None, "not admissible"),
        (None, lambda m: m["admissibility"].update(green=False), "not green"),
        (lambda p: p.update(rates_reportable=False), None, "rates_reportable"),
        (lambda p: p.update(verdicts={"UNPARSED": 1}), None, "UNPARSED"),
        (
            None,
            lambda m: m["pressure"].update(first_at="2026-12-02T08:59:59+00:00"),
            "not after the entry",
        ),
        (None, lambda m: m["pressure"].update(first_at=ENTRY), "not after the entry"),
        (None, lambda m: m.pop("pressure"), "no readable first pressure sample"),
    ],
)
def test_check_test_run_refuses(point_edit, manifest_edit, text):
    point, manifest = good_point(), good_manifest()
    if point_edit:
        point_edit(point)
    if manifest_edit:
        manifest_edit(manifest)
    problems = hb.check_test_run(point, manifest, CELL, ENTRY)
    assert any(text in p for p in problems), problems


def test_check_test_run_accepts_a_time_object_and_ignores_tau_for_configurations_1_and_2():
    import datetime

    cell = {
        "cell": "1",
        "config": "1",
        "support_gate": "off",
        "mixed_lane": "off",
        "tau": None,
    }
    point = pt("t", config="1", split="test")
    entry = datetime.datetime(2026, 12, 2, 9, tzinfo=datetime.timezone.utc)
    assert hb.check_test_run(point, good_manifest(), cell, entry) == []


# =================================================================================================
# read: refuses a plan that is not the selection's, then prints
# =================================================================================================
class Deps:
    git_tracked, git_time = True, "2026-12-02T09:00:00+00:00"

    def git_tracked_clean(self, path):
        return self.git_tracked

    def git_added_time(self, needle, path):
        return self.git_time

    def git_diff_quiet(self, a, b, paths):
        return True


@pytest.fixture
def reading(tmp_path, monkeypatch):
    """`do_read` with the validation runs, the test runs and the floor faked: the plan on disk is the real plan."""
    import hashlib

    validation = validation_points()
    cells = hb.plan(validation)
    plan_file = tmp_path / "cells-v2-test.json"
    hb.write_plan(cells, plan_file)
    prereg = tmp_path / "preregistration.md"
    prereg.write_text(f"sha256 {hashlib.sha256(plan_file.read_bytes()).hexdigest()}\n")

    by_dir = {}
    for c in cells:
        p = pt(
            f"test-{c['cell']}",
            config=c["config"],
            arm=(c["support_gate"], c["mixed_lane"]),
            tau=c["tau"] or 0.85,
            hits=150 if c["config"] == "4" else 60,
            split="test",
        )
        p["slices"] = {
            name: slice_of(40 if c["config"] == "4" else 20)
            for name in ("SPEC", "POLICY", "MIXED", "B-within-policy")
        }
        by_dir[Path(f"/results/test-{c['cell']}")] = p
    monkeypatch.setattr(hb, "_validation_points", lambda args, deps: validation)
    monkeypatch.setattr(hb.pm, "load_floor", lambda path: {})
    monkeypatch.setattr(
        hb.sweep,
        "runs_of",
        lambda cell, split, results: [Path(f"/results/test-{cell['cell']}")],
    )
    monkeypatch.setattr(hb.sweep, "state_of", lambda run: sweep.DONE)
    monkeypatch.setattr(hb.sweep, "_load_manifest", lambda run: good_manifest())
    monkeypatch.setattr(hb.pm, "point", lambda run, floor, workload: by_dir[Path(run)])
    args = type(
        "A",
        (),
        {
            "test_cells": plan_file,
            "preregistration": prereg,
            "results_dir": tmp_path,
            "floor": None,
        },
    )
    return args, plan_file, prereg


def read_out(args):
    lines = []
    code = hb.do_read(args, Deps(), lines.append)
    return code, lines


def test_read_prints_every_configuration_both_readings_and_the_slices(reading):
    args, _, _ = reading
    code, lines = read_out(args)
    text = "\n".join(lines)
    assert code == 0
    for config in ("1", "2", "3", "3p", "4"):
        assert f"configuration {config} " in text
    assert "Readings at delta 0.05" in text and "Readings at the 3.5 % row" in text
    assert (
        "Headline B, 4 against 3:" in text
        and "gold POLICY slice, 4 against 3':" in text
    )
    assert "(printed, not read)" in text
    assert "hit rate" in text and "[" in text  # Wilson intervals are printed


def test_read_refuses_a_test_file_with_one_tau_changed(reading):
    args, plan_file, _ = reading
    cells = json.loads(plan_file.read_text())
    cells[2]["tau"] = 0.92
    plan_file.write_text(json.dumps(cells))
    with pytest.raises(hb.HeadlineError, match="not the plan recomputed"):
        hb.do_read(args, Deps(), lambda line: None)


def test_read_refuses_a_test_file_with_an_arm_or_a_role_changed(reading):
    args, plan_file, _ = reading
    for key, value in (("support_gate", "on"), ("roles", ["baseline"])):
        cells = json.loads(plan_file.read_text())
        cells[-1][key] = value
        plan_file.write_text(json.dumps(cells))
        with pytest.raises(hb.HeadlineError, match="not the plan recomputed"):
            hb.do_read(args, Deps(), lambda line: None)


def test_read_refuses_a_plan_that_is_not_committed_and_a_test_run_that_is_not_the_plans(
    reading, monkeypatch
):
    args, _, _ = reading
    deps = Deps()
    deps.git_tracked = False
    with pytest.raises(hb.HeadlineError, match="not pre-registered"):
        hb.do_read(args, deps, lambda line: None)
    bad = good_manifest()
    bad["cache"]["capacity"] = 346
    monkeypatch.setattr(hb.sweep, "_load_manifest", lambda run: bad)
    with pytest.raises(hb.HeadlineError, match="not 344"):
        hb.do_read(args, Deps(), lambda line: None)


def test_read_refuses_a_cell_with_two_done_test_runs_or_none(reading, monkeypatch):
    args, _, _ = reading
    monkeypatch.setattr(
        hb.sweep,
        "runs_of",
        lambda cell, split, results: [Path("/results/a"), Path("/results/b")],
    )
    with pytest.raises(hb.HeadlineError, match="2 done test runs"):
        hb.do_read(args, Deps(), lambda line: None)
    monkeypatch.setattr(hb.sweep, "runs_of", lambda cell, split, results: [])
    with pytest.raises(hb.HeadlineError, match="0 done test runs"):
        hb.do_read(args, Deps(), lambda line: None)


def test_when_neither_holds_the_reading_prints_both_validation_frontiers(
    reading, monkeypatch
):
    args, _, _ = reading
    real = hb.pm.point

    def wrong(run, floor, workload):
        p = real(run, floor, workload)
        p["a_prime"] = a_block(0.3)
        return p

    monkeypatch.setattr(hb.pm, "point", wrong)
    _, lines = read_out(args)
    text = "\n".join(lines)
    assert (
        "neither holds δ" in text
        and "validation frontier of 3" in text
        and "validation frontier of 4" in text
    )
