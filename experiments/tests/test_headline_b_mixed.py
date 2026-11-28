"""Item 6.2, design.md D2: the description of MIXED. It decides nothing, so its tests pin only what could mislead:
an arm paired with the other arm at another tau, a missing arm shown as a difference, a wrong sign, and lane
counts taken from the wrong slice. Hand-made dicts only: no files, no model, no real run."""

import headline_b as hb
import pytest
from test_headline_b import ON_OFF, pt, read_out, slice_of
from test_headline_b import reading as reading_fixture

ON_ON = ("on", "on")
WORKLOAD = [
    {"question": "q-spec", "product_id": "p", "doc_ids": ["product-a"]},
    {"question": "q-pol", "product_id": "p", "doc_ids": ["policy-a"]},
    {"question": "q-mix", "product_id": "p", "doc_ids": ["product-a", "policy-a"]},
]


def raw(question, lane, i):
    return {
        "request_id": f"r{i}",
        "query_raw": question,
        "product_id": "p",
        "query_lane": lane,
    }


RAW = [
    raw("q-spec", "SPEC", 1),
    raw("q-pol", "MIXED", 2),
    raw("q-mix", "MIXED", 3),
    raw("q-mix", "MIXED", 4),
    raw("q-spec", "MIXED", 5),
]


def point(run_id, arm, tau, hits, corrected, slice_hits, slice_corrected):
    p = pt(run_id, arm=arm, tau=tau, hits=hits, corrected=corrected)
    p["slices"] = {"MIXED": slice_of(slice_hits, slice_corrected)}
    return p


def points():
    return [
        point("off-86", ON_OFF, 0.86, 100, 0.03, 40, 0.04),
        point("on-86", ON_ON, 0.86, 150, 0.05, 60, 0.08),
        point("off-88", ON_OFF, 0.88, 90, 0.02, 30, 0.03),
    ]


def describe(pts):
    return hb.describe_mixed(pts, {p["run_id"]: RAW for p in pts}, WORKLOAD)


def text(pts):
    return "\n".join(describe(pts))


def test_the_heading_says_validation_and_decides_nothing():
    assert describe(points())[0] == "MIXED, described (validation, decides nothing)"
    assert describe([])[0] == hb.MIXED_HEADING


def test_the_arms_are_paired_by_tau_and_a_shuffled_input_gives_the_same_text():
    base = describe(points())
    for order in ([2, 0, 1], [1, 2, 0], [2, 1, 0]):
        assert describe([points()[i] for i in order]) == base


def test_an_arm_is_never_paired_with_the_other_arm_at_another_tau():
    pairs = hb.mixed_points(points())
    assert set(pairs) == {0.86, 0.88}
    assert set(pairs[0.86]) == {"off", "on"} and set(pairs[0.88]) == {"off"}


def test_a_tau_with_one_arm_prints_missing_and_no_difference():
    lines = describe(points())
    at88 = lines[lines.index("  tau 0.88") :]
    joined = "\n".join(at88)
    assert "MIXED on: missing" in joined and "not paired" in joined
    assert "points" not in joined
    only_on = "\n".join(describe([points()[1]]))
    assert "MIXED off: missing" in only_on and "points" not in only_on


def test_on_minus_off_is_in_points_for_the_run_and_the_slice_with_the_right_sign():
    line = [x for x in describe(points()) if "on minus off: run" in x]
    assert len(line) == 1
    # hit rate of the run: 150/400 - 100/400 = +12.5 points; a': 0.05 - 0.03 = +2.0; slice a': 0.08 - 0.04 = +4.0
    assert "run hit rate +12.5 points" in line[0]
    assert "run a' +2.0 points" in line[0]
    assert "slice hit rate +10.0 points" in line[0]  # 60/200 - 40/200
    assert "slice a' +4.0 points" in line[0]
    swapped = hb.describe_mixed(
        [points()[1], points()[0]], {"off-86": RAW, "on-86": RAW}, WORKLOAD
    )
    assert swapped == describe(points()[:2])


def test_a_rate_that_does_not_exist_gives_none_not_a_number():
    pts = points()
    pts[0]["a_prime"]["n"] = 0
    pts[0]["a_prime"]["corrected"] = None
    assert "run a' none" in text(pts)


def test_the_mixed_lane_requests_are_counted_by_gold_slice():
    # MIXED-lane requests: q-pol (POLICY) x1, q-mix (MIXED) x2, q-spec (SPEC) x1; the SPEC-lane one is not counted
    assert (
        "requests in the MIXED lane, by gold slice: SPEC 1, POLICY 1, MIXED 2"
        in text(points())
    )


def test_a_request_with_no_workload_match_stops_the_description():
    pts = points()
    with pytest.raises(Exception, match="workload queries match"):
        hb.describe_mixed(
            pts, {p["run_id"]: [raw("unknown", "MIXED", 9)] for p in pts}, WORKLOAD
        )


def test_other_arms_and_configurations_are_left_out():
    extra = [
        pt("x1", arm=("off", "off")),
        pt("x2", config="3", arm=("off", "off")),
        pt("x3", arm=ON_OFF, tau=0.9),
    ]
    extra[2]["config"] = "3"
    assert set(hb.mixed_points([*points(), *extra])) == {0.86, 0.88}


def test_two_runs_of_one_arm_at_one_tau_stop_it():
    with pytest.raises(hb.HeadlineError, match="one run per cell"):
        hb.mixed_points([*points(), point("dup", ON_OFF, 0.86, 1, 0.01, 1, 0.01)])


reading = reading_fixture


def test_read_prints_the_description_last_after_every_older_line(reading):
    args, _, _ = reading
    _, lines = read_out(args)
    assert hb.MIXED_HEADING in lines
    after = lines[lines.index(hb.MIXED_HEADING) :]
    assert not any("Readings at" in x for x in after)
    assert any(
        "Readings at the 3.5 % row" in x for x in lines[: lines.index(hb.MIXED_HEADING)]
    )
