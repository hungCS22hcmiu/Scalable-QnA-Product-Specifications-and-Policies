"""Item 6.1 (docs/work/2026-11-14-sweep-preregistration/design.md): the selection objective, the H1 verdict and
the slice rule, each clause of Entry 11 and ADR-033 on synthetic frontiers.

A point here is the dict `point_metrics.point` returns, cut to the fields `select_point` reads. Every test builds
a case where the clause under test changes the answer, so a code that ignored the clause would pick another
point. No Ollama, no Redis, no files.
"""

import pytest
import select_point as sp

OFF_OFF, ON_OFF, ON_ON = sp.ARM_OFF_OFF, sp.ARM_ON_OFF, sp.ARM_ON_ON


def pt(
    run_id,
    *,
    config="4",
    arm=OFF_OFF,
    tau=0.85,
    hits=100,
    corrected=0.03,
    judged=None,
    consistent=True,
    n=50,
    m08=0.30,
    admissible=True,
    split="validation",
    reportable=True,
):
    """A point. `corrected` is the corrected a' (None when the correction gives none), `judged` the judged a'
    (it defaults to `corrected`), `m08` the judged absolute M08."""
    if judged is None:
        judged = corrected
    return {
        "run_id": run_id,
        "config": config,
        "arms": {"support_gate": arm[0], "mixed_lane": arm[1]},
        "tau": tau,
        "hits": {"total": hits},
        "a_prime": {
            "n": n,
            "E": n,
            "judged": {"rate": judged},
            "corrected": corrected,
            "consistent": consistent,
        },
        "m08": {"n": n, "judged": {"rate": m08}},
        "admissible": admissible,
        "workload": {"split": split},
        "rates_reportable": reportable,
    }


def chosen(result, config="4"):
    row = result["configs"][config]["chosen"]
    return row and row["run_id"]


# =================================================================================================
# The objective
# =================================================================================================
def test_select_picks_the_point_that_holds_delta_with_the_most_hits():
    points = [
        pt("a", tau=0.80, hits=150, corrected=0.06),  # the most hits, but above delta
        pt("b", tau=0.85, hits=120, corrected=0.04),
        pt("c", tau=0.90, hits=100, corrected=0.02),
    ]
    result = sp.select(points)
    assert result["configs"]["4"]["status"] == "holds δ"
    assert chosen(result) == "b"
    assert result["configs"]["4"]["test_point"]["run_id"] == "b"


def test_a_rate_of_exactly_delta_holds():
    result = sp.select(
        [pt("a", corrected=0.05), pt("b", tau=0.9, hits=10, corrected=0.0501)]
    )
    assert chosen(result) == "a"


def test_the_tie_rule_goes_to_the_higher_tau_then_to_the_lower_rate():
    by_tau = sp.select(
        [
            pt("low-tau", tau=0.85, hits=100, corrected=0.01),
            pt("high-tau", tau=0.90, hits=100, corrected=0.04),
        ]
    )
    assert (
        chosen(by_tau) == "high-tau"
    )  # the higher tau wins, though its rate is the higher one
    by_rate = sp.select(
        [
            pt("worse", arm=ON_OFF, tau=0.90, hits=100, corrected=0.04),
            pt("better", arm=ON_ON, tau=0.90, hits=100, corrected=0.02),
        ]
    )
    assert chosen(by_rate) == "better"  # the same hits and tau: the lower rate wins
    # more hits beats a higher tau
    assert (
        chosen(sp.select([pt("a", tau=0.80, hits=101), pt("b", tau=0.95, hits=100)]))
        == "a"
    )


def test_when_no_point_holds_delta_it_says_so_and_gives_the_frontier():
    points = [
        pt("a", tau=0.90, hits=80, corrected=0.09),
        pt("b", tau=0.80, hits=150, corrected=0.20),
        pt("c", tau=0.85, hits=120, corrected=0.07),
    ]
    c4 = sp.select(points)["configs"]["4"]
    assert c4["status"] == "none holds δ"
    assert c4["chosen"] is None
    assert [r["run_id"] for r in c4["frontier"]] == ["b", "c", "a"]  # by tau
    assert all(r["holds"] is False for r in c4["frontier"])
    assert c4["test_point"]["run_id"] == "c"  # the lowest rate, 0.07


