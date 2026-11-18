"""Item 6.0, done condition 9: M15's join as a script (experiments/scripts/provenance_join.py).

Fixtures are two runs of records, with only the keys the join reads. A known number of changed decisions must give
that rate and its Wilson interval, and every refusal of the design (writes on, mutation on, mixed arms in one run,
side A not 3 or 3', side B not 4, a repeated identity, one digest file, two different digests) must raise and name
the run. No Redis, no model.
"""

import json

import provenance_join as pj
import pytest
from scope_trial import wilson

N = 10


def rec(run_id, config_id, i, cache, entry_id="", **over):
    r = {
        "run_id": run_id,
        "config_id": config_id,
        "mutation": "off",
        "support_gate": "off",
        "mixed_lane": "off",
        "scope_arm": "off",
        "search_scope": "cache" if config_id == 3 else "namespace",
        "cache_writes": "off",
        "query_raw": f"question {i}",
        "product_id": f"product-{i % 3}",
        "cache": cache,
        "entry_id": entry_id,
    }
    r.update(over)
    return r


def side_a(**over):
    """Configuration 3: queries 0-3 hit entries e1-e4, queries 4-9 miss."""
    out = []
    for i in range(N):
        out.append(
            rec("run-a", 3, i, "TIER2_HIT", f"e{i + 1}", **over)
            if i < 4
            else rec("run-a", 3, i, "MISS", "", **over)
        )
    return out


def side_b(**over):
    """Configuration 4: the same, except query 1 misses, query 2 hits another entry, query 9 hits."""
    out = side_a()
    out = [dict(r, run_id="run-b", config_id=4, search_scope="namespace") for r in out]
    out[1].update(cache="MISS", entry_id="")
    out[2].update(entry_id="e9")
    out[9].update(cache="TIER2_HIT", entry_id="e5")
    return [dict(r, **over) for r in out]


def test_a_known_count_gives_that_rate_and_its_wilson_interval():
    got = pj.join(side_a(), side_b())
    assert got["queries_in_both"] == N
    assert got["changed"] == 3  # queries 1, 2 and 9
    assert got["changed_rate"] == pytest.approx(0.3)
    assert got["wilson_95"] == wilson(3, N)
    assert got["wilson_95"] == pytest.approx([0.1078, 0.6032], abs=1e-3)
    assert (got["only_in_a"], got["only_in_b"]) == (0, 0)


def test_the_output_names_both_arms():
    got = pj.join(side_a(), side_b())
    assert got["arm_a"]["name"] == "3"
    assert got["arm_b"]["name"] == "4 (gate off, MIXED off)"
    on = pj.join(side_a(), side_b(support_gate="on", mixed_lane="on"))
    assert on["arm_b"]["name"] == "4 (gate on, MIXED on)"
    prime = [dict(r, search_scope="product") for r in side_a()]
    assert pj.join(prime, side_b())["arm_a"]["name"] == "3p"


def test_identical_decisions_change_nothing():
    b = [dict(r, run_id="run-b", config_id=4, search_scope="namespace") for r in side_a()]
    got = pj.join(side_a(), b)
    assert got["changed"] == 0 and got["changed_rate"] == 0.0
    assert got["wilson_95"][0] == 0.0


def test_only_queries_in_both_runs_count():
    a = side_a() + [rec("run-a", 3, 50, "MISS")]
    b = side_b() + [rec("run-b", 4, 60, "MISS", search_scope="namespace")]
    got = pj.join(a, b)
    assert (got["queries_a"], got["queries_b"], got["queries_in_both"]) == (N + 1, N + 1, N)
    assert (got["only_in_a"], got["only_in_b"]) == (1, 1)
    assert got["changed"] == 3  # the two unmatched queries are not in the denominator


