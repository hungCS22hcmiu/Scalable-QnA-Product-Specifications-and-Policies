"""Item 6.2, done condition 4 (docs/work/2026-11-18-config-sweep/design.md): the pressure record.

A run is valid only in green memory pressure, and that used to be a rule of CLAUDE.md checked by hand. Its
silent failure is "every sample was 1" being true over part of the run: a sampler that started late, stopped
early, or fell silent while the machine slept. These tests pin the block, the coverage rule, the green rule,
that `admissible` needs green, that a manifest without samples is version 1 exactly as before, and the refusal
of a citable run that has none. No Ollama, no Redis, no gateway: the machine is injected.
"""

import argparse
import json

import pytest
import run_manifest as rm
import yaml
from test_run_manifest import (
    FAKES,
    GOOD_LOG,
    good_records,
    make_repo,
    write_run,
)

NOW = lambda: "2026-11-01T12:00:00+00:00"


def at(seconds):
    """A sample time `seconds` after 10:00:00 UTC on 2026-11-01."""
    m, s = divmod(seconds, 60)
    return f"2026-11-01T10:{m:02d}:{s:02d}+00:00"


def samples(levels, start=0, step=15):
    return [{"t": at(start + i * step), "level": lv} for i, lv in enumerate(levels)]


def recs(first=5, last=50):
    """Two records with the gateway's own `ts` shape (UTC, nanoseconds), the request's start."""
    return [
        {"ts": f"2026-11-01T10:00:{first:02d}.123456789Z"},
        {"ts": f"2026-11-01T10:00:{last:02d}.987654321Z"},
    ]