def test_the_test_point_of_none_holds_delta_breaks_a_tie_toward_more_hits():
    points = [
        pt("few", tau=0.90, hits=70, corrected=0.07),
        pt("many", tau=0.85, hits=90, corrected=0.07),
    ]
    assert sp.select(points)["configs"]["4"]["test_point"]["run_id"] == "many"


def test_a_correction_that_is_not_consistent_reads_the_judged_rate():
    # consistent False gives no corrected rate; the rule then reads the judged a'
    holds_on_judged = pt("a", corrected=None, judged=0.04, consistent=False)
    above = pt("b", tau=0.9, hits=500, corrected=None, judged=0.06, consistent=False)
    result = sp.select([holds_on_judged, above])
    assert chosen(result) == "a"
    # and the same judged rate is what the "lowest rate" reads when nothing holds
    none_hold = sp.select(
        [
            pt("x", tau=0.85, corrected=None, judged=0.08, consistent=False),
            pt("y", tau=0.90, corrected=0.06),
        ]
    )["configs"]["4"]
    assert none_hold["status"] == "none holds δ"
    assert none_hold["test_point"]["run_id"] == "y"


def test_a_point_with_no_judged_hits_has_no_rate_and_does_not_hold():
    empty = pt("empty", hits=0, corrected=None, judged=None, consistent=None, n=0)
    result = sp.select([empty])
    assert result["configs"]["4"]["status"] == "none holds δ"
    assert (
        result["configs"]["4"]["test_point"] is None
    )  # no rate, so no lowest rate either
    assert result["configs"]["4"]["frontier"][0]["rate"] is None
    # next to a point that holds, it is not chosen
    assert chosen(sp.select([empty, pt("ok", corrected=0.04, hits=5)])) == "ok"


def test_a_correction_with_no_base_does_not_hold():
    # hits were judged, but none has a right entry: |E| is 0, so no corrected rate and no judged-rate fallback
    p = pt("no-base", corrected=None, judged=0.0, consistent=None, n=10)
    assert sp.rate_read(p["a_prime"]) is None
    assert sp.select([p])["configs"]["4"]["status"] == "none holds δ"


@pytest.mark.parametrize(
    "kwargs, reason",
    [
        ({"admissible": False}, "not admissible"),
        ({"split": "test"}, "not validation"),
        ({"run_id": "2026-11-15T10-00-00_cfg4_gate-on-explore"}, "-explore"),
        ({"reportable": False}, "rates_reportable"),
    ],
)
def test_a_run_that_is_not_eligible_is_refused_and_never_chosen(kwargs, reason):
    # the refused run has the most hits and the lowest rate, so a code that let it in would choose it
    bad = pt(
        kwargs.get("run_id", "bad"),
        tau=0.95,
        hits=999,
        corrected=0.0,
        **{k: v for k, v in kwargs.items() if k != "run_id"},
    )
    good = pt("good", tau=0.85, hits=100, corrected=0.04)
    assert reason in sp.eligible(bad)
    assert sp.eligible(good) is None
    result = sp.select([bad, good])
    assert chosen(result) == "good"
    assert [r["run_id"] for r in result["refused"]] == [bad["run_id"]]
    assert reason in result["refused"][0]["reason"]
    assert all(r["run_id"] != bad["run_id"] for r in result["configs"]["4"]["frontier"])


def test_a_configuration_whose_every_point_is_refused_has_no_eligible_point():
    result = sp.select([pt("t", config="3", split="test"), pt("ok", config="4")])
    assert result["configs"]["3"]["status"] == "no eligible point"
    assert result["configs"]["3"]["frontier"] == []
    assert chosen(result, "4") == "ok"


