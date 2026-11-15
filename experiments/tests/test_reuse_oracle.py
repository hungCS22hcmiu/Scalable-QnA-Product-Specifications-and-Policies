"""Item 6.1, review change 1 (docs/work/2026-11-14-sweep-preregistration/design.md, 3.10): M22, the reuse oracle.

One test per clause of the design: the first record of a key is should-miss and the second should-hit; the same
cluster on another product is should-miss; an earlier record that was not served seeds nothing; `ts` order wins over
file order; the counts, the rates and the Wilson bounds; `FM` by cause, null included; the label false-hit split; the
join stops on no match and on two matches; the as-run goldens on two real runs.

Fixture runs are built in `tmp_path` and hold only `raw/requests.jsonl`: the oracle reads no verdict, so a run
folder with no `judge/` is enough. No Ollama, no Redis, no network.
"""

import json
import math
from pathlib import Path

import point_metrics as pm
import pytest
import reuse_oracle as ro

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "results"
OFF = RESULTS / "2026-11-14T01-43-29_cfg4_scope-off"
GATE_ON = RESULTS / "2026-11-15T01-25-39_cfg4_gate-on-explore"
VALIDATION = ROOT / "data" / "workload-v1-validation.json"


def wilson(k, n, z=1.96):
    """R8's formula, written out again here so the test does not lean on the code under test."""
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


# =================================================================================================
# Fixtures
# =================================================================================================
def rec(rid, ts, cache, q, product="p1", *, lane="SPEC", cause=None, entry=None):
    """A request record, cut to the fields the oracle reads."""
    return {
        "request_id": rid, "ts": ts, "cache": cache, "query_raw": q, "product_id": product,
        "query_lane": lane, "refusal_cause": cause, "entry_id": entry,
        "answer_sha256": "a" * 64 if cache in ("MISS", "TIER1_HIT", "TIER2_HIT") else "",
    }  # fmt: skip


def at(second):
    """A `ts` in the gateway's format, `second` seconds after a fixed start."""
    return f"2026-11-14T10:00:{second:02d}.000000Z"


def write_run(root, run_id, records):
    run = Path(root) / run_id
    (run / "raw").mkdir(parents=True)
    (run / "raw" / "requests.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records)
    )
    return run


def query(q, cluster, product="p1", stratum="A"):
    return {
        "question": q,
        "product_id": product,
        "cluster_id": cluster,
        "stratum": stratum,
    }


def write_workload(root, queries):
    path = Path(root) / "workload.json"
    path.write_text(json.dumps(queries))
    return path


def should_hit(result_rows):
    return {r["request_id"]: r["should_hit"] for r in result_rows}


def rows(records, queries):
    return ro.rows_of(records, queries)[0]


# =================================================================================================
# The oracle's rules
# =================================================================================================
def test_the_first_record_of_a_key_should_miss_and_the_second_should_hit():
    queries = [query("a1", "cA"), query("a2", "cA"), query("b1", "cB")]
    records = [
        rec("r1", at(1), "MISS", "a1", entry="e1"),
        rec("r2", at(2), "TIER2_HIT", "a2", entry="e1"),
        rec("r3", at(3), "MISS", "b1", entry="e2"),
    ]
    assert should_hit(rows(records, queries)) == {"r1": False, "r2": True, "r3": False}


def test_a_second_record_of_a_key_should_hit_even_when_it_missed():
    queries = [query("a1", "cA"), query("a2", "cA")]
    records = [
        rec("r1", at(1), "MISS", "a1", entry="e1"),
        rec("r2", at(2), "MISS", "a2", entry="e2"),
    ]
    assert should_hit(rows(records, queries)) == {"r1": False, "r2": True}


def test_the_same_cluster_on_another_product_should_miss():
    queries = [query("a1", "cA", "p1"), query("a3", "cA", "p2")]
    records = [
        rec("r1", at(1), "MISS", "a1", "p1", entry="e1"),
        rec("r2", at(2), "MISS", "a3", "p2", entry="e2"),
    ]
    assert should_hit(rows(records, queries)) == {"r1": False, "r2": False}
    # in both lanes: a POLICY-lane record is read the same way
    lanes = [dict(r, query_lane="POLICY") for r in records]
    assert should_hit(rows(lanes, queries)) == {"r1": False, "r2": False}


