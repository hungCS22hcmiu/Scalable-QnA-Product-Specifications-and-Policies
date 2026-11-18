"""Item 6.0, done condition 12, first half: the manifest names `search_scope` and `cache_writes`.

From item 6.0 (interfaces.md H v0.39) every record carries `search_scope` (`none`, `cache`, `product`,
`namespace`) and `cache_writes` (`on`, `off`), and the gateway prints `config_id=… search_scope=… cache_writes=…`
at start. `run_manifest.py` puts the two in `arms` and compares them with the log, as it does for `scope_arm`
(ADR-010). The reason is `3p`: configuration 3 and configuration 3' are both `config_id` 3, and only
`search_scope` tells them apart, so a manifest that lost it would let `point_metrics.py` pool two baselines.
A run from before item 6.0 has neither key in its records or its log, and keeps the arms it had.
"""

import json

import pytest
import run_manifest as rm

RUN_ID = "2026-11-18T10-00-00_cfg3p_probe"
SHA = "a" * 64
LOG = f"""\
2026/11/18 10:00:01 gateway: tau=0.850 theta=0.60 dim=768 index=idx:cache  (all DEMO values, swept later)
2026/11/18 10:00:01 gateway: lane_band=[0.20,0.20) mixed_lane=off scope_arm=off tau_p=n/a (pinned, ADR-016; scope arm: ADR-030)
2026/11/18 10:00:01 gateway: cache_capacity=156  entries, LRU, enforced by the gateway (see cache/capacity.go)
2026/11/18 10:00:01 gateway: evaluation log -> /x/experiments/results/{RUN_ID}/raw/requests.jsonl, answer text -> raw/answers/
2026/11/18 10:00:01 gateway: support_gate=off  -- the ABLATION ARM
{{config_line}}
2026/11/18 11:00:00 gateway: shutting down, flushing the evaluation log
"""


def log_for(scope="product", writes="on", config_id=3):
    line = f"2026/11/18 10:00:01 gateway: config_id={config_id} search_scope={scope} cache_writes={writes}"
    return LOG.replace("{config_line}", line)


OLD_LOG = LOG.replace("{config_line}\n", "")


def record(i, cache="MISS", entry="E1", **extra):
    r = {
        "request_id": f"req-{i:02d}",
        "run_id": RUN_ID,
        "config_id": 3,
        "mutation": "off",
        "support_gate": "off",
        "mixed_lane": "off",
        "scope_arm": "off",
        "cache": cache,
        "entry_id": entry,
        "answer_sha256": SHA,
    }
    r.update(extra)
    return r


def records(scope="product", writes="on"):
    extra = {}
    if scope is not None:
        extra["search_scope"] = scope
    if writes is not None:
        extra["cache_writes"] = writes
    return [record(1, "MISS", "E1", **extra), record(2, "TIER2_HIT", "E1", **extra)]


def write_run(tmp_path, recs):
    run_dir = tmp_path / "results" / RUN_ID
    (run_dir / "raw").mkdir(parents=True)
    (run_dir / "raw" / "requests.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in recs)
    )
    return run_dir


def test_records_with_the_two_keys_give_them_in_arms():
    arms = rm.arms(records("product", "off"))
    assert arms["search_scope"] == "product"
    assert arms["cache_writes"] == "off"
    assert arms["config_id"] == 3
    assert rm.arms(records("cache", "on"))["search_scope"] == "cache"


def test_the_two_keys_are_optional_arm_keys_and_in_arm_keys():
    for key in ("search_scope", "cache_writes"):
        assert key in rm.ARM_KEYS
        assert key in rm.OPTIONAL_ARM_KEYS


def test_an_older_run_keeps_the_arms_it_had():
    arms = rm.arms(records(None, None))
    assert "search_scope" not in arms and "cache_writes" not in arms
    assert arms["config_id"] == 3 and arms["scope_arm"] == "off"