def test_each_configuration_is_chosen_on_its_own():
    result = sp.select(
        [
            pt("c3", config="3", hits=200, corrected=0.04),
            pt("c3p", config="3p", hits=150, corrected=0.20),
            pt("c4", config="4", hits=100, corrected=0.03),
        ]
    )
    assert chosen(result, "3") == "c3"
    assert result["configs"]["3p"]["status"] == "none holds δ"
    assert chosen(result, "4") == "c4"


def test_the_3_5_percent_row_is_the_same_rule_at_0_035():
    points = [
        pt("loose", tau=0.85, hits=120, corrected=0.045),  # holds 0.05, not 0.035
        pt("tight", tau=0.92, hits=60, corrected=0.030),
    ]
    result = sp.select(points)
    assert result["delta"] == 0.05 and result["second_row"]["delta"] == 0.035
    assert chosen(result) == "loose"
    assert result["second_row"]["configs"]["4"]["chosen"]["run_id"] == "tight"
    # and when nothing holds 0.035 the second row says so while the first row still chooses
    only_loose = sp.select([points[0]])
    assert only_loose["configs"]["4"]["status"] == "holds δ"
    assert only_loose["second_row"]["configs"]["4"]["status"] == "none holds δ"


def test_allowed_arms_limit_configuration_4_and_only_configuration_4():
    points = [
        pt("off-off", arm=OFF_OFF, tau=0.85, hits=200, corrected=0.04),
        pt("on-off", arm=ON_OFF, tau=0.85, hits=100, corrected=0.03),
        pt("on-on", arm=ON_ON, tau=0.85, hits=120, corrected=0.03),
        pt("c3", config="3", arm=(None, None), hits=300, corrected=0.04),
    ]
    assert chosen(sp.select(points)) == "off-off"  # no limit: the most hits
    keep = sp.select(points, allowed_arms=sp.ARMS_BY_VERDICT["keep"])
    assert chosen(keep) == "on-on"
    assert chosen(keep, "3") == "c3"  # configuration 3 has no arm to limit
    assert {r["run_id"] for r in keep["refused"]} == {"off-off"}
    adopt = sp.select(points, allowed_arms=sp.ARMS_BY_VERDICT["adopt"])
    assert chosen(adopt) == "off-off"
    assert {r["run_id"] for r in adopt["refused"]} == {"on-off", "on-on"}


def test_the_arms_each_verdict_allows():
    assert sp.ARMS_BY_VERDICT["adopt"] == {OFF_OFF}
    assert sp.ARMS_BY_VERDICT["keep"] == {ON_OFF, ON_ON}
    assert sp.ARMS_BY_VERDICT["open"] == {OFF_OFF, ON_OFF, ON_ON}


# =================================================================================================
# H1 (ADR-033)
# =================================================================================================
TAUS = [0.80, 0.82, 0.84, 0.86, 0.88]


def h1_points(*, off_hits, on_hits, off_a, on_a, off_m, on_m, taus=TAUS):
    """Gate off (MIXED off) and gate on (MIXED off) at each tau, from per-tau lists."""
    pts = []
    for i, tau in enumerate(taus):
        pts.append(
            pt(
                f"off-{tau}",
                arm=OFF_OFF,
                tau=tau,
                hits=off_hits[i],
                judged=off_a[i],
                corrected=off_a[i],
                m08=off_m[i],
            )
        )
        pts.append(
            pt(
                f"on-{tau}",
                arm=ON_OFF,
                tau=tau,
                hits=on_hits[i],
                judged=on_a[i],
                corrected=on_a[i],
                m08=on_m[i],
            )
        )
    return pts


def five(x):
    return [x] * 5


def test_h1_adopt_when_gate_off_has_the_hits_and_is_within_5_points_on_both_metrics():
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.23),
        on_a=five(0.20),  # off is 3 points higher: within 5
        off_m=five(0.32),
        on_m=five(0.30),
    )
    assert sp.h1_verdict(points) == "adopt"