def test_an_earlier_record_that_was_not_served_seeds_nothing():
    queries = [query("a1", "cA"), query("a2", "cA")]
    records = [
        rec("shed", at(1), "SHED", "a1"),
        rec("failed", at(2), "GENERATION_FAILED", "a1"),
        rec("r2", at(3), "MISS", "a2", entry="e1"),
    ]
    out, not_served = ro.rows_of(records, queries)
    assert should_hit(out) == {"r2": False}  # the cluster was never served before r2
    assert dict(not_served) == {"SHED": 1, "GENERATION_FAILED": 1}  # counted beside
    # a record that was not served needs no workload query
    unknown = [
        rec("shed", at(1), "SHED", "no such question"),
        rec("r2", at(2), "MISS", "a2", entry="e1"),
    ]
    assert should_hit(rows(unknown, queries)) == {"r2": False}


def test_ts_order_wins_over_file_order():
    queries = [query("a1", "cA"), query("a2", "cA")]
    # r2 is written first in the file but happened second
    records = [
        rec("r2", at(2), "TIER2_HIT", "a2", entry="e1"),
        rec("r1", at(1), "MISS", "a1", entry="e1"),
    ]
    out = rows(records, queries)
    assert [r["request_id"] for r in out] == ["r1", "r2"]
    assert should_hit(out) == {"r1": False, "r2": True}


def test_ts_is_read_as_a_time_not_as_text():
    # Go trims trailing zeros, so the fraction has a varying length: as text "…43.45Z" sorts after "…43.451436Z"
    queries = [query("a1", "cA"), query("a2", "cA")]
    records = [
        rec("r2", "2026-11-14T10:00:43.451436Z", "TIER2_HIT", "a2", entry="e1"),
        rec("r1", "2026-11-14T10:00:43.45Z", "MISS", "a1", entry="e1"),
    ]
    assert should_hit(rows(records, queries)) == {"r1": False, "r2": True}
    # a record with no readable ts stops, naming the record
    broken = [dict(records[1], ts=None)]
    with pytest.raises(pm.PointError, match="r1.*ts"):
        rows(broken, queries)
    with pytest.raises(pm.PointError, match="r1.*ts"):
        rows([{k: v for k, v in records[1].items() if k != "ts"}], queries)


def test_two_records_with_one_ts_keep_their_file_order():
    queries = [query("a1", "cA"), query("a2", "cA")]
    records = [
        rec("first", at(1), "MISS", "a1", entry="e1"),
        rec("second", at(1), "MISS", "a2", entry="e2"),
    ]
    assert should_hit(rows(records, queries)) == {"first": False, "second": True}


# =================================================================================================
# The join
# =================================================================================================
def test_a_served_record_with_no_workload_query_stops_naming_it():
    with pytest.raises(pm.PointError, match="r1.*0 workload queries"):
        rows(
            [rec("r1", at(1), "MISS", "unknown question", entry="e1")],
            [query("a1", "cA")],
        )


def test_a_served_record_with_two_workload_queries_stops():
    queries = [query("a1", "cA"), query("a1", "cB")]  # one (question, product) twice
    with pytest.raises(pm.PointError, match="r1.*2 workload queries"):
        rows([rec("r1", at(1), "MISS", "a1", entry="e1")], queries)


def test_the_join_is_by_question_and_product():
    # one question text on two products: each record gets its own query and cluster
    queries = [query("same words", "cA", "p1"), query("same words", "cB", "p2")]
    records = [
        rec("r1", at(1), "MISS", "same words", "p1", entry="e1"),
        rec("r2", at(2), "MISS", "same words", "p2", entry="e2"),
    ]
    assert should_hit(rows(records, queries)) == {"r1": False, "r2": False}


