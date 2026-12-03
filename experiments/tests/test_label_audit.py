"""ADR-039 Part B: the hand audit (`audit-draw`, `audit-sheet`, `audit-lock`, `audit-sheet2`,
`audit-lock2`, `audit-score`).

Hand-made runs in a tmp dir (see `adr39_world.py`). No Redis, no model, no real run.
"""

import json
import random

import label_ablation as la
import pytest
import select_pqa
from adr39_world import FAMILY_ARMS, World, fill

NOW = "2026-12-02T10:00:00+00:00"
RUN4, RUN3 = "test-4", "test-3"


def quiet(_message):
    pass


def build(tmp_path, n4=8, n3=8, later_miss=False, hit_verdict=None, miss_verdict=None):
    world = World(tmp_path)
    kw = {"later_miss": later_miss}
    if hit_verdict:
        kw["hit_verdict"] = hit_verdict
    if miss_verdict:
        kw["miss_verdict"] = miss_verdict
    world.add_run(RUN4, FAMILY_ARMS["4-on-off"], n4, **kw)
    world.add_run(RUN3, FAMILY_ARMS["3"], n3, **kw)
    return world


def draw(world, out, per_point=5, runs=(RUN4, RUN3)):
    logs = []
    code = la.audit_draw(
        list(runs),
        results_dir=world.results,
        out_dir=out,
        per_point=per_point,
        now=lambda: NOW,
        log=logs.append,
    )
    return code, logs


def sheet(world, out):
    la.audit_sheet(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=quiet,
    )


def read_sample(out):
    return [
        json.loads(line) for line in (out / "sample.jsonl").read_text().splitlines()
    ]


# -- the draw ---------------------------------------------------------------------------------------
def test_draw_takes_per_point_hits_a_run(tmp_path):
    world = build(tmp_path)
    out = tmp_path / "audit"
    assert draw(world, out, per_point=5)[0] == 0
    sample = read_sample(out)
    assert len(sample) == 10
    assert sum(1 for r in sample if r["run_id"] == RUN4) == 5
    assert sum(1 for r in sample if r["run_id"] == RUN3) == 5
    assert {r["point"] for r in sample} == {"4-on-off", "3"}
    by_run = json.loads((out / "draw.json").read_text())["by_run"]
    assert by_run[RUN4] == {"point": "4-on-off", "frame_keys": 8, "sampled": 5}


def test_draw_takes_every_hit_when_a_run_has_fewer(tmp_path):
    world = build(tmp_path, n4=8, n3=3)
    out = tmp_path / "audit"
    draw(world, out, per_point=5)
    sample = read_sample(out)
    assert sum(1 for r in sample if r["run_id"] == RUN3) == 3
    assert sum(1 for r in sample if r["run_id"] == RUN4) == 5
    assert json.loads((out / "draw.json").read_text())["by_run"][RUN3]["sampled"] == 3


def test_draw_is_the_seed_39_sample_then_one_shuffle(tmp_path):
    world = build(tmp_path, n4=8, n3=8)
    out = tmp_path / "audit"
    draw(world, out, per_point=5)
    keys4 = sorted(world.hit_key[(RUN4, i)] for i in range(8))
    keys3 = sorted(world.hit_key[(RUN3, i)] for i in range(8))
    picked4 = sorted(random.Random(39).sample(keys4, 5))
    picked3 = sorted(random.Random(39).sample(keys3, 5))
    expected = list(picked4) + list(picked3)
    random.Random(39).shuffle(expected)
    assert [r["verdict_key"] for r in read_sample(out)] == expected


def test_shuffle_hides_the_run(tmp_path):
    world = build(tmp_path, n4=20, n3=20)
    out = tmp_path / "audit"
    draw(world, out, per_point=15)
    order = [r["run_id"] for r in read_sample(out)]
    assert order != sorted(order) and order != sorted(order, reverse=True)
    assert len(set(order[:15])) == 2  # the first 15 items are not one point's block
    sheet(world, out)
    text = (out / "sheet.md").read_text()
    for leaked in (
        RUN4,
        RUN3,
        "4-on-off",
        "TIER2_HIT",
        "MISS",
        "RTXT",
        "verdict",
        "judge-v1",
    ):
        assert leaked not in text
    assert text.count("## Item ") == 30


def test_second_draw_is_identical(tmp_path):
    world = build(tmp_path)
    out = tmp_path / "audit"
    draw(world, out)
    code, logs = draw(world, out)
    assert code == 0 and logs == ["identical"]


def test_draw_refuses_one_run_or_one_point(tmp_path):
    world = build(tmp_path)
    with pytest.raises(la.AblationRefused, match="exactly 2"):
        draw(world, tmp_path / "a", runs=(RUN4,))
    with pytest.raises(la.AblationRefused, match="exactly 2"):
        draw(world, tmp_path / "a", runs=(RUN4, RUN4))
    world.add_run("test-4b", FAMILY_ARMS["4-on-off"], 8)
    with pytest.raises(la.AblationRefused, match="one point"):
        draw(world, tmp_path / "b", runs=(RUN4, "test-4b"))


