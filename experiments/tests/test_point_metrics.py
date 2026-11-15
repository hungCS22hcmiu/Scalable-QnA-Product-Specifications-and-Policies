"""Item 6.1 (docs/work/2026-11-14-sweep-preregistration/design.md): the per-run metrics of `point_metrics`.

Done condition 5, one test per clause, on fixture run folders built in `tmp_path`: a' counts exactly as ADR-032
says; absolute M08's corrected value is `noise_floor.corrected_rate` on ADR-026's worked value; `UNPARSED` leaves
the numerator and the denominator alike; a Tier-1 hit and a hit whose `entry_id` a later MISS rewrote are charged
to the entry their judge record names; the corrected a' is 0.1507 on 18 / 74 / 88; `point` on the cost run gives
22 / 80 / 94 and 0.1971; `paired_b` pairs by `qa_id`. Then the slice join (done condition 11) and the fields
`select_point` reads.

No Ollama, no Redis, no network. Only the cost-run test reads `experiments/results/`.
"""

import json
from pathlib import Path

import noise_floor as nf
import point_metrics as pm
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CR = ROOT / "experiments" / "results" / "2026-11-01T21-17-56_cfg4_judgecost"
SHA = "a" * 64


def real_floor():
    """The shape of the cost run's floor: false alarm 7/52, miss 7/27 (ADR-026)."""
    pairs = (
        [("INCORRECT", "INCORRECT")] * 20
        + [("INCORRECT", "CORRECT")] * 7
        + [("CORRECT", "INCORRECT")] * 7
        + [("CORRECT", "CORRECT")] * 45
    )
    return nf.floor_block(pairs)


FLOOR = real_floor()


# =================================================================================================
# A fixture run
# =================================================================================================
def miss(rid, verdict, entry, *, qa=None, q=None, product="product-p1"):
    return {
        "id": rid,
        "cache": "MISS",
        "verdict": verdict,
        "entry": entry,
        "qa": qa or f"qa-{rid}",
        "q": q or f"question {rid}",
        "product": product,
        "entry_miss": None,
    }


def hit(
    rid,
    verdict,
    entry_miss,
    *,
    cache="TIER2_HIT",
    entry="e-shared",
    qa=None,
    q=None,
    product="product-p1",
):
    return {
        "id": rid,
        "cache": cache,
        "verdict": verdict,
        "entry": entry,
        "qa": qa or f"qa-{rid}",
        "q": q or f"question {rid}",
        "product": product,
        "entry_miss": entry_miss,
    }


def layer_of(row, by_id):
    """The judge's rule for a layer, without the retrieval layer (no retrieval is in the fixture)."""
    if row["verdict"] != "INCORRECT":
        return None
    if row["cache"] == "MISS":
        return "generation"
    entry_verdict = by_id[row["entry_miss"]]["verdict"]
    return {"INCORRECT": "inherited", "CORRECT": "reuse"}.get(
        entry_verdict, "undecided"
    )


def write_run(
    root,
    run_id,
    rows,
    *,
    config_id=4,
    gate="off",
    mixed="off",
    tau=0.85,
    workload_file="data/workload-v1-validation.json",
    admissible=True,
    reportable=True,
):
    """A run folder: manifest.yaml, raw/requests.jsonl, judge/records.jsonl and judge/summary.json."""
    run_dir = Path(root) / run_id
    (run_dir / "raw").mkdir(parents=True)
    (run_dir / "judge").mkdir()
    manifest = {
        "manifest_version": 1,
        "run_id": run_id,
        "arms": {
            "config_id": config_id,
            "mutation": "off",
            "support_gate": gate,
            "mixed_lane": mixed,
        },
        "cache": {"tau_run": tau},
        "workload": {"file": workload_file, "sha256": "w" * 64},
        "admissibility": {"admissible": admissible},
    }
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    by_id = {r["id"]: r for r in rows}
    raw, judged = [], []
    for r in rows:
        raw.append(
            {
                "request_id": r["id"],
                "cache": r["cache"],
                "answer_sha256": SHA,
                "query_raw": r["q"],
                "product_id": r["product"],
                "entry_id": r["entry"],
            }
        )
        judged.append(
            {
                "request_id": r["id"],
                "cache": r["cache"],
                "qa_id": r["qa"],
                "verdict": r["verdict"],
                "layer": layer_of(r, by_id),
                "entry_miss_request_id": r["entry_miss"],
            }
        )
    (run_dir / "raw" / "requests.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in raw)
    )
    (run_dir / "judge" / "records.jsonl").write_text(
        "".join(json.dumps(x) + "\n" for x in judged)
    )
    (run_dir / "judge" / "summary.json").write_text(
        json.dumps({"rates_reportable": reportable})
    )
    return run_dir