def test_records_that_differ_on_either_key_are_refused():
    mixed = [record(1, search_scope="cache"), record(2, "TIER2_HIT", search_scope="product")]
    with pytest.raises(rm.ManifestError, match="differ on search_scope"):
        rm.arms(mixed)
    writes = [record(1, cache_writes="off"), record(2, "TIER2_HIT", cache_writes="on")]
    with pytest.raises(rm.ManifestError, match="differ on cache_writes"):
        rm.arms(writes)
    one_missing = [record(1, search_scope="cache"), record(2, "TIER2_HIT")]
    with pytest.raises(rm.ManifestError, match="differ on search_scope"):
        rm.arms(one_missing)


def test_the_log_parse_reads_the_two_keys_from_the_start_line():
    parsed = rm.parse_gateway_log(log_for("product", "off"), RUN_ID)
    assert parsed["search_scope"] == "product" and parsed["cache_writes"] == "off"
    for scope in ("none", "cache", "namespace"):
        assert rm.parse_gateway_log(log_for(scope), RUN_ID)["search_scope"] == scope


def test_a_log_without_the_line_still_works():
    parsed = rm.parse_gateway_log(OLD_LOG, RUN_ID)
    assert "search_scope" not in parsed and "cache_writes" not in parsed
    assert parsed["support_gate"] == "off" and parsed["tau"] == 0.85  # the rest is read as before


def test_a_log_with_two_start_lines_that_disagree_is_refused():
    two = log_for("cache") + log_for("product").splitlines()[5] + "\n"
    with pytest.raises(rm.ManifestError, match="2 values for search_scope"):
        rm.parse_gateway_log(two, RUN_ID)


def manifest_of(recs):
    return {"run_id": RUN_ID, "arms": rm.arms(recs), "records": {"count": len(recs)}}


@pytest.mark.parametrize("scope, writes", [("product", "on"), ("cache", "off"), ("namespace", "on")])
def test_the_check_passes_when_records_and_log_agree(tmp_path, scope, writes):
    recs = records(scope, writes)
    run_dir = write_run(tmp_path, recs)
    log = tmp_path / "gateway.log"
    log.write_text(log_for(scope, writes))
    problems = rm.manifest_problems(manifest_of(recs), run_dir, log)
    assert not [p for p in problems if "search_scope" in p or "cache_writes" in p]


def test_the_check_refuses_a_log_that_says_another_scope_than_the_records(tmp_path):
    recs = records("cache", "on")  # records: configuration 3; log: 3'
    run_dir = write_run(tmp_path, recs)
    log = tmp_path / "gateway.log"
    log.write_text(log_for("product", "on"))
    problems = rm.manifest_problems(manifest_of(recs), run_dir, log)
    assert any("log says search_scope=product, the records say cache" in p for p in problems)


def test_the_check_refuses_a_log_that_says_another_write_mode_than_the_records(tmp_path):
    recs = records("product", "off")
    run_dir = write_run(tmp_path, recs)
    log = tmp_path / "gateway.log"
    log.write_text(log_for("product", "on"))
    problems = rm.manifest_problems(manifest_of(recs), run_dir, log)
    assert any("log says cache_writes=on, the records say off" in p for p in problems)


def test_the_check_refuses_a_log_with_the_keys_and_records_without_them(tmp_path):
    recs = records(None, None)
    run_dir = write_run(tmp_path, recs)
    log = tmp_path / "gateway.log"
    log.write_text(log_for("product", "on"))
    problems = rm.manifest_problems(manifest_of(recs), run_dir, log)
    assert any("search_scope" in p for p in problems)


def test_an_older_run_with_an_older_log_passes_the_check(tmp_path):
    recs = records(None, None)
    run_dir = write_run(tmp_path, recs)
    log = tmp_path / "gateway.log"
    log.write_text(OLD_LOG)
    problems = rm.manifest_problems(manifest_of(recs), run_dir, log)
    assert not [p for p in problems if "search_scope" in p or "cache_writes" in p]


def test_the_check_refuses_a_manifest_that_says_another_scope_than_the_records(tmp_path):
    recs = records("cache", "on")
    run_dir = write_run(tmp_path, recs)
    manifest = {**manifest_of(recs), "arms": {**rm.arms(recs), "search_scope": "product"}}
    problems = rm.manifest_problems(manifest, run_dir)
    assert any("the records say search_scope='cache', the manifest says 'product'" in p for p in problems)