def test_h1_does_not_adopt_below_1_5_times_the_hits_at_even_one_tau():
    hits = [200, 200, 200, 200, 149]  # 149 < 1.5 x 100 at the last tau
    points = h1_points(
        off_hits=hits,
        on_hits=five(100),
        off_a=five(0.2),
        on_a=five(0.2),
        off_m=five(0.3),
        on_m=five(0.3),
    )
    assert sp.h1_verdict(points) == "open"
    hits[-1] = 150  # exactly 1.5x is enough
    points = h1_points(
        off_hits=hits,
        on_hits=five(100),
        off_a=five(0.2),
        on_a=five(0.2),
        off_m=five(0.3),
        on_m=five(0.3),
    )
    assert sp.h1_verdict(points) == "adopt"


def test_h1_adopt_needs_a_majority_of_tau_values_to_be_within_5_points():
    # off - on = 0.04 at 3 of 5 taus (a majority) and 0.08 at the other two
    gaps = [0.04, 0.04, 0.04, 0.08, 0.08]
    on = five(0.20)
    off = [o + g for o, g in zip(on, gaps, strict=True)]
    base = {
        "off_hits": five(200),
        "on_hits": five(100),
        "on_m": five(0.30),
        "off_m": five(0.30),
    }
    assert sp.h1_verdict(h1_points(off_a=off, on_a=on, **base)) == "adopt"
    # two of five is not a majority
    gaps = [0.04, 0.04, 0.08, 0.08, 0.08]
    off = [o + g for o, g in zip(on, gaps, strict=True)]
    assert sp.h1_verdict(h1_points(off_a=off, on_a=on, **base)) == "open"
    # and two of four is not more than half either
    four = TAUS[:4]
    gaps4 = [0.04, 0.04, 0.08, 0.08]
    off4 = [0.20 + g for g in gaps4]
    assert (
        sp.h1_verdict(
            h1_points(
                off_hits=[200] * 4,
                on_hits=[100] * 4,
                off_a=off4,
                on_a=[0.20] * 4,
                off_m=[0.3] * 4,
                on_m=[0.3] * 4,
                taus=four,
            )
        )
        == "open"
    )


def test_h1_keep_when_gate_on_is_lower_by_more_than_10_points_at_a_majority():
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=[0.33, 0.33, 0.33, 0.20, 0.20],  # off - on = 0.13 at 3 of 5
        on_a=five(0.20),
        off_m=[0.43, 0.43, 0.43, 0.30, 0.30],
        on_m=five(0.30),
    )
    assert sp.h1_verdict(points) == "keep"
    # two of five is not a majority
    short = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=[0.33, 0.33, 0.20, 0.20, 0.20],
        on_a=five(0.20),
        off_m=[0.43, 0.43, 0.30, 0.30, 0.30],
        on_m=five(0.30),
    )
    assert sp.h1_verdict(short) != "keep"


def test_h1_keep_needs_only_one_metric():
    # a' is in between; absolute M08 says gate on is 12 points lower at every tau
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.27),
        on_a=five(0.20),
        off_m=five(0.42),
        on_m=five(0.30),
    )
    assert sp.h1_verdict(points) == "keep"
    # exactly 10 points is not "more than 10"
    exact = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.30),
        on_a=five(0.20),
        off_m=five(0.3),
        on_m=five(0.3),
    )
    assert sp.h1_verdict(exact) != "keep"


def test_h1_open_in_between():
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.27),  # 7 points higher: not within 5, not more than 10
        on_a=five(0.20),
        off_m=five(0.37),
        on_m=five(0.30),
    )
    assert sp.h1_verdict(points) == "open"