def base_rows():
    """Three entries (CORRECT, INCORRECT, UNPARSED MISS) and the hits on them. Expected by ADR-032:
    n = 6 (h1 h2 h3 h4 h5 h7), E = 4 (h1 h2 h5 h7), k' = 3 (h1 h5 h7); absolute M08 k = 4 (h1 h3 h5 h7)."""
    return [
        miss("m1", "CORRECT", "e1"),
        miss("m2", "INCORRECT", "e2"),
        miss("m3", "UNPARSED", "e3"),
        hit("h1", "INCORRECT", "m1"),  # entry right, hit wrong: in E, counts in k'
        hit("h2", "CORRECT", "m1"),  # in E
        hit(
            "h3", "INCORRECT", "m2"
        ),  # entry wrong: wrong hit, but not in E (an inherited error)
        hit("h4", "CORRECT", "m2"),  # entry wrong, hit right: not in E
        hit("h5", "INCORRECT", "m3"),  # entry's MISS UNPARSED: in E, counted as right
        hit("h6", "UNPARSED", "m1"),  # an UNPARSED hit leaves n
        hit(
            "h7", "INCORRECT", "m1", cache="TIER1_HIT"
        ),  # a Tier-1 hit is charged to the entry it copies
    ]


# =================================================================================================
# a' (ADR-032)
# =================================================================================================
def test_a_prime_counts_exactly_as_adr_032_says(tmp_path):
    run = write_run(tmp_path, "r", base_rows())
    a = pm.point(run, FLOOR)["a_prime"]
    assert (a["k_prime"], a["E"], a["n"]) == (3, 4, 6)
    assert (
        a["judged"]["k"] == 3 and a["judged"]["n"] == 6 and a["judged"]["rate"] == 0.5
    )
    assert a["entry_miss_unparsed"] == 1  # h5
    within = nf.corrected_rate(3, 4, FLOOR)  # ADR-026's method inside E ...
    assert a["within_E"] == within
    assert a["corrected"] == round(
        within["corrected"] * 4 / 6, 4
    )  # ... then scaled by |E| / n
    assert a["interval"] == [round(x * 4 / 6, 4) for x in within["interval"]]
    assert a["consistent"] is within["consistent"]


def test_a_prime_is_not_the_absolute_rate_or_the_reuse_layer_alone(tmp_path):
    point = pm.point(write_run(tmp_path, "r", base_rows()), FLOOR)
    m08 = point["m08"]
    assert (m08["k"], m08["n"]) == (4, 6)  # h1 h3 h5 h7 of the six judged hits
    assert (
        point["a_prime"]["k_prime"] != m08["k"]
    )  # h3, an inherited error, is not in a'
    assert m08["layers"] == {"retrieval": 0, "inherited": 1, "reuse": 2, "undecided": 1}
    # h5's entry is UNPARSED, so the judge calls h5 'undecided'; a' still charges it (conservative)
    assert sum(m08["layers"].values()) == m08["k"]