# -- pass 2 -----------------------------------------------------------------------------------------
def run_pass1(tmp_path, world, wrong_items, per_point=5):
    """Draw, sheet, mark the hits whose sampled index is in `wrong_items` as incorrect, lock."""
    out = tmp_path / "audit"
    draw(world, out, per_point=per_point)
    sheet(world, out)
    items = [
        json.loads(line) for line in (out / "items.jsonl").read_text().splitlines()
    ]
    sample = {(r["run_id"], r["verdict_key"]): r for r in read_sample(out)}
    marks = {}
    for it in items:
        row = sample[(it["run_id"], it["verdict_key"])]
        marks[it["item"]] = (
            "incorrect" if row["request_id"] in wrong_items else "correct"
        )
    fill(out / "sheet.md", marks)
    la.audit_lock(out_dir=out, now=lambda: NOW, log=quiet)
    return out, items


def sheet2(world, out):
    la.audit_sheet2(
        results_dir=world.results,
        out_dir=out,
        refs_dir=world.refs_dir,
        texts=world.texts,
        now=lambda: NOW,
        log=quiet,
    )


def test_pass_2_finds_the_miss_through_entry_miss_request_id(tmp_path):
    """Each hit's `entry_id` also names a later MISS with another question. Pass 2 must show the MISS the
    judge record names, never the later one."""
    world = build(tmp_path, n4=5, n3=5, later_miss=True)
    out = tmp_path / "audit"
    draw(world, out, per_point=5)
    sample = read_sample(out)
    wrong = {
        r["request_id"] for r in sample if r["run_id"] == RUN4
    }  # every hit of point 4
    sheet(world, out)
    items = [
        json.loads(line) for line in (out / "items.jsonl").read_text().splitlines()
    ]
    by_key = {(r["run_id"], r["verdict_key"]): r for r in sample}
    fill(
        out / "sheet.md",
        {
            it["item"]: "incorrect"
            if by_key[(it["run_id"], it["verdict_key"])]["request_id"] in wrong
            else "correct"
            for it in items
        },
    )
    la.audit_lock(out_dir=out, now=lambda: NOW, log=quiet)
    sheet2(world, out)
    text = (out / "sheet2.md").read_text()
    assert text.count("## Item ") == 5
    items2 = [
        json.loads(line) for line in (out / "items2.jsonl").read_text().splitlines()
    ]
    assert {i["entry_miss_request_id"] for i in items2} == {
        f"{RUN4}-m{i}" for i in range(5)
    }
    for i in range(5):
        assert f"QTXT t0 {i} miss" in text  # the MISS the judge record names
        assert (
            f"QTXT t0 {1000 + i} later" not in text
        )  # the later MISS on the same entry_id
    assert (
        "QTXT t0 0 hit" not in text
    )  # a hit's own question is not on the second sheet


def test_pass_2_lists_only_the_incorrect_items(tmp_path):
    world = build(tmp_path, n4=5, n3=5)
    out, _ = run_pass1(tmp_path, world, {f"{RUN3}-h0", f"{RUN4}-h1"})
    sheet2(world, out)
    items2 = [
        json.loads(line) for line in (out / "items2.jsonl").read_text().splitlines()
    ]
    expected = {f"{RUN3}-m0", f"{RUN4}-m1"}  # all hits are drawn: two marked, two MISSes
    assert {i["entry_miss_request_id"] for i in items2} == expected
    assert all(len(i["hit_items"]) == 1 for i in items2)


def test_pass_2_refuses_before_pass_1_is_locked(tmp_path):
    world = build(tmp_path)
    out = tmp_path / "audit"
    draw(world, out)
    sheet(world, out)
    with pytest.raises(la.AblationRefused, match="audit-lock first"):
        sheet2(world, out)


def test_lock_refuses_an_unmarked_item_and_a_second_lock(tmp_path):
    world = build(tmp_path)
    out = tmp_path / "audit"
    draw(world, out)
    sheet(world, out)
    with pytest.raises(la.AblationRefused, match="unmarked"):
        la.audit_lock(out_dir=out, now=lambda: NOW, log=quiet)


# -- the number -------------------------------------------------------------------------------------
def test_wilson_against_the_values_of_the_decision():
    three = la.hand_rate(3, 300)
    assert three["rate"] == 0.01
    assert three["wilson95"] == [0.0034, 0.029]  # 1.0 % [0.3, 2.9]
    assert three["holds"] is True and three["certified"] is True
    twelve = la.hand_rate(12, 300)
    assert twelve["rate"] == 0.04
    assert twelve["wilson95"] == [0.023, 0.0686]  # 4.0 % [2.3, 6.9]
    assert twelve["holds"] is True and twelve["certified"] is False
    assert twelve["wilson95"] == select_pqa.wilson(12, 300)


def test_holds_is_at_most_five_percent_and_certified_needs_the_upper_end():
    assert la.hand_rate(15, 300)["holds"] is True  # exactly 5.0 %
    assert la.hand_rate(16, 300)["holds"] is False
    assert la.hand_rate(0, 300)["certified"] is True
    assert (
        la.hand_rate(0, 40)["certified"] is False
    )  # upper end 8.8 %: held, not certified
    assert la.hand_rate(0, 40)["holds"] is True
    assert (
        la.hand_rate(0, 0)["holds"] is False
        and la.hand_rate(0, 0)["certified"] is False
    )