# =================================================================================================
# The counts, the rates and the check line
# =================================================================================================
def counted_fixture(tmp_path):
    """Ten served records (and the cause, lane and stratum of each) with hand-counted results:
    n 10; S 5 (r2 r3 r5 r6 r10); H 4 (r2 r7 r9 r10); TP 2 (r2 r10); FM 3 (r3 SIMILARITY, r5 SUPPORT, r6 null);
    label false hits 2 (r7: the entry was written for another cluster of the same product; r9: for another
    product); H - S = -1."""
    queries = [
        query("a1", "cA"), query("a2", "cA"), query("a3", "cA"), query("a4", "cA"),
        query("b1", "cB", stratum="B-within"), query("b2", "cB", stratum="B-within"),
        query("b3", "cB", stratum="B-within"),
        query("c1", "cC", stratum="C"),
        query("d1", "cD", "p1"), query("d2", "cD", "p2"),
    ]  # fmt: skip
    records = [
        rec("r1", at(1), "MISS", "a1", entry="e1"),
        rec("r2", at(2), "TIER2_HIT", "a2", entry="e1"),
        rec("r3", at(3), "MISS", "a3", cause="SIMILARITY", entry="e3"),
        rec("r4", at(4), "MISS", "b1", lane="POLICY", entry="e4"),
        rec("r5", at(5), "MISS", "b2", lane="POLICY", cause="SUPPORT", entry="e5"),
        rec("r6", at(6), "MISS", "b3", lane="POLICY", cause=None, entry="e6"),
        rec(
            "r7", at(7), "TIER2_HIT", "c1", entry="e1"
        ),  # cluster cC served from cA's entry: same product
        rec("r8", at(8), "MISS", "d1", "p1", entry="e8"),
        rec(
            "r9", at(9), "TIER2_HIT", "d2", "p2", entry="e8"
        ),  # cluster cD on p2 served from p1's entry
        rec("r10", at(10), "TIER2_HIT", "a4", entry="e1"),
    ]
    return write_run(tmp_path, "counted", records), write_workload(tmp_path, queries)


def test_the_counts_over_the_run(tmp_path):
    out = ro.oracle(*counted_fixture(tmp_path))
    a = out["all"]
    assert (a["n"], a["S"], a["H"], a["TP"]) == (10, 5, 4, 2)
    assert a["FM"]["total"] == 3
    assert a["label_false_hits"] == {
        "total": 2,
        "same_product_other_cluster": 1,
        "other_product": 1,
    }
    assert a["H_minus_S"] == -1
    assert out["join"] == {"served": 10, "joined": 10}
    assert out["not_served"] == {"count": 0, "by_cache": {}}
    # H - S is the label false hits minus the false misses, which is why h above rho needs label false hits
    assert a["H_minus_S"] == a["label_false_hits"]["total"] - a["FM"]["total"]


def test_the_rates_and_their_wilson_bounds(tmp_path):
    a = ro.oracle(*counted_fixture(tmp_path))["all"]
    for name, (k, n) in {
        "rho": (5, 10),
        "h": (4, 10),
        "recall": (2, 5),
        "precision": (2, 4),
    }.items():
        assert (a[name]["k"], a[name]["n"]) == (k, n), name
        assert a[name]["rate"] == round(k / n, 4), name
        assert a[name]["wilson95"] == wilson(k, n), name
    assert a["recall"]["wilson95"] == [0.1176, 0.7693]  # 2 of 5, by hand


def test_a_rate_with_no_denominator_is_null(tmp_path):
    out = ro.oracle(*counted_fixture(tmp_path))
    policy = out["by_lane"]["POLICY"]  # three MISSes, no hit
    assert (policy["H"], policy["TP"]) == (0, 0)
    assert policy["precision"] == {"k": 0, "n": 0, "rate": None, "wilson95": None}
    assert policy["recall"]["rate"] == 0.0 and policy["recall"]["n"] == 2
    stratum_c = out["by_stratum"]["C"]  # one should-miss hit: S is 0, so recall is null
    assert stratum_c["recall"] == {"k": 0, "n": 0, "rate": None, "wilson95": None}
    assert stratum_c["precision"]["rate"] == 0.0