def test_h1_open_when_the_two_metrics_disagree():
    base = {
        "off_hits": five(200),
        "on_hits": five(100),
        "on_a": five(0.20),
        "on_m": five(0.30),
    }
    # a' says adopt (3 points), absolute M08 says keep (13 points): the metrics disagree
    clash = h1_points(off_a=five(0.23), off_m=five(0.43), **base)
    assert sp.h1_verdict(clash) == "open"
    # a' says adopt, absolute M08 is in between (7 points): adopt needs both
    half = h1_points(off_a=five(0.23), off_m=five(0.37), **base)
    assert sp.h1_verdict(half) == "open"
    # the same clash the other way round
    other = h1_points(off_a=five(0.33), off_m=five(0.31), **base)
    assert sp.h1_verdict(other) == "open"


def test_h1_reads_only_eligible_configuration_4_points_at_common_taus():
    adopt = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.22),
        on_a=five(0.20),
        off_m=five(0.31),
        on_m=five(0.30),
    )
    noise = [
        # an exploratory gate-on run and a test run that would turn adopt into keep if they were read
        pt(
            "gate-on-explore",
            arm=ON_OFF,
            tau=0.90,
            hits=1,
            judged=0.0,
            corrected=0.0,
            m08=0.0,
        ),
        pt(
            "on-test",
            arm=ON_OFF,
            tau=0.80,
            hits=1,
            judged=0.0,
            corrected=0.0,
            m08=0.0,
            split="test",
        ),
        pt(
            "c3",
            config="3",
            arm=OFF_OFF,
            tau=0.80,
            hits=1,
            judged=0.9,
            corrected=0.9,
            m08=0.9,
        ),
        # an arm-off point at a tau the gate-on arm has no point for: not paired
        pt(
            "off-0.99",
            arm=OFF_OFF,
            tau=0.99,
            hits=1,
            judged=0.9,
            corrected=0.9,
            m08=0.9,
        ),
    ]
    assert sp.h1_verdict(adopt + noise) == "adopt"
    assert sp.h1_verdict(noise) == "open"  # nothing to compare


def test_h1_open_with_no_common_tau():
    only_off = [pt("off", arm=OFF_OFF, tau=0.80), pt("on", arm=ON_OFF, tau=0.90)]
    assert sp.h1_verdict(only_off) == "open"
    assert sp.h1_verdict([]) == "open"


def test_h1_a_tau_with_no_rate_counts_as_neither_within_nor_lower():
    off_a = [None, 0.22, 0.22, 0.22, 0.22]
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=off_a,
        on_a=five(0.20),
        off_m=five(0.31),
        on_m=five(0.30),
    )
    assert (
        sp.h1_verdict(points) == "adopt"
    )  # 4 of 5 are within 5 points: still a majority
    off_a = [None, None, None, 0.22, 0.22]
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=off_a,
        on_a=five(0.20),
        off_m=five(0.31),
        on_m=five(0.30),
    )
    assert sp.h1_verdict(points) == "open"  # 2 of 5


def test_h1_two_points_for_one_cell_is_an_error():
    points = h1_points(
        off_hits=five(200),
        on_hits=five(100),
        off_a=five(0.2),
        on_a=five(0.2),
        off_m=five(0.3),
        on_m=five(0.3),
    )
    points.append(pt("off-again", arm=OFF_OFF, tau=0.80))
    with pytest.raises(ValueError, match="one run per cell"):
        sp.h1_verdict(points)


# =================================================================================================
# 4 against 3' on the gold POLICY slice (ADR-034, Entry 11)
# =================================================================================================
def policy_slice(*, corrected, hit_rate, wilson, judged=None, consistent=True, n=40):
    return {
        "a_prime": {
            "n": n,
            "judged": {"rate": corrected if judged is None else judged},
            "corrected": corrected,
            "consistent": consistent,
        },
        "hit_rate": {"rate": hit_rate, "wilson95": wilson},
    }


