"""Item 7.0a (ADR-040): the manifest names the SIC arm and checks it against the gateway's start-up line.

`sic` is on every record from item 7.0a, and the gateway prints `gateway: sic=on time_limits=off` at start.
A run whose records say one arm and whose log says the other is the silent failure ADR-010 guards: a SIC
run would be compared with a non-SIC run under the wrong labels. A run from before the arm has neither, and
keeps its arms as they were (an old log reads as `off`, but the manifest records what the run said).
"""

import json

import pytest
import run_manifest as rm

RUN_ID = "2026-12-05T10-00-00_cfg5_sic-on"
SHA = "a" * 64
LOG = f"""\
2026/12/05 10:00:01 gateway: tau=0.850 theta=0.60 dim=768 index=idx:cache  (all DEMO values, swept later)
2026/12/05 10:00:01 gateway: lane_band=[0.20,0.20) mixed_lane=off scope_arm=off tau_p=n/a (pinned, ADR-016; scope arm: ADR-030)
2026/12/05 10:00:01 gateway: cache_capacity=156  entries, LRU, enforced by the gateway (see cache/capacity.go)
2026/12/05 10:00:01 gateway: evaluation log -> /x/experiments/results/{RUN_ID}/raw/requests.jsonl, answer text -> raw/answers/
2026/12/05 10:00:01 gateway: support_gate=on  (default)
2026/12/05 10:00:01 gateway: config_id=5 search_scope=namespace cache_writes=on
2026/12/05 10:00:01 gateway: sic={{arm}} time_limits=off
2026/12/05 11:00:00 gateway: shutting down, flushing the evaluation log
"""
OLD_LOG = "".join(line for line in LOG.splitlines(keepends=True) if "gateway: sic=" not in line)


def log_for(arm):
    return LOG.replace("{arm}", arm)


def record(i, cache="MISS", entry="E1", **extra):
    r = {
        "request_id": f"req-{i:02d}",
        "run_id": RUN_ID,
        "config_id": 5,
        "mutation": "off",
        "support_gate": "on",
        "mixed_lane": "off",
        "scope_arm": "off",
        "search_scope": "namespace",
        "cache_writes": "on",
        "cache": cache,
        "entry_id": entry,
        "answer_sha256": SHA,
    }
    r.update(extra)
    return r


def records(arm):
    extra = {} if arm is None else {"sic": arm}
    return [record(1, "MISS", "E1", **extra), record(2, "TIER2_HIT", "E1", **extra)]


def write_run(tmp_path, recs):
    run_dir = tmp_path / "results" / RUN_ID
    (run_dir / "raw").mkdir(parents=True)
    (run_dir / "raw" / "requests.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in recs)
    )
    return run_dir


def manifest_for(arm):
    return {"run_id": RUN_ID, "arms": rm.arms(records(arm)), "records": {"count": 2}}


def test_the_arm_is_read_from_the_records():
    assert rm.arms(records("on"))["sic"] == "on"
    assert rm.arms(records("off"))["sic"] == "off"


def test_an_older_run_has_no_sic_key():
    assert "sic" not in rm.arms(records(None))


def test_records_that_differ_on_the_arm_are_refused():
    mixed = [record(1, sic="on"), record(2, "TIER2_HIT", sic="off")]
    with pytest.raises(rm.ManifestError, match="differ on sic"):
        rm.arms(mixed)
    one_missing = [record(1, sic="on"), record(2, "TIER2_HIT")]
    with pytest.raises(rm.ManifestError, match="differ on sic"):
        rm.arms(one_missing)


def test_the_log_parse_reads_the_arm_and_omits_it_for_an_older_log():
    assert rm.parse_gateway_log(log_for("on"), RUN_ID)["sic"] == "on"
    assert rm.parse_gateway_log(log_for("off"), RUN_ID)["sic"] == "off"
    assert "sic" not in rm.parse_gateway_log(OLD_LOG, RUN_ID)


def test_a_log_with_two_arms_is_refused():
    two = log_for("on") + log_for("off").splitlines()[6] + "\n"
    with pytest.raises(rm.ManifestError, match="2 values for sic"):
        rm.parse_gateway_log(two, RUN_ID)


@pytest.mark.parametrize("arm", ["on", "off"])
def test_the_check_passes_when_records_and_log_agree(tmp_path, arm):
    run_dir = write_run(tmp_path, records(arm))
    log = tmp_path / "gateway.log"
    log.write_text(log_for(arm))
    problems = rm.manifest_problems(manifest_for(arm), run_dir, log)
    assert not [p for p in problems if "sic" in p]


def test_the_check_refuses_when_the_log_and_the_records_disagree(tmp_path):
    run_dir = write_run(tmp_path, records("off"))
    log = tmp_path / "gateway.log"
    log.write_text(log_for("on"))
    problems = rm.manifest_problems(manifest_for("off"), run_dir, log)
    assert any("log says sic=on, the records say off" in p for p in problems)


def test_the_check_refuses_a_log_with_the_arm_and_records_without_it(tmp_path):
    run_dir = write_run(tmp_path, records(None))
    log = tmp_path / "gateway.log"
    log.write_text(log_for("on"))
    problems = rm.manifest_problems(manifest_for(None), run_dir, log)
    assert any("sic" in p for p in problems)


def test_the_check_refuses_a_manifest_that_says_another_arm_than_the_records(tmp_path):
    run_dir = write_run(tmp_path, records("on"))
    manifest = {**manifest_for("on"), "arms": {**rm.arms(records("on")), "sic": "off"}}
    problems = rm.manifest_problems(manifest, run_dir)
    assert any("the records say sic='on', the manifest says 'off'" in p for p in problems)


def test_build_manifest_refuses_a_log_of_another_arm(tmp_path):
    run_dir = write_run(tmp_path, records("on"))
    log = tmp_path / "gateway.log"
    log.write_text(log_for("off"))
    with pytest.raises(rm.ManifestError, match="log says sic=off but the records say on"):
        rm.build_manifest(
            run_dir,
            log,
            "validation",
            git=dict,
            redis_info=dict,
            envelope=lambda: "ENVELOPE x",
            ollama=dict,
            repo=tmp_path,
        )


def test_an_older_run_still_checks_without_a_sic_arm(tmp_path):
    run_dir = write_run(tmp_path, records(None))
    log = tmp_path / "gateway.log"
    log.write_text(OLD_LOG)
    problems = rm.manifest_problems(manifest_for(None), run_dir, log)
    assert not [p for p in problems if "sic" in p]