def test_unparsed_leaves_numerator_and_denominator_alike(tmp_path):
    plain = pm.point(write_run(tmp_path, "plain", base_rows()), FLOOR)
    more = base_rows() + [
        hit("u1", "UNPARSED", "m1"),
        hit("u2", "UNPARSED", "m2"),
        hit("u3", "UNPARSED", "m3", cache="TIER1_HIT"),
        miss("m4", "UNPARSED", "e4"),
    ]
    extra = pm.point(write_run(tmp_path, "extra", more), FLOOR)
    for block in ("a_prime", "m08"):
        for key in ("n", "k", "k_prime", "E"):
            assert extra[block].get(key) == plain[block].get(key)
    assert extra["a_prime"]["corrected"] == plain["a_prime"]["corrected"]
    assert extra["m08"]["corrected"] == plain["m08"]["corrected"]
    assert extra["unparsed"] == {
        "hits": plain["unparsed"]["hits"] + 3,
        "misses": plain["unparsed"]["misses"] + 1,
    }
    assert extra["m20"] == plain["m20"]  # the UNPARSED MISS is in neither side of M20
    assert extra["verdicts"]["UNPARSED"] == plain["verdicts"]["UNPARSED"] + 4


def test_a_tier1_hit_and_a_rewritten_entry_are_charged_to_the_entry_the_judge_record_names(
    tmp_path,
):
    rows = [
        miss("m1", "CORRECT", "e1"),
        miss(
            "m2", "INCORRECT", "e1"
        ),  # a later MISS rewrote entry e1; found by entry_id it would be this one
        hit(
            "h-t2", "INCORRECT", "m1", entry="e1"
        ),  # the record names m1: the entry is right, so in E
        hit(
            "h-t1", "INCORRECT", "m1", cache="TIER1_HIT", entry="e1"
        ),  # a Tier-1 hit has the same entry
        hit(
            "h-wrong-entry", "INCORRECT", "m2", entry="e1"
        ),  # the record names m2: not in E
    ]
    a = pm.point(write_run(tmp_path, "r", rows), FLOOR)["a_prime"]
    assert (a["k_prime"], a["E"], a["n"]) == (2, 2, 3)


def test_a_hit_that_names_no_entry_miss_stops_the_run(tmp_path):
    rows = [miss("m1", "CORRECT", "e1"), hit("h1", "CORRECT", None)]
    with pytest.raises(pm.PointError, match="h1.*names no entry MISS"):
        pm.point(write_run(tmp_path, "r", rows), FLOOR)
    rows = [miss("m1", "CORRECT", "e1"), hit("h1", "CORRECT", "m-not-here")]
    with pytest.raises(pm.PointError, match="h1.*names no entry MISS"):
        pm.point(write_run(tmp_path, "r2", rows), FLOOR)


def test_the_corrected_a_prime_is_0_1507_on_18_74_88(tmp_path):
    # 74 hits whose entry is right (18 wrong), 14 whose entry is wrong (6 wrong): n = 88
    rows = [miss("m-ok", "CORRECT", "e-ok"), miss("m-bad", "INCORRECT", "e-bad")]
    rows += [
        hit(f"r{i}", "INCORRECT" if i < 18 else "CORRECT", "m-ok") for i in range(74)
    ]
    rows += [
        hit(f"w{i}", "INCORRECT" if i < 6 else "CORRECT", "m-bad") for i in range(14)
    ]
    a = pm.point(write_run(tmp_path, "r", rows), FLOOR)["a_prime"]
    assert (a["k_prime"], a["E"], a["n"]) == (18, 74, 88)
    assert a["within_E"]["corrected"] == 0.1792
    assert a["corrected"] == 0.1507
    assert a["consistent"] is True


def test_absolute_m08_corrected_equals_noise_floor_on_the_worked_value(tmp_path):
    # ADR-026: 165 of 1000 judged INCORRECT gives 0.0501 [0, 0.3038]
    rows = [miss("m1", "CORRECT", "e1")]
    rows += [
        hit(f"h{i}", "INCORRECT" if i < 165 else "CORRECT", "m1") for i in range(1000)
    ]
    point = pm.point(write_run(tmp_path, "r", rows), FLOOR)
    m08 = point["m08"]
    expected = nf.corrected_rate(165, 1000, FLOOR)
    assert (m08["k"], m08["n"]) == (165, 1000)
    assert m08["corrected"] == expected["corrected"] == 0.0501
    assert m08["interval"] == expected["interval"] == [0.0, 0.3038]
    assert m08["unclipped"] == expected["unclipped"]
    assert m08["judged"] == expected["judged"]
    assert (
        point["a_prime"]["k_prime"] == 165 and point["a_prime"]["E"] == 1000
    )  # all entries right