def test_vs_3prime_beats_when_both_hold_delta_and_the_hit_rate_interval_is_wholly_above():
    four = policy_slice(corrected=0.03, hit_rate=0.55, wilson=[0.40, 0.69])
    three_p = policy_slice(
        corrected=0.04, hit_rate=0.25, wilson=[0.14, 0.40]
    )  # high end 0.40 = 4's low end
    assert sp.vs_3prime(four, three_p) == "null"  # touching is not wholly above
    three_p["hit_rate"]["wilson95"] = [0.14, 0.39]
    assert sp.vs_3prime(four, three_p) == "beats"


def test_vs_3prime_holds_where_3prime_cannot_when_only_4_holds_delta():
    four = policy_slice(corrected=0.04, hit_rate=0.30, wilson=[0.20, 0.43])
    three_p = policy_slice(
        corrected=0.12, hit_rate=0.60, wilson=[0.50, 0.70]
    )  # more hits, but above delta
    assert sp.vs_3prime(four, three_p) == "holds where 3′ cannot"


@pytest.mark.parametrize(
    "four, three_p",
    [
        # both hold delta and the intervals overlap
        (
            policy_slice(corrected=0.03, hit_rate=0.40, wilson=[0.30, 0.51]),
            policy_slice(corrected=0.02, hit_rate=0.35, wilson=[0.25, 0.46]),
        ),
        # neither holds delta
        (
            policy_slice(corrected=0.10, hit_rate=0.80, wilson=[0.70, 0.88]),
            policy_slice(corrected=0.09, hit_rate=0.10, wilson=[0.04, 0.23]),
        ),
        # only 3' holds delta
        (
            policy_slice(corrected=0.08, hit_rate=0.80, wilson=[0.70, 0.88]),
            policy_slice(corrected=0.02, hit_rate=0.10, wilson=[0.04, 0.23]),
        ),
        # 4 has no judged hit
        (
            policy_slice(
                corrected=None,
                hit_rate=0.0,
                wilson=[0.0, 0.1],
                judged=None,
                consistent=None,
                n=0,
            ),
            policy_slice(corrected=0.02, hit_rate=0.10, wilson=[0.04, 0.23]),
        ),
    ],
)
def test_vs_3prime_null_otherwise(four, three_p):
    assert sp.vs_3prime(four, three_p) == "null"


def test_vs_3prime_reads_the_judged_rate_when_the_correction_is_not_consistent():
    four = policy_slice(
        corrected=None, judged=0.04, consistent=False, hit_rate=0.5, wilson=[0.4, 0.6]
    )
    three_p = policy_slice(
        corrected=None, judged=0.10, consistent=False, hit_rate=0.5, wilson=[0.4, 0.6]
    )
    assert sp.vs_3prime(four, three_p) == "holds where 3′ cannot"


def test_h1_boundaries_are_exact_in_points_despite_float_noise():
    # 0.55 - 0.50 is 0.05000000000000004 in floats and 0.40 - 0.30 is 0.10000000000000003: both are read as
    # exactly 5 and exactly 10 points
    base = {"off_hits": five(200), "on_hits": five(100)}
    five_points = h1_points(off_a=five(0.55), on_a=five(0.50), off_m=five(0.55), on_m=five(0.50), **base)
    assert sp.h1_verdict(five_points) == "adopt"  # within 5 points includes 5
    ten_points = h1_points(off_a=five(0.40), on_a=five(0.30), off_m=five(0.40), on_m=five(0.30), **base)
    assert sp.h1_verdict(ten_points) == "open"  # lower by more than 10 does not include 10
    over = h1_points(off_a=five(0.41), on_a=five(0.30), off_m=five(0.41), on_m=five(0.30), **base)
    assert sp.h1_verdict(over) == "keep"