def test_the_same_question_for_two_products_is_two_identities():
    a = [rec("run-a", 3, 0, "MISS", product_id="p1"), rec("run-a", 3, 0, "MISS", product_id="p2")]
    b = [
        rec("run-b", 4, 0, "MISS", product_id="p1", search_scope="namespace"),
        rec("run-b", 4, 0, "TIER2_HIT", "e1", product_id="p2", search_scope="namespace"),
    ]
    got = pj.join(a, b)
    assert got["queries_in_both"] == 2 and got["changed"] == 1


def test_outcomes_of_each_side_are_shown():
    got = pj.join(side_a(), side_b())
    assert got["outcomes_a"] == {"TIER2_HIT": 4, "MISS": 6}
    assert got["outcomes_b"] == {"TIER2_HIT": 4, "MISS": 6}


# --- the refusals: each names the run and the reason ---------------------------------------------------------


def refuses(a, b, *needles):
    with pytest.raises(pj.JoinRefused) as e:
        pj.join(a, b)
    for n in needles:
        assert n in str(e.value), f"{n!r} missing from: {e.value}"


def test_refuses_a_run_that_is_not_write_disabled():
    a = side_a()
    a[3]["cache_writes"] = "on"
    refuses(a, side_b(), "run-a", "not write-disabled", "cache_writes")
    b = side_b()
    b[0]["cache_writes"] = "on"
    refuses(side_a(), b, "run-b", "not write-disabled")


def test_a_log_with_no_cache_writes_key_reads_as_on_and_is_refused():
    a = side_a()
    for r in a:
        del r["cache_writes"]
    refuses(a, side_b(), "run-a", "not write-disabled", "'on'")


def test_refuses_mutation_on_or_missing():
    a = side_a()
    a[0]["mutation"] = "on"
    refuses(a, side_b(), "run-a", "mutation")
    b = side_b()
    del b[0]["mutation"]
    refuses(side_a(), b, "run-b", "mutation")


def test_refuses_mixed_arms_in_one_run():
    b = side_b()
    b[5]["support_gate"] = "on"
    refuses(side_a(), b, "run-b", "mixes arms", "support_gate")
    a = side_a()
    a[2]["search_scope"] = "product"  # a 3 record among 3' records
    refuses(a, side_b(), "run-a", "mixes arms", "search_scope")


def test_refuses_a_record_that_does_not_name_its_arm():
    b = side_b()
    del b[4]["mixed_lane"]
    refuses(side_a(), b, "run-b", "does not name its arm", "mixed_lane")


@pytest.mark.parametrize("config_id, scope", [(4, "namespace"), (5, "namespace"), (1, "none"), (2, "none")])
def test_refuses_side_a_that_is_not_3_or_3_prime(config_id, scope):
    a = [dict(r, config_id=config_id, search_scope=scope) for r in side_a()]
    refuses(a, side_b(), "run-a", "side A must be configuration 3")


def test_refuses_side_a_config_3_with_a_namespace_scope():
    a = [dict(r, search_scope="namespace") for r in side_a()]
    refuses(a, side_b(), "run-a", "search_scope 'namespace'")
    for r in a:  # an old log: no search_scope key reads as namespace
        del r["search_scope"]
    refuses(a, side_b(), "run-a", "search_scope 'namespace'")


@pytest.mark.parametrize("config_id", [3, 5, 1, 2])
def test_refuses_side_b_that_is_not_4(config_id):
    b = [dict(r, config_id=config_id) for r in side_b()]
    refuses(side_a(), b, "run-b", "side B must be configuration 4")


def test_refuses_a_repeated_identity_in_either_run():
    a = side_a() + [rec("run-a", 3, 2, "MISS")]
    refuses(a, side_b(), "run-a", "twice")
    b = side_b() + [rec("run-b", 4, 2, "MISS", search_scope="namespace")]
    refuses(side_a(), b, "run-b", "twice")


def test_refuses_an_empty_side():
    refuses([], side_b(), "side A")
    refuses(side_a(), [], "side B")