def write_samples(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return path


# =================================================================================================
# The block
# =================================================================================================
def test_a_full_green_block_covers_the_run_and_is_green():
    block = rm.pressure_block(samples([1, 1, 1, 1, 1]), recs())  # 10:00:00 to 10:01:00
    assert block["file"] == "pressure.jsonl"
    assert block["samples"] == 5
    assert block["levels"] == {"1": 5, "2": 0, "4": 0, "unread": 0}
    assert block["first_at"] == "2026-11-01T10:00:00+00:00"
    assert block["last_at"] == "2026-11-01T10:01:00+00:00"
    assert block["max_gap_s"] == 15
    assert block["covers_run"] is True
    assert block["green"] is True


@pytest.mark.parametrize("bad", [2, 4])
def test_one_sample_of_2_or_4_covers_the_run_but_is_not_green(bad):
    block = rm.pressure_block(samples([1, 1, bad, 1, 1]), recs())
    assert block["covers_run"] is True
    assert block["levels"][str(bad)] == 1
    assert block["green"] is False


@pytest.mark.parametrize("unread", [None, 3, 0])
def test_an_unread_level_is_not_green(unread):
    rows = samples([1, 1, 1, 1, 1])
    rows[2]["level"] = unread
    block = rm.pressure_block(rows, recs())
    assert block["levels"]["unread"] == 1
    assert block["green"] is False


def test_a_gap_over_60_seconds_is_not_covered_and_not_green():
    rows = [
        {"t": at(s), "level": 1} for s in (0, 15, 30, 100, 115)
    ]  # 70 s between 30 and 100
    block = rm.pressure_block(rows, [{"ts": at(5)}, {"ts": at(110)}])
    assert block["max_gap_s"] == 70
    assert block["covers_run"] is False
    assert block["green"] is False


def test_a_gap_of_exactly_60_seconds_is_covered():
    rows = [{"t": at(s), "level": 1} for s in (0, 60, 120)]
    records = [{"ts": at(5)}, {"ts": at(115)}]
    assert rm.pressure_block(rows, records)["covers_run"] is True


def test_the_first_sample_after_the_first_record_is_not_covered():
    block = rm.pressure_block(samples([1, 1, 1, 1, 1], start=10), recs(first=5))
    assert block["covers_run"] is False
    assert block["green"] is False


def test_the_last_sample_before_the_last_record_is_not_covered():
    block = rm.pressure_block(
        samples([1, 1, 1, 1, 1]), recs(last=55)
    )  # last sample is at 60
    assert block["covers_run"] is True
    block = rm.pressure_block(samples([1, 1, 1]), recs(last=55))  # last sample is at 30
    assert block["covers_run"] is False
    assert block["green"] is False


def test_times_are_compared_as_times_not_as_text():
    # 17:00:05+07:00 is 10:00:05Z. The sample at 10:00:06Z is after it, so it cannot be the first sample that
    # precedes the first record, though "10:00:06" sorts before "17:00:05" as text.
    records = [
        {"ts": "2026-11-01T17:00:05.5+07:00"},
        {"ts": "2026-11-01T17:00:20+07:00"},
    ]
    late = [{"t": "2026-11-01T10:00:06+00:00", "level": 1}, {"t": at(21), "level": 1}]
    assert rm.pressure_block(late, records)["covers_run"] is False
    early = [{"t": "2026-11-01T10:00:05+00:00", "level": 1}, {"t": at(21), "level": 1}]
    assert rm.pressure_block(early, records)["covers_run"] is True


def test_no_samples_and_records_with_no_ts_are_not_covered():
    block = rm.pressure_block([], recs())
    assert (
        block["samples"],
        block["first_at"],
        block["covers_run"],
        block["green"],
    ) == (0, None, False, False)
    block = rm.pressure_block(samples([1, 1, 1, 1, 1]), [{"request_id": "x"}])
    assert block["covers_run"] is False and block["green"] is False


def test_the_first_and_last_record_are_the_earliest_and_latest_ts_not_the_first_and_last_line():
    shuffled = [
        {"ts": "2026-11-01T10:00:50Z"},
        {"ts": "2026-11-01T10:00:05Z"},
        {"ts": "2026-11-01T10:00:30Z"},
    ]
    assert rm.pressure_block(samples([1, 1, 1, 1, 1]), shuffled)["covers_run"] is True
    assert (
        rm.pressure_block(samples([1, 1, 1, 1, 1], start=10), shuffled)["covers_run"]
        is False
    )


# =================================================================================================
# The reader
# =================================================================================================
def test_read_pressure_reads_lines_and_keeps_an_odd_level_as_unread(tmp_path):
    path = write_samples(
        tmp_path / "pressure.jsonl",
        [
            {"t": at(0), "level": 1},
            {"t": at(15), "level": None},
            {"t": at(30), "level": 3},
        ],
    )
    assert [s["level"] for s in rm.read_pressure(path)] == [1, None, None]


def test_read_pressure_refuses_a_missing_file_and_a_line_that_is_not_a_sample(tmp_path):
    with pytest.raises(rm.ManifestError, match="cannot read"):
        rm.read_pressure(tmp_path / "nowhere.jsonl")
    path = tmp_path / "pressure.jsonl"
    for bad in ("{not json", '{"level": 1}', '{"t": "yesterday", "level": 1}'):
        path.write_text(bad + "\n")
        with pytest.raises(rm.ManifestError, match="line 1 is not a pressure sample"):
            rm.read_pressure(path)


# =================================================================================================
# admissibility
# =================================================================================================
LOG_OK = {"ended": True, "incomplete": False}


def test_admissibility_without_a_block_is_the_dict_of_version_1():
    verdict = rm.admissibility(good_records(), LOG_OK)
    assert verdict == {
        "rule_6": True,
        "rule_10": True,
        "rule_12": True,
        "i9": True,
        "admissible": True,
    }


def test_admissibility_with_a_green_block_adds_green_and_stays_admissible():
    verdict = rm.admissibility(good_records(), LOG_OK, {"green": True})
    assert verdict["green"] is True and verdict["admissible"] is True


def test_admissibility_needs_green():
    verdict = rm.admissibility(good_records(), LOG_OK, {"green": False})
    assert verdict["green"] is False
    assert (
        verdict["rule_6"]
        and verdict["rule_10"]
        and verdict["rule_12"]
        and verdict["i9"]
    )
    assert verdict["admissible"] is False


# =================================================================================================
# build_manifest and the check
# =================================================================================================
def stamped(records):
    return [
        {**r, "ts": f"2026-11-01T10:00:{5 + 10 * i:02d}.5Z"}
        for i, r in enumerate(records)
    ]


def build(tmp_path, levels=(1, 1, 1, 1, 1), with_pressure=True):
    results = tmp_path / "results"
    run_dir = write_run(results, stamped(good_records()))
    log = tmp_path / "gateway.log"
    log.write_text(GOOD_LOG)
    repo = make_repo(tmp_path)
    path = (
        write_samples(run_dir / "pressure.jsonl", samples(list(levels)))
        if with_pressure
        else None
    )
    manifest = rm.build_manifest(
        run_dir, log, "validation", repo=repo, now=NOW, pressure_path=path, **FAKES
    )
    return manifest, run_dir, log


def test_a_manifest_without_samples_is_version_1_exactly_as_before(tmp_path):
    manifest, _, _ = build(tmp_path, with_pressure=False)
    assert manifest["manifest_version"] == 1
    assert "pressure" not in manifest
    assert "green" not in manifest["admissibility"]


def test_a_manifest_with_samples_is_version_2_with_the_block_before_admissibility(
    tmp_path,
):
    manifest, _, _ = build(tmp_path)
    keys = list(manifest)
    assert manifest["manifest_version"] == 2
    assert keys.index("pressure") == keys.index("admissibility") - 1
    assert (
        manifest["pressure"]["green"] is True
        and manifest["pressure"]["file"] == "pressure.jsonl"
    )
    assert (
        manifest["admissibility"]["green"] is True
        and manifest["admissibility"]["admissible"] is True
    )


def test_a_yellow_sample_makes_the_run_not_admissible_though_every_other_rule_holds(
    tmp_path,
):
    manifest, _, _ = build(tmp_path, levels=(1, 1, 2, 1, 1))
    assert manifest["admissibility"]["green"] is False
    assert manifest["admissibility"]["admissible"] is False
    assert manifest["admissibility"]["rule_6"] is True


def test_a_version_2_manifest_passes_its_own_check(tmp_path):
    manifest, run_dir, log = build(tmp_path)
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    assert rm.check_manifest(run_dir, log) == []


@pytest.mark.parametrize("field", rm.REQUIRED_V2)
def test_a_version_2_manifest_requires_each_of_its_four_fields(tmp_path, field):
    manifest, run_dir, log = build(tmp_path)
    block, key = field.split(".")
    del manifest[block][key]
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    assert f"missing field {field}" in rm.check_manifest(run_dir, log)


def test_the_four_fields_are_the_four_the_design_names():
    assert rm.REQUIRED_V2 == (
        "pressure.samples",
        "pressure.covers_run",
        "pressure.green",
        "admissibility.green",
    )
    assert (
        "pressure.samples" not in rm.REQUIRED
    )  # REQUIRED is unchanged, so version 1 reads as it did


def test_a_version_1_manifest_is_not_asked_for_the_new_fields(tmp_path):
    manifest, run_dir, log = build(tmp_path, with_pressure=False)
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    assert rm.check_manifest(run_dir, log) == []


# =================================================================================================
# The refusal
# =================================================================================================
def test_pressure_refusal_refuses_a_plain_run_id_and_allows_an_explore_one(tmp_path):
    assert "-explore" in rm.pressure_refusal("2026-11-01T10-00-00_cfg4_sweep-x", None)
    assert rm.pressure_refusal("2026-11-01T10-00-00_cfg4_smoke-explore", None) is None
    assert (
        rm.pressure_refusal(
            "2026-11-01T10-00-00_cfg4_sweep-x", tmp_path / "pressure.jsonl"
        )
        is None
    )


def test_write_refuses_a_plain_run_id_with_no_samples_when_the_refusal_is_asked_for(
    tmp_path,
):
    args = argparse.Namespace(
        run_id="2026-11-01T10-00-00_cfg4_sweep-x",
        results_dir=tmp_path,
        pressure=None,
        require_pressure=True,
    )
    with pytest.raises(rm.ManifestError, match="no --pressure file"):
        rm.write(args)


def test_the_write_command_passes_pressure_and_the_refusal_flag_to_write(
    monkeypatch, tmp_path
):
    seen = []
    monkeypatch.setattr(
        rm, "write", lambda a: seen.append((a.pressure, a.require_pressure)) or 0
    )
    base = [
        "write", "--run-id", "r", "--gateway-log", "l", "--split", "validation",
        "--frozen-np", "1", "--ollama-version", "v", "--llm-blob", "b",
        "--cache-ram", "0", "--ctx-checkpoints", "0",
    ]  # fmt: skip
    assert rm.main(base) == 0
    assert (
        rm.main([*base, "--pressure", str(tmp_path / "p.jsonl"), "--require-pressure"])
        == 0
    )
    assert seen == [(None, False), (tmp_path / "p.jsonl", True)]