@pytest.mark.skipif(
    not (CR / "raw").is_dir(), reason="the cost run's raw/ is absent (gitignored)"
)
def test_point_on_the_cost_run_gives_22_80_94_and_0_1971():
    point = pm.point(CR, pm.load_floor(CR / "ablation" / "floor.json"))
    a = point["a_prime"]
    assert (a["k_prime"], a["E"], a["n"]) == (22, 80, 94)
    assert a["within_E"]["corrected"] == 0.2316
    assert a["corrected"] == 0.1971
    assert (point["m08"]["k"], point["m08"]["n"]) == (31, 94)
    assert (point["m20"]["k"], point["m20"]["n"]) == (132, 528)
    assert point["hits"] == {"total": 94, "TIER1_HIT": 0, "TIER2_HIT": 94}
    assert point["tau"] == 0.85 and point["config"] == "4"


# =================================================================================================
# The record of a point
# =================================================================================================
def test_hits_misses_verdicts_and_layers_are_counted_beside_the_rates(tmp_path):
    point = pm.point(write_run(tmp_path, "r", base_rows()), FLOOR)
    assert point["requests"] == point["served"] == 10
    assert point["hits"] == {"total": 7, "TIER1_HIT": 1, "TIER2_HIT": 6}
    assert point["misses"] == 3
    assert point["hit_rate"]["k"] == 7 and point["hit_rate"]["n"] == 10
    assert point["verdicts"] == {"CORRECT": 3, "INCORRECT": 5, "UNPARSED": 2, "none": 0}
    assert point["layers"] == {
        "retrieval": 0,
        "generation": 1,
        "inherited": 1,
        "reuse": 2,
        "undecided": 1,
    }
    assert (point["m20"]["k"], point["m20"]["n"]) == (
        1,
        2,
    )  # m2 wrong of m1, m2; m3 is UNPARSED


def test_the_fields_select_point_reads(tmp_path):
    point = pm.point(
        write_run(tmp_path, "r-id", base_rows(), gate="on", mixed="off", tau=0.9), FLOOR
    )
    assert point["run_id"] == "r-id" and point["config"] == "4" and point["tau"] == 0.9
    assert (
        point["arms"]["support_gate"] == "on" and point["arms"]["mixed_lane"] == "off"
    )
    assert point["workload"]["split"] == "validation"
    assert point["admissible"] is True and point["rates_reportable"] is True
    test_run = pm.point(
        write_run(
            tmp_path, "t", base_rows(), workload_file="data/workload-v1-test.json"
        ),
        FLOOR,
    )
    assert test_run["workload"]["split"] == "test"
    other = pm.point(
        write_run(tmp_path, "o", base_rows(), workload_file="data/other.json"), FLOOR
    )
    assert other["workload"]["split"] == "other.json"
    bad = pm.point(
        write_run(tmp_path, "b", base_rows(), admissible=False, reportable=False), FLOOR
    )
    assert bad["admissible"] is False and bad["rates_reportable"] is False


def test_judge_records_that_do_not_match_the_requests_stop_the_run(tmp_path):
    run = write_run(tmp_path, "r", base_rows())
    records = run / "judge" / "records.jsonl"
    records.write_text("".join(records.read_text().splitlines(keepends=True)[:-1]))
    with pytest.raises(pm.PointError, match="different requests"):
        pm.point(run, FLOOR)


def test_load_floor_reads_the_hits_block_and_refuses_anything_else(tmp_path):
    good = tmp_path / "floor.json"
    good.write_text(json.dumps({"hits": FLOOR, "by_bucket": {}}))
    assert pm.load_floor(good) == FLOOR
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"hits": {}}))
    with pytest.raises(pm.PointError, match="false_alarm"):
        pm.load_floor(bad)
    with pytest.raises(pm.PointError, match="cannot read"):
        pm.load_floor(tmp_path / "missing.json")