def test_score_counts_k_prime_by_hand_and_writes_both_files(tmp_path):
    """Point 4: hits 0 to 3 marked incorrect; their MISSes marked correct for 0 and 1, incorrect for 2,
    unsure for 3. So k' = 2. Point 3: hit 0 marked incorrect, its MISS correct, hit 1 unsure. k' = 1, n = 4."""
    world = build(tmp_path, n4=5, n3=5)
    wrong = {f"{RUN4}-h{i}" for i in range(4)} | {f"{RUN3}-h0"}
    out = tmp_path / "audit"
    draw(world, out, per_point=5)
    sheet(world, out)
    items = [
        json.loads(line) for line in (out / "items.jsonl").read_text().splitlines()
    ]
    sample = {(r["run_id"], r["verdict_key"]): r for r in read_sample(out)}

    def mark(it):
        rid = sample[(it["run_id"], it["verdict_key"])]["request_id"]
        if rid in wrong:
            return "incorrect"
        return "unsure" if rid == f"{RUN3}-h1" else "correct"

    fill(out / "sheet.md", {it["item"]: mark(it) for it in items})
    la.audit_lock(out_dir=out, now=lambda: "2026-12-02T11:00:00+00:00", log=quiet)
    sheet2(world, out)
    items2 = [
        json.loads(line) for line in (out / "items2.jsonl").read_text().splitlines()
    ]
    word_of_miss = {f"{RUN4}-m2": "incorrect", f"{RUN4}-m3": "unsure"}
    fill(
        out / "sheet2.md",
        {
            i["item"]: word_of_miss.get(i["entry_miss_request_id"], "correct")
            for i in items2
        },
    )
    la.audit_lock2(out_dir=out, now=lambda: "2026-12-02T12:00:00+00:00", log=quiet)
    doc = la.audit_score(
        out_dir=out,
        out_path=tmp_path / "hand-audit.json",
        txt_path=tmp_path / "hand-audit.txt",
        now=lambda: NOW,
        log=quiet,
    )
    p4, p3 = doc["points"]["4-on-off"], doc["points"]["3"]
    assert (p4["n"], p4["incorrect"], p4["k_prime"]) == (5, 4, 2)
    assert (p4["entry_miss_incorrect"], p4["entry_miss_unsure"]) == (1, 1)
    assert p4["hand_a_prime"]["rate"] == 0.4 and p4["hand_a_prime"]["holds"] is False
    assert (p3["n"], p3["unsure"], p3["k_prime"]) == (4, 1, 1)
    assert p3["hand_a_prime"]["rate"] == 0.25
    assert p4["all_hits"] is True
    assert doc["lock_pass1_written_at"] == "2026-12-02T11:00:00+00:00"
    assert doc["lock_pass2_written_at"] == "2026-12-02T12:00:00+00:00"
    text = (tmp_path / "hand-audit.txt").read_text()
    assert (
        "point 4-on-off" in text
        and "point 3" in text
        and "does not hold delta by hand" in text
    )
    on_disk = (tmp_path / "hand-audit.json").read_text()
    assert "TXT" not in on_disk and "TXT" not in text  # counts and hashes only
    with pytest.raises(la.AblationRefused, match="never overwritten"):
        la.audit_score(
            out_dir=out,
            out_path=tmp_path / "hand-audit.json",
            txt_path=tmp_path / "x.txt",
            now=lambda: NOW,
            log=quiet,
        )


def test_score_with_no_incorrect_hit_and_an_empty_second_sheet(tmp_path):
    world = build(tmp_path, n4=5, n3=5)
    out, _ = run_pass1(tmp_path, world, set())
    sheet2(world, out)
    la.audit_lock2(out_dir=out, now=lambda: NOW, log=quiet)
    doc = la.audit_score(
        out_dir=out,
        out_path=tmp_path / "h.json",
        txt_path=tmp_path / "h.txt",
        now=lambda: NOW,
        log=quiet,
    )
    for p in doc["points"].values():
        assert p["k_prime"] == 0 and p["n"] == 5
        assert (
            p["hand_a_prime"]["holds"] is True
            and p["hand_a_prime"]["certified"] is False
        )


def test_score_refuses_a_sheet_changed_after_its_lock(tmp_path):
    world = build(tmp_path, n4=5, n3=5)
    out, _ = run_pass1(tmp_path, world, set())
    sheet2(world, out)
    la.audit_lock2(out_dir=out, now=lambda: NOW, log=quiet)
    with (out / "sheet.md").open("a") as f:
        f.write("\nedited\n")
    with pytest.raises(la.AblationRefused, match="changed after its lock"):
        la.audit_score(
            out_dir=out,
            out_path=tmp_path / "h.json",
            txt_path=tmp_path / "h.txt",
            now=lambda: NOW,
            log=quiet,
        )
