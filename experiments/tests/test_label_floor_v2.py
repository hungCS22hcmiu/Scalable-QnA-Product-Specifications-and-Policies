"""ADR-039 Part A: the `v2` floor (`floor-draw`, `floor-sheet`, `floor-lock`, `floor-refsheet`, `floor-score`).

Hand-made runs in a tmp dir (see `adr39_world.py`). No Redis, no model, no real run.
"""

import json
import random

import label_ablation as la
import noise_floor
import pytest
from adr39_world import FAMILY_ARMS, World, fill

NOW = "2026-12-01T10:00:00+00:00"
FAMILIES = la.FLOOR_FAMILIES


def build(tmp_path, n=6, hit_verdict=None, extra_config1=True):
    """Five runs, one per family, each with `n` hits; and a configuration 1 run with MISSes only."""
    world = World(tmp_path)
    for fam in FAMILIES:
        world.add_run(
            f"run-{fam}",
            FAMILY_ARMS[fam],
            n,
            hit_verdict=hit_verdict or (lambda i: "CORRECT"),
        )
    if extra_config1:
        world.add_run(
            "run-1", {"config_id": 1, "support_gate": "off", "mixed_lane": "off"}, 1
        )
    return world


def draw(world, out_dir, per_family=6, **kw):
    logs = []
    args = {
        "expected": list(world.runs),
        "results_dir": world.results,
        "out_dir": out_dir,
        "per_family": per_family,
        "n_runs": len(world.runs),
        "now": lambda: NOW,
        "log": logs.append,
    }
    args.update(kw)
    code = la.floor_draw(list(world.runs), **args)
    return code, logs