def test_main_prints_json_and_writes_nothing_into_the_results(tmp_path, capsys):
    root = tmp_path / "results"
    write_run(root, "r", base_rows())
    floor = tmp_path / "floor.json"
    floor.write_text(json.dumps({"hits": FLOOR}))
    before = sorted(p.name for p in root.rglob("*"))
    assert (
        pm.main(["--run-id", "r", "--results-dir", str(root), "--floor", str(floor)])
        == 0
    )
    out = json.loads(capsys.readouterr().out)
    assert out["a_prime"]["k_prime"] == 3
    assert sorted(p.name for p in root.rglob("*")) == before
    assert (
        pm.main(["--run-id", "nope", "--results-dir", str(root), "--floor", str(floor)])
        == 1
    )
    assert "point-metrics FAILED" in capsys.readouterr().err


# =================================================================================================
# The slices of Entry 11 (done condition 11)
# =================================================================================================
def workload(*queries):
    return [
        {
            "question": q,
            "product_id": p,
            "doc_ids": d,
            "stratum": s,
            "probe_kind": k,
            "qa_id": f"qa-{i}",
        }
        for i, (q, p, d, s, k) in enumerate(queries)
    ]


def slice_fixture(tmp_path):
    """Seven queries: 2 SPEC, 3 POLICY (2 of them B-within policy probes), 1 MIXED, and one more SPEC."""
    queries = [
        ("s1", "product-p1", ["product-p1"], "A", None),
        ("s2", "product-p1", ["product-p1"], "B-within", "spec-attribute"),
        ("p1", "product-p1", ["policy-ret"], "B-within", "policy-condition"),
        ("p2", "product-p1", ["policy-ret", "policy-war"], "B-within", "policy-kind"),
        ("p3", "product-p1", ["policy-war"], "C", None),
        ("x1", "product-p1", ["product-p1", "policy-ret"], "D", None),
        ("s3", "product-p2", ["product-p2"], "A", None),
    ]
    rows = [miss("m1", "CORRECT", "e1", q="s1")]
    rows += [
        hit("h-s2", "CORRECT", "m1", q="s2"),
        hit("h-p1", "INCORRECT", "m1", q="p1"),
        hit("h-p2", "CORRECT", "m1", q="p2"),
        miss("m-p3", "CORRECT", "e2", q="p3"),
        hit("h-x1", "CORRECT", "m1", q="x1"),
        miss("m-s3", "INCORRECT", "e3", q="s3", product="product-p2"),
    ]
    return write_run(tmp_path, "slices", rows), workload(*queries), rows


def write_workload(tmp_path, queries):
    path = tmp_path / "workload.json"
    path.write_text(json.dumps(queries))
    return path


def test_every_record_joins_to_one_query_and_the_slices_have_their_sizes(tmp_path):
    run, queries, _ = slice_fixture(tmp_path)
    point = pm.point(run, FLOOR, write_workload(tmp_path, queries))
    sizes = {name: s["requests"] for name, s in point["slices"].items()}
    # SPEC: s1 s2 s3; POLICY: p1 p2 p3; MIXED: x1; B-within policy: p1 (condition) and p2 (kind), not s2
    assert sizes == {"SPEC": 3, "POLICY": 3, "MIXED": 1, "B-within-policy": 2}
    assert sizes["SPEC"] + sizes["POLICY"] + sizes["MIXED"] == point["requests"] == 7
    assert point["join"] == {"records": 7, "joined": 7}


def test_a_slice_has_the_same_fields_and_charges_a_hit_to_an_entry_outside_the_slice(
    tmp_path,
):
    run, queries, _ = slice_fixture(tmp_path)
    slices = pm.point(run, FLOOR, write_workload(tmp_path, queries))["slices"]
    policy = slices["POLICY"]
    assert set(policy) == set(pm.point(run, FLOOR)) - {
        "run_id",
        "config",
        "arms",
        "tau",
        "workload",
        "admissible",
        "rates_reportable",
    } - {"slices", "join"}
    assert policy["hits"]["total"] == 2  # h-p1, h-p2
    # h-p1 is wrong and its entry MISS (m1, in the SPEC slice) is right: k' 1 of E 2 and n 2
    assert (
        policy["a_prime"]["k_prime"],
        policy["a_prime"]["E"],
        policy["a_prime"]["n"],
    ) == (1, 2, 2)
    assert policy["misses"] == 1