def test_false_misses_are_counted_by_the_logged_cause_with_null_as_its_own_value(
    tmp_path,
):
    fm = ro.oracle(*counted_fixture(tmp_path))["all"]["FM"]
    assert fm == {
        "total": 3,
        "by_refusal_cause": {"SIMILARITY": 1, "SUPPORT": 1, "null": 1},
    }
    # a should-hit hit is not a false miss, whatever its cause field says
    queries = [query("a1", "cA"), query("a2", "cA")]
    records = [
        rec("r1", at(1), "MISS", "a1", entry="e1"),
        rec("r2", at(2), "TIER2_HIT", "a2", cause="NONE", entry="e1"),
    ]
    out = ro.oracle(
        write_run(tmp_path, "tp", records), write_workload(tmp_path, queries)
    )
    assert out["all"]["FM"] == {"total": 0, "by_refusal_cause": {}}
    assert out["all"]["TP"] == 1


def test_label_false_hits_split_into_same_product_and_another_product(tmp_path):
    out = ro.oracle(*counted_fixture(tmp_path))
    split = {r["request_id"]: r["false_hit_kind"] for r in rows_for(tmp_path)}
    assert split["r7"] == "same_product_other_cluster"
    assert split["r9"] == "other_product"
    assert out["all"]["label_false_hits"]["other_product"] == 1


def rows_for(tmp_path):
    """The rows of the counted fixture."""
    run = Path(tmp_path) / "counted" / "raw" / "requests.jsonl"
    records = [json.loads(line) for line in run.read_text().splitlines()]
    return ro.rows_of(
        records, json.loads((Path(tmp_path) / "workload.json").read_text())
    )[0]


def test_the_entry_of_a_label_false_hit_is_the_miss_that_wrote_it(tmp_path):
    # the leader wrote the entry for p2; a later coalesced follower of the same entry is on p1 (so the readings
    # differ) and must not win. The hit is on p2 for another cluster: same product as the leader.
    queries = [query("a1", "cA", "p2"), query("a1f", "cA", "p1"), query("z1", "cZ", "p2")]
    leader = rec("r1", at(1), "MISS", "a1", "p2", entry="e1")
    follower = dict(rec("r2", at(2), "MISS", "a1f", "p1", entry="e1"), coalesced=True)
    hit = rec("r3", at(3), "TIER2_HIT", "z1", "p2", entry="e1")
    out = ro.oracle(write_run(tmp_path, "coalesced", [leader, follower, hit]), write_workload(tmp_path, queries))
    assert out["all"]["label_false_hits"] == {"total": 1, "same_product_other_cluster": 1, "other_product": 0}


def test_a_coalesced_follower_that_is_earlier_does_not_replace_the_leader(tmp_path):
    # R7: the entry's MISS is the leader when coalesced followers share the entry, not the first MISS in time.
    # Here the follower (another product, so the two readings differ) is logged first.
    queries = [query("f1", "cF", "p2"), query("a1", "cA", "p1"), query("z1", "cZ", "p2")]
    follower = dict(rec("r1", at(1), "MISS", "f1", "p2", entry="e1"), coalesced=True)
    leader = rec("r2", at(2), "MISS", "a1", "p1", entry="e1")
    hit = rec("r3", at(3), "TIER2_HIT", "z1", "p2", entry="e1")
    out = ro.oracle(write_run(tmp_path, "leader", [follower, leader, hit]), write_workload(tmp_path, queries))
    assert out["all"]["label_false_hits"] == {"total": 1, "same_product_other_cluster": 0, "other_product": 1}


def test_a_label_false_hit_whose_entry_has_no_miss_in_the_run_stops(tmp_path):
    queries = [query("a1", "cA")]
    with pytest.raises(pm.PointError, match="r1.*no MISS in the run wrote its entry"):
        ro.oracle(
            write_run(
                tmp_path,
                "orphan",
                [rec("r1", at(1), "TIER2_HIT", "a1", entry="e-gone")],
            ),
            write_workload(tmp_path, queries),
        )