# =================================================================================================
# The command
# =================================================================================================
def _write_cell_run(root, run_id, *, config_id, gate, tau, wrong_hits):
    """A small judged run: one right MISS and ten hits on its entry, `wrong_hits` of them judged wrong, and
    one workload query each (all SPEC)."""
    import json

    import yaml

    run = root / run_id
    (run / "raw").mkdir(parents=True)
    (run / "judge").mkdir()
    manifest = {
        "run_id": run_id,
        "arms": {"config_id": config_id, "mutation": "off", "support_gate": gate, "mixed_lane": "off"},
        "cache": {"tau_run": tau},
        "workload": {"file": "data/workload-v1-validation.json"},
        "admissibility": {"admissible": True},
    }
    (run / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    rows = [("m", "MISS", "CORRECT", None)] + [
        (f"h{i}", "TIER2_HIT", "INCORRECT" if i < wrong_hits else "CORRECT", "m") for i in range(10)
    ]
    raw, judged = [], []
    for rid, cache, verdict, entry_miss in rows:
        raw.append(
            {"request_id": rid, "cache": cache, "answer_sha256": "a" * 64, "query_raw": f"q {rid}",
             "product_id": "product-p1", "entry_id": "e"}
        )
        judged.append(
            {"request_id": rid, "cache": cache, "qa_id": f"qa-{rid}", "verdict": verdict, "layer": None,
             "entry_miss_request_id": entry_miss}
        )
    (run / "raw" / "requests.jsonl").write_text("".join(json.dumps(x) + "\n" for x in raw))
    (run / "judge" / "records.jsonl").write_text("".join(json.dumps(x) + "\n" for x in judged))
    (run / "judge" / "summary.json").write_text(json.dumps({"rates_reportable": True}))


def _main_inputs(tmp_path):
    import json

    import noise_floor as nf

    pairs = (
        [("INCORRECT", "INCORRECT")] * 20 + [("INCORRECT", "CORRECT")] * 7
        + [("CORRECT", "INCORRECT")] * 7 + [("CORRECT", "CORRECT")] * 45
    )
    floor = tmp_path / "floor.json"
    floor.write_text(json.dumps({"hits": nf.floor_block(pairs)}))
    queries = [
        {"question": f"q {rid}", "product_id": "product-p1", "doc_ids": ["product-p1"], "stratum": "A",
         "probe_kind": None, "qa_id": f"qa-{rid}"}
        for rid in ["m"] + [f"h{i}" for i in range(10)]
    ]
    workload = tmp_path / "workload.json"
    workload.write_text(json.dumps(queries))
    return ["--floor", str(floor), "--workload", str(workload), "--results-dir", str(tmp_path / "results")]


def test_main_prints_the_verdict_the_choice_the_frontier_and_the_refusals(tmp_path, capsys):
    root = tmp_path / "results"
    _write_cell_run(root, "off-85", config_id=4, gate="off", tau=0.85, wrong_hits=0)
    _write_cell_run(root, "on-85", config_id=4, gate="on", tau=0.85, wrong_hits=0)
    _write_cell_run(root, "off-90-explore", config_id=4, gate="off", tau=0.90, wrong_hits=0)
    lines = []
    code = sp.main(["off-85", "on-85", "off-90-explore", *_main_inputs(tmp_path)], log=lines.append)
    text = "\n".join(lines)
    assert code == 0
    assert "H1 verdict:" in text
    assert "configuration 4: holds δ" in text  # no wrong hit anywhere: every eligible point holds
    assert "second row (δ 0.035)" in text
    assert "refused: off-90-explore" in text and "-explore" in text


def test_main_stops_on_a_missing_run_and_on_two_runs_for_one_cell(tmp_path, capsys):
    root = tmp_path / "results"
    _write_cell_run(root, "a", config_id=4, gate="off", tau=0.85, wrong_hits=0)
    _write_cell_run(root, "b", config_id=4, gate="off", tau=0.85, wrong_hits=1)
    _write_cell_run(root, "c", config_id=4, gate="on", tau=0.85, wrong_hits=0)
    assert sp.main(["nope", *_main_inputs(tmp_path)]) == 1
    assert "select-point FAILED" in capsys.readouterr().err
    assert sp.main(["a", "b", "c", *_main_inputs(tmp_path)]) == 1
    assert "one run per cell" in capsys.readouterr().err