def test_a_record_with_no_workload_query_stops_naming_its_request_id(tmp_path):
    run, queries, _ = slice_fixture(tmp_path)
    queries = [q for q in queries if q["question"] != "p2"]
    with pytest.raises(pm.PointError, match="h-p2.*0 workload queries"):
        pm.point(run, FLOOR, write_workload(tmp_path, queries))


def test_a_record_with_two_workload_queries_stops_too(tmp_path):
    run, queries, _ = slice_fixture(tmp_path)
    queries.append(dict(queries[0], qa_id="qa-dup"))
    with pytest.raises(pm.PointError, match="2 workload queries"):
        pm.point(run, FLOOR, write_workload(tmp_path, queries))


def test_a_query_that_belongs_to_no_slice_stops(tmp_path):
    run, queries, _ = slice_fixture(tmp_path)
    queries[1]["doc_ids"] = []
    with pytest.raises(pm.PointError, match="no slice"):
        pm.point(run, FLOOR, write_workload(tmp_path, queries))
    queries[1]["doc_ids"] = ["other-x"]
    with pytest.raises(pm.PointError, match="no slice"):
        pm.point(run, FLOOR, write_workload(tmp_path, queries))


def test_the_join_is_by_question_and_product_not_by_question_alone(tmp_path):
    rows = [miss("m1", "CORRECT", "e1", q="same words", product="product-p1")]
    queries = workload(
        ("same words", "product-p1", ["product-p1"], "A", None),
        ("same words", "product-p2", ["policy-ret"], "A", None),
    )
    run = write_run(tmp_path, "r", rows)
    slices = pm.point(run, FLOOR, write_workload(tmp_path, queries))["slices"]
    assert slices["SPEC"]["requests"] == 1 and slices["POLICY"]["requests"] == 0


# =================================================================================================
# Cross-check b: paired_b
# =================================================================================================
def paired_fixture(tmp_path):
    """A run with hits on q1..q6 and a configuration-1 run with answers on q1..q5 and q7. Pairs (hit wrong,
    configuration-1 answer wrong): q1 (yes, yes), q2 (yes, no), q3 (yes, no), q4 (no, yes), q5 (no, no)."""
    run_rows = [miss("m0", "CORRECT", "e0", qa="q-miss-only")]
    for qa, verdict in (
        ("q1", "INCORRECT"),
        ("q2", "INCORRECT"),
        ("q3", "INCORRECT"),
        ("q4", "CORRECT"),
        ("q5", "CORRECT"),
        ("q6", "INCORRECT"),
    ):
        run_rows.append(hit(f"h-{qa}", verdict, "m0", qa=qa))
    run = write_run(tmp_path, "run", run_rows)
    c1_rows = [
        miss(f"c-{qa}", verdict, f"ec-{qa}", qa=qa)
        for qa, verdict in (
            ("q1", "INCORRECT"),
            ("q2", "CORRECT"),
            ("q3", "CORRECT"),
            ("q4", "INCORRECT"),
            ("q5", "CORRECT"),
            ("q7", "INCORRECT"),
        )
    ]
    c1 = write_run(tmp_path, "c1", c1_rows, config_id=1)
    return run, c1


def test_paired_b_pairs_by_qa_id_and_gives_the_hand_computed_difference(tmp_path):
    run, c1 = paired_fixture(tmp_path)
    b = pm.paired_b(run, c1)
    # five pairs: a = 1 (q1), b = 2 (q2 q3), c = 1 (q4), d = 1 (q5); mean([hit wrong] - [config-1 wrong]) = 1/5
    assert b["pairs"] == 5
    assert (
        b["wrong_both"],
        b["hit_wrong_only"],
        b["config1_wrong_only"],
        b["right_both"],
    ) == (1, 2, 1, 1)
    assert b["discordant"] == {"hit_wrong_only": 2, "config1_wrong_only": 1}
    assert b["mean_difference"] == 0.2
    lo, hi = b["interval"]
    assert lo < 0.2 < hi
    assert b["method"] == "newcombe-10"
    # the unpaired are counted and named, never dropped silently
    assert b["unpaired_hits"] == {
        "count": 1,
        "qa_ids": ["q6"],
    }  # a hit with no configuration-1 answer
    assert (
        b["config1_without_hit"] == 1
    )  # q7 (q-miss-only is a MISS of the run, not a hit)