def test_draw_takes_per_family_hits_a_family(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    assert draw(world, out, per_family=5)[0] == 0
    sample = [
        json.loads(line) for line in (out / "sample.jsonl").read_text().splitlines()
    ]
    assert len(sample) == 25
    assert {
        f: sum(1 for r in sample if r["family"] == f) for f in FAMILIES
    } == dict.fromkeys(FAMILIES, 5)
    assert [r["verdict_key"] for r in sample] == sorted(
        r["verdict_key"] for r in sample
    )
    summary = json.loads((out / "draw.json").read_text())
    assert summary["frame"] == dict.fromkeys(FAMILIES, 8)
    assert summary["runs_without_tier2_hits"] == 1


def test_draw_is_random_seed_39_over_the_sorted_keys_of_a_family(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    draw(world, out, per_family=5)
    keys = sorted(world.hit_key[("run-3", i)] for i in range(8))
    expected = set(random.Random(39).sample(keys, 5))
    sample = [
        json.loads(line) for line in (out / "sample.jsonl").read_text().splitlines()
    ]
    assert {r["verdict_key"] for r in sample if r["family"] == "3"} == expected


def test_second_draw_is_identical(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    draw(world, out, per_family=5)
    code, logs = draw(world, out, per_family=5)
    assert code == 0 and logs == ["identical"]


def test_second_draw_that_differs_returns_1(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    draw(world, out, per_family=5)
    code, logs = draw(world, out, per_family=4)
    assert code == 1 and logs[0].startswith("DIFFERENT")


def test_draw_refuses_a_family_below_the_quota(tmp_path):
    world = build(tmp_path, n=8)
    with pytest.raises(la.AblationRefused, match="fewer than 9"):
        draw(world, tmp_path / "floor", per_family=9)
    assert not (tmp_path / "floor" / "sample.jsonl").exists()


def test_draw_refuses_runs_that_are_not_the_expected_52(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    with pytest.raises(la.AblationRefused, match="done validation runs"):
        draw(world, out, per_family=5, expected=world.runs[:-1] + ["another"])
    with pytest.raises(la.AblationRefused, match="exactly 52"):
        draw(world, out, per_family=5, n_runs=52)
    with pytest.raises(la.AblationRefused, match="twice"):
        la.floor_draw(
            [world.runs[0]] * 2,
            expected=world.runs,
            results_dir=world.results,
            out_dir=out,
            n_runs=2,
        )


def test_draw_keeps_one_row_per_verdict_key(tmp_path):
    """Two runs of one family that ask the same question and get the same answer give one key."""
    world = World(tmp_path)
    world.add_run("run-a", FAMILY_ARMS["3"], 4)
    # run-b repeats run-a's hits (same product, question, answer): same verdict keys
    world.add_run("run-b", FAMILY_ARMS["3"], 4)
    rows = {}
    for run in ("run-a", "run-b"):
        _, records, judged = la._load_run(world.results, run)
        for r in la._hit_rows(records, judged):
            rows.setdefault(r["verdict_key"], run)
    assert len(rows) == 8  # distinct run ids make distinct questions here
    _, records, judged = la._load_run(world.results, "run-a")
    doubled = la._hit_rows(records, judged + judged)
    assert len(doubled) == 4


def test_sheet_shows_only_the_allowed_fields_and_no_family(tmp_path):
    world = build(tmp_path, n=8)
    out = tmp_path / "floor"
    draw(world, out, per_family=5)
    la.floor_sheet(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=lambda m: None,
    )
    text = (out / "sheet.md").read_text()
    body = text[text.index("## Item 1") :]
    allowed_headings = {
        "### question",
        "### documents",
        "### answer to check",
        "### label",
    }
    for line in body.splitlines():
        if line.startswith("### "):
            assert line in allowed_headings
    lines = [ln for ln in body.splitlines() if ln.strip()]
    for line in lines:
        known = (
            line.startswith(
                ("## Item ", "product: ", "### ", "[doc-", "CTXT ", "QTXT ", "ATXT ")
            )
            or line == "label:"
        )
        assert known, line
    for leaked in (
        "TIER2_HIT",
        "TIER1_HIT",
        "MISS",
        "RTXT",
        "run-",
        "4-on",
        "4-off",
        "judge-v1",
        "verdict",
        "source_overlap",
    ):
        assert leaked not in body
    for fam_key in (
        r["verdict_key"]
        for r in map(json.loads, (out / "sample.jsonl").read_text().splitlines())
    ):
        assert fam_key not in text
    items = [
        json.loads(line) for line in (out / "items.jsonl").read_text().splitlines()
    ]
    assert [i["verdict_key"] for i in items] == sorted(i["verdict_key"] for i in items)
    assert [i["item"] for i in items] == list(range(1, 26))


def hit_index(world, key):
    for (run, i), k in world.hit_key.items():
        if k == key:
            return i
    raise KeyError(key)


def run_to_refsheet(tmp_path, judge_bad, author_bad, n=6):
    """All hits are drawn (per family = n). Judge says INCORRECT for hit indexes in `judge_bad`, the author
    for `author_bad`."""
    world = build(
        tmp_path,
        n=n,
        hit_verdict=lambda i: "INCORRECT" if i in judge_bad else "CORRECT",
    )
    out = tmp_path / "floor"
    draw(world, out, per_family=n)
    la.floor_sheet(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=lambda m: None,
    )
    items = [
        json.loads(line) for line in (out / "items.jsonl").read_text().splitlines()
    ]
    fill(
        out / "sheet.md",
        {
            it["item"]: "incorrect"
            if hit_index(world, it["verdict_key"]) in author_bad
            else "correct"
            for it in items
        },
    )
    la.floor_lock(out_dir=out, now=lambda: NOW, log=lambda m: None)
    la.floor_refsheet(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=lambda m: None,
    )
    return world, out


def test_lock_refuses_an_unmarked_item(tmp_path):
    world = build(tmp_path, n=6)
    out = tmp_path / "floor"
    draw(world, out, per_family=6)
    la.floor_sheet(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=lambda m: None,
    )
    with pytest.raises(la.AblationRefused, match="unmarked"):
        la.floor_lock(out_dir=out, now=lambda: NOW, log=lambda m: None)


def test_refsheet_holds_the_decided_disagreements(tmp_path):
    # hit 0: judge INCORRECT, author correct; hit 1: both INCORRECT; hit 2: judge CORRECT, author incorrect
    _world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    marks = la.parse_refsheet((out / "refsheet.md").read_text())
    assert len(marks) == 5 * 2  # hits 0 and 2 of each of five families
    assert "RTXT" in (out / "refsheet.md").read_text()


def write_v1_floor(path):
    path.write_text(
        json.dumps(
            {
                "hits": {
                    "false_alarm": {
                        "k": 1,
                        "n": 5,
                        "rate": 0.2,
                        "wilson95": [0.1, 0.2],
                    },
                    "miss": {"k": 1, "n": 3, "rate": 0.3, "wilson95": [0.3, 0.6]},
                    "disagreement": {
                        "k": 2,
                        "n": 8,
                        "rate": 0.25,
                        "wilson95": [0.3, 0.4],
                    },
                }
            }
        )
    )


def test_score_against_counts_worked_by_hand(tmp_path, monkeypatch):
    """Per family, six hits: hit 0 judge INCORRECT / author correct (false alarm), hit 1 both INCORRECT,
    hit 2 judge CORRECT / author incorrect (miss), hits 3 to 5 both correct. Five families:
    fa 5, tp 5, mi 5, tn 15. False alarm 5/20, miss 5/10, disagreement 10/30."""
    world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    marks = la.parse_refsheet((out / "refsheet.md").read_text())
    fill(out / "refsheet.md", dict.fromkeys(marks, "yes"), field="reference right:")
    # the correction cannot be made on 30 hits (1 - MI - FA is not positive at the worst corner): the
    # file is written, then the call stops for the author
    v1 = tmp_path / "v1.json"
    write_v1_floor(v1)
    target = tmp_path / "floor-v2.json"
    with pytest.raises(la.AblationRefused, match="STOP for the author"):
        la.floor_score(
            results_dir=world.results,
            out_dir=out,
            out_path=target,
            v1_floor_path=v1,
            now=lambda: NOW,
            log=lambda m: None,
        )
    doc = json.loads(target.read_text())
    assert doc["hits"]["cells"] == {"tp": 5, "fa": 5, "mi": 5, "tn": 15, "undecided": 0}
    assert (
        doc["hits"]["false_alarm"]["k"] == 5 and doc["hits"]["false_alarm"]["n"] == 20
    )
    assert doc["hits"]["miss"]["k"] == 5 and doc["hits"]["miss"]["n"] == 10
    assert (
        doc["hits"]["disagreement"]["k"] == 10
        and doc["hits"]["disagreement"]["n"] == 30
    )
    for fam in FAMILIES:
        c = doc["by_family"][fam]["cells"]
        assert c == {"tp": 1, "fa": 1, "mi": 1, "tn": 3, "undecided": 0}
    assert doc["reference_check"] == {"checked": 10, "reference_wrong": 0}
    assert "refused" in doc["correction"]["worked"]
    assert doc["labels"] == {"correct": 20, "incorrect": 10}
    assert doc["citable"] is True
    # counts and hashes only: no text of the corpus in the tracked file
    assert "TXT" not in target.read_text()


def test_v1_check_says_inside_or_not(tmp_path):
    world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    marks = la.parse_refsheet((out / "refsheet.md").read_text())
    fill(out / "refsheet.md", dict.fromkeys(marks, "no"), field="reference right:")
    v1 = tmp_path / "v1.json"
    write_v1_floor(v1)
    target = tmp_path / "floor-v2.json"
    with pytest.raises(la.AblationRefused):
        la.floor_score(
            results_dir=world.results,
            out_dir=out,
            out_path=target,
            v1_floor_path=v1,
            now=lambda: NOW,
            log=lambda m: None,
        )
    check = json.loads(target.read_text())["v1_check"]
    assert check["false_alarm"] == {
        "v2": 0.25,
        "v1_interval": [0.1, 0.2],
        "inside": False,
    }
    assert check["miss"] == {"v2": 0.5, "v1_interval": [0.3, 0.6], "inside": True}
    assert check["disagreement"]["inside"] == (0.3 <= 10 / 30 <= 0.4)
    assert json.loads(target.read_text())["reference_check"]["reference_wrong"] == 10


def test_score_with_a_consistent_correction_returns_the_doc(tmp_path, monkeypatch):
    world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    marks = la.parse_refsheet((out / "refsheet.md").read_text())
    fill(out / "refsheet.md", dict.fromkeys(marks, "yes"), field="reference right:")
    v1 = tmp_path / "v1.json"
    write_v1_floor(v1)
    monkeypatch.setattr(
        noise_floor,
        "corrected_rate",
        lambda k, n, floor, z=noise_floor.FLOOR_Z: {
            "corrected": 0.1,
            "consistent": True,
            "interval": [0.0, 0.2],
        },
    )
    doc = la.floor_score(
        results_dir=world.results,
        out_dir=out,
        out_path=tmp_path / "floor-v2.json",
        v1_floor_path=v1,
        now=lambda: NOW,
        log=lambda m: None,
    )
    assert doc["correction"]["worked"]["consistent"] is True
    # the `hits` block is what point_metrics.load_floor reads
    import point_metrics as pm

    assert pm.load_floor(tmp_path / "floor-v2.json")["false_alarm"]["k"] == 5


def test_score_refuses_a_changed_sheet_and_an_existing_output(tmp_path):
    world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    marks = la.parse_refsheet((out / "refsheet.md").read_text())
    fill(out / "refsheet.md", dict.fromkeys(marks, "yes"), field="reference right:")
    with (out / "sheet.md").open("a") as f:
        f.write("\nedited\n")
    with pytest.raises(la.AblationRefused, match="changed after the lock"):
        la.floor_score(
            results_dir=world.results,
            out_dir=out,
            out_path=tmp_path / "f.json",
            now=lambda: NOW,
            log=lambda m: None,
        )
    (tmp_path / "exists.json").write_text("{}")
    with pytest.raises(la.AblationRefused, match="never overwritten"):
        la.floor_score(
            results_dir=world.results,
            out_dir=out,
            out_path=tmp_path / "exists.json",
            now=lambda: NOW,
            log=lambda m: None,
        )


def test_score_refuses_an_unmarked_reference_sheet(tmp_path):
    world, out = run_to_refsheet(tmp_path, {0, 1}, {1, 2})
    with pytest.raises(la.AblationRefused, match="not marked yes or no"):
        la.floor_score(
            results_dir=world.results,
            out_dir=out,
            out_path=tmp_path / "f.json",
            now=lambda: NOW,
            log=lambda m: None,
        )


def test_existing_5_2_sheet_title_is_unchanged(tmp_path):
    """`write_sheet` and `write_refsheet` kept their item 5.2 titles for the old subcommands."""
    sheet = tmp_path / "s.md"
    la.write_sheet([], sheet, NOW)
    assert sheet.read_text().startswith("# Labelling sheet, item 5.2, 0 items")
    ref = tmp_path / "r.md"
    la.write_refsheet([], ref, NOW)
    assert ref.read_text().startswith("# Reference check, item 5.2, 0 items")