def test_the_counts_per_lane_and_per_stratum(tmp_path):
    out = ro.oracle(*counted_fixture(tmp_path))
    spec, policy = out["by_lane"]["SPEC"], out["by_lane"]["POLICY"]
    assert (spec["n"], spec["S"], spec["H"], spec["TP"], spec["FM"]["total"]) == (
        7,
        3,
        4,
        2,
        1,
    )
    assert spec["label_false_hits"]["total"] == 2
    assert (
        policy["n"],
        policy["S"],
        policy["H"],
        policy["TP"],
        policy["FM"]["total"],
    ) == (3, 2, 0, 0, 2)
    assert policy["FM"]["by_refusal_cause"] == {"SUPPORT": 1, "null": 1}
    assert set(out["by_lane"]) == {"SPEC", "POLICY"}
    by = out["by_stratum"]
    assert set(by) == {"A", "B-within", "C"}
    assert (by["A"]["n"], by["A"]["S"], by["A"]["H"], by["A"]["TP"]) == (6, 3, 3, 2)
    assert by["A"]["label_false_hits"] == {
        "total": 1,
        "same_product_other_cluster": 0,
        "other_product": 1,
    }
    assert (by["B-within"]["n"], by["B-within"]["S"], by["B-within"]["H"]) == (3, 2, 0)
    assert (by["C"]["n"], by["C"]["S"], by["C"]["H"]) == (1, 0, 1)
    # the groups partition the run
    for groups in (out["by_lane"], out["by_stratum"]):
        assert sum(g["n"] for g in groups.values()) == out["all"]["n"]


def test_a_record_with_no_lane_is_counted_under_null(tmp_path):
    queries = [query("a1", "cA")]
    record = dict(rec("r1", at(1), "MISS", "a1", entry="e1"), query_lane=None)
    out = ro.oracle(
        write_run(tmp_path, "nolane", [record]), write_workload(tmp_path, queries)
    )
    assert set(out["by_lane"]) == {"null"}


def test_main_prints_json_and_writes_nothing(tmp_path, capsys):
    run, workload = counted_fixture(tmp_path)
    before = sorted(p.name for p in Path(tmp_path).rglob("*"))
    assert (
        ro.main(
            [
                "--run-id",
                run.name,
                "--workload",
                str(workload),
                "--results-dir",
                str(tmp_path),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["all"]["S"] == 5
    assert sorted(p.name for p in Path(tmp_path).rglob("*")) == before
    assert (
        ro.main(
            [
                "--run-id",
                "nope",
                "--workload",
                str(workload),
                "--results-dir",
                str(tmp_path),
            ]
        )
        == 1
    )
    assert "reuse-oracle FAILED" in capsys.readouterr().err
    with pytest.raises(SystemExit):  # both arguments are required
        ro.main(["--run-id", run.name])


# =================================================================================================
# The goldens: the main session's own count, separate code, 2026-11-15 (citable: no)
# =================================================================================================
def headline(out):
    a = out["all"]
    return (
        a["n"],
        a["S"],
        a["H"],
        a["TP"],
        a["FM"]["total"],
        a["label_false_hits"]["total"],
    )


@pytest.mark.skipif(
    not (OFF / "raw").is_dir(), reason="the arm-off run's raw/ is absent (gitignored)"
)
def test_the_arm_off_run_gives_the_golden_counts():
    out = ro.oracle(OFF, VALIDATION)
    assert headline(out) == (606, 232, 180, 147, 85, 33)
    assert out["join"] == {"served": 606, "joined": 606}


@pytest.mark.skipif(
    not (GATE_ON / "raw").is_dir(),
    reason="the gate-on run's raw/ is absent (gitignored)",
)
def test_the_gate_on_run_gives_the_golden_counts():
    assert headline(ro.oracle(GATE_ON, VALIDATION)) == (606, 232, 96, 76, 156, 20)