def test_paired_b_does_not_pair_by_position_or_request_id(tmp_path):
    run, c1 = paired_fixture(tmp_path)
    # reverse the configuration-1 file: a pairing by row order would now give another difference
    records = c1 / "judge" / "records.jsonl"
    records.write_text("".join(reversed(records.read_text().splitlines(keepends=True))))
    assert pm.paired_b(run, c1)["mean_difference"] == 0.2


def test_paired_b_refuses_a_run_that_is_not_configuration_1_and_a_repeated_qa_id(
    tmp_path,
):
    run, c1 = paired_fixture(tmp_path)
    with pytest.raises(pm.PointError, match="not 1"):
        pm.paired_b(run, run)
    rows = [
        miss("c1", "CORRECT", "e1", qa="dup"),
        miss("c2", "CORRECT", "e2", qa="dup"),
    ]
    twice = write_run(tmp_path, "twice", rows, config_id=1)
    with pytest.raises(pm.PointError, match="dup.*repeats in the configuration-1 run"):
        pm.paired_b(run, twice)
    rows = [
        miss("m0", "CORRECT", "e0"),
        hit("h1", "CORRECT", "m0", qa="dup"),
        hit("h2", "CORRECT", "m0", qa="dup"),
    ]
    dup_hits = write_run(tmp_path, "dup-hits", rows)
    with pytest.raises(pm.PointError, match="dup.*repeats among the hits"):
        pm.paired_b(dup_hits, c1)


def test_paired_b_with_no_pairs_has_no_difference(tmp_path):
    run = write_run(
        tmp_path,
        "run",
        [miss("m0", "CORRECT", "e0"), hit("h1", "CORRECT", "m0", qa="only-here")],
    )
    c1 = write_run(
        tmp_path, "c1", [miss("c1", "CORRECT", "e1", qa="only-there")], config_id=1
    )
    b = pm.paired_b(run, c1)
    assert b["pairs"] == 0 and b["mean_difference"] is None and b["interval"] is None
    assert b["unpaired_hits"]["count"] == 1


def test_newcombe_paired_interval():
    # a = 0 gives phi = 0 (A is 0), so the interval is the square-and-add of two Wilson intervals; by hand:
    # p1 = 6/20, p2 = 0, Wilson(6/20) = [0.1455, 0.5190], Wilson(0/20) = [0, 0.1611]
    # L = 0.3 - sqrt(0.1545^2 + 0.1611^2) = 0.0767, U = 0.3 + 0.2190 = 0.5190
    none = pm.newcombe_paired(0, 6, 0, 14)
    assert none["difference"] == 0.3 and none["phi"] == 0.0
    assert none["interval"] == [0.0767, 0.519]
    # with a correlation (phi > 0) the interval is narrower than the independent one
    both = pm.newcombe_paired(20, 10, 5, 65)
    assert both["difference"] == 0.05 and both["phi"] > 0
    assert both["interval"] == [-0.0281, 0.1281]
    # swapping the two proportions negates the difference and mirrors the interval
    swapped = pm.newcombe_paired(20, 5, 10, 65)
    assert swapped["difference"] == -0.05
    assert swapped["interval"] == [-0.1281, 0.0281]
    # no discordant pair: the difference is 0 and the interval is symmetric about 0
    even = pm.newcombe_paired(10, 5, 5, 10)
    assert even["difference"] == 0.0
    assert even["interval"][0] == pytest.approx(-even["interval"][1], abs=1e-4)
    assert pm.newcombe_paired(0, 0, 0, 0)["interval"] is None