# --- the digests ---------------------------------------------------------------------------------------------


def digest(path, sha):
    path.write_text(json.dumps({"sha256": sha, "counts": {}, "written_at": "2026-11-18T00:00:00+00:00"}))
    return str(path)


def test_two_equal_digests_pass(tmp_path):
    files = [digest(tmp_path / "a.json", "ab" * 32), digest(tmp_path / "b.json", "ab" * 32)]
    assert pj.check_digests(files) == "ab" * 32


def test_refuses_one_digest_file(tmp_path):
    with pytest.raises(pj.JoinRefused, match="1 digest file"):
        pj.check_digests([digest(tmp_path / "a.json", "ab" * 32)])
    with pytest.raises(pj.JoinRefused, match="0 digest file"):
        pj.check_digests([])


def test_refuses_two_different_digests(tmp_path):
    files = [digest(tmp_path / "a.json", "ab" * 32), digest(tmp_path / "b.json", "cd" * 32)]
    with pytest.raises(pj.JoinRefused, match="did not start on the same cache"):
        pj.check_digests(files)


def test_refuses_an_unreadable_digest(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    with pytest.raises(pj.JoinRefused, match="cannot be read as a cache digest"):
        pj.check_digests([digest(tmp_path / "a.json", "ab" * 32), str(bad)])
    with pytest.raises(pj.JoinRefused, match="cannot be read"):
        pj.check_digests([digest(tmp_path / "a.json", "ab" * 32), str(tmp_path / "missing.json")])


# --- the command line ----------------------------------------------------------------------------------------


def write_run(results, run_id, records):
    raw = results / run_id / "raw"
    raw.mkdir(parents=True)
    (raw / "requests.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))


def test_main_joins_two_runs_and_names_both_arms(tmp_path, capsys):
    write_run(tmp_path, "run-a", side_a())
    write_run(tmp_path, "run-b", side_b())
    d = [digest(tmp_path / "a.json", "ab" * 32), digest(tmp_path / "b.json", "ab" * 32)]
    out = tmp_path / "m15.json"
    code = pj.main(["run-a", "run-b", "--digests", *d, "--results-dir", str(tmp_path), "--out", str(out)])
    assert code == 0
    got = json.loads(capsys.readouterr().out)
    assert got["changed"] == 3 and got["arm_a"]["name"] == "3" and got["cache_digest_at_start"] == "ab" * 32
    assert json.loads(out.read_text()) == got
    # A second run under the same --out name is refused, and prints nothing as a result.
    assert pj.main(["run-a", "run-b", "--digests", *d, "--results-dir", str(tmp_path), "--out", str(out)]) == 1
    assert "already exists" in capsys.readouterr().err


def test_main_refuses_with_exit_1_and_says_why(tmp_path, capsys):
    writes_on = side_a()
    writes_on[0]["cache_writes"] = "on"
    write_run(tmp_path, "run-a", writes_on)
    write_run(tmp_path, "run-b", side_b())
    d = [digest(tmp_path / "a.json", "ab" * 32), digest(tmp_path / "b.json", "ab" * 32)]
    assert pj.main(["run-a", "run-b", "--digests", *d, "--results-dir", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "REFUSED" in err and "run-a" in err and "write-disabled" in err


def test_main_refuses_with_one_digest_and_with_a_missing_run(tmp_path, capsys):
    write_run(tmp_path, "run-a", side_a())
    write_run(tmp_path, "run-b", side_b())
    one = [digest(tmp_path / "a.json", "ab" * 32)]
    assert pj.main(["run-a", "run-b", "--digests", *one, "--results-dir", str(tmp_path)]) == 1
    two = [*one, digest(tmp_path / "b.json", "ab" * 32)]
    assert pj.main(["run-a", "run-zzz", "--digests", *two, "--results-dir", str(tmp_path)]) == 1
    assert "cannot read" in capsys.readouterr().err
