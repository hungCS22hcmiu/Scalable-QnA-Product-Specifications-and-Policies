"""Tests for `select_pqa --dataset v2` (item 6.0b, plan step 2.4, design 3.3).

`v2` keeps `v1`'s draw on the six `v1` leaves (their seed and quota) and adds five departments. A new
leaf is ranked by sha256("v2-item-6.0b:" + asin), takes 13 or 12 of its department's 25 in leaf
order, and a short leaf is filled by fallback step 1. A wrong seed or quota here raises no error: the
draw is still a plausible set of products, only not the pre-registered one. So each rule is pinned by
a value computed in the test, never read back from the code under test.

Fixtures are small hand-made records, never PQA text (they reuse test_select_pqa.py's).
"""

import dataclasses
import hashlib
import json
import re
from pathlib import Path

import build_pqa
import dataset_profile
import pytest
import select_pqa
from test_select_pqa import (
    asin,
    chairs_records,
    fake_chunker,
    product,
    write_interim,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE_MD = (
    REPO_ROOT
    / "docs"
    / "work"
    / "2026-11-15-corpus-v2"
    / "evidence"
    / "department-probe.md"
)
V1_LEAVES = {spec.leaf for spec in build_pqa.LEAVES}


def spec(leaf, department):
    return build_pqa.LeafSpec(
        leaf=leaf,
        department=department,
        bytes=0,
        sha256="0" * 64,
        parsed=0,
        products=0,
        skipped_total=0,
    )


GIZMO_A, GIZMO_B, SOLO = (
    spec("gizmo_a", "gizmos"),
    spec("gizmo_b", "gizmos"),
    spec("solo", "singles"),
)


def sha(seed, a):
    return hashlib.sha256(f"{seed}:{a}".encode()).hexdigest()


def first(asins, seed, n):
    """The first `n` asins by sha256(seed:asin), as the design says, computed here."""
    return sorted(asins, key=lambda a: sha(seed, a))[:n]


def many(start, count):
    """`count` default products, every one eligible, asins from asin(start)."""
    records = []
    for n in range(start, start + count):
        records += product(asin(n))
    return records


def build_world(tmp_path, a_count=6, b_count=4, solo_count=0):
    chairs = many(1, 4)
    leaves = {
        "chairs": ("furniture", chairs),
        "gizmo_a": ("gizmos", many(101, a_count)),
        "gizmo_b": ("gizmos", many(201, b_count)),
    }
    if solo_count:
        leaves["solo"] = ("singles", many(301, solo_count))
    manifest, interim = write_interim(tmp_path, leaves)
    per_product = len(product(asin(1)))
    counts = {
        leaf: len(records) // per_product for leaf, (_, records) in leaves.items()
    }
    # Every default product is eligible and in both of the probe's pools.
    pins = {"capped": dict(counts), "adr002": dict(counts)}
    world = {
        "manifest_path": manifest,
        "interim_dir": interim,
        "draft_dir": tmp_path / "v1-draft",
        "selection_path": tmp_path / "pqa-selection.json",
    }
    return world, pins


def run(world, pins, quota, new_leaves, **over):
    return select_pqa.select(
        **world,
        quota=quota,
        pins=pins,
        chunker=fake_chunker,
        new_leaves=new_leaves,
        **over,
    )


def selected(world):
    """{department: sorted asins} read from the written product files."""
    out = {}
    for path in sorted((world["draft_dir"] / "products").iterdir()):
        _, department, a = path.stem.split("-")
        out.setdefault(department, []).append(a.upper())
    return {d: sorted(v) for d, v in out.items()}


def rule(world):
    return json.loads(world["selection_path"].read_bytes())["rule"]


# =================================================================================================
# A v1 leaf keeps v1's seed and quota
# =================================================================================================
def test_the_six_v1_leaves_keep_v1s_quota_under_v2():
    quota = select_pqa.v2_quota(build_pqa.V2_NEW_LEAVES)
    for leaf, n in select_pqa.QUOTA.items():
        assert quota[leaf] == n
    assert dataset_profile.profile("v2").quota == quota
    assert sum(quota[leaf] for leaf in V1_LEAVES) == 152


def test_no_v1_leaf_gets_a_v2_seed():
    seeds = select_pqa.v2_seeds(build_pqa.V2_NEW_LEAVES)
    assert not set(seeds) & V1_LEAVES
    assert set(seeds) == {s.leaf for s in build_pqa.V2_NEW_LEAVES}
    assert set(seeds.values()) == {"v2-item-6.0b"}


def test_draw_ranks_a_v1_leaf_by_v1s_seed_whatever_the_new_leaves_use():
    eligible = {
        "chairs": [asin(n) for n in range(1, 9)],
        "new": [asin(n) for n in range(11, 19)],
    }
    quota = {"chairs": 3, "new": 3}
    plain = select_pqa.draw(eligible, quota)
    with_seeds = select_pqa.draw(eligible, quota, {"new": select_pqa.V2_SEED})
    assert with_seeds["chairs"] == plain["chairs"]
    assert plain["chairs"] == first(eligible["chairs"], "v1-item-3.2", 3)
    assert with_seeds["new"] == first(eligible["new"], "v2-item-6.0b", 3)


def test_select_draws_the_v1_leaf_by_v1s_seed_and_the_new_leaves_by_the_v2_seed(
    tmp_path,
):
    world, pins = build_world(tmp_path)
    quota = {"chairs": 2, "gizmo_a": 3, "gizmo_b": 2}
    assert run(world, pins, quota, (GIZMO_A, GIZMO_B)) == 0
    got = selected(world)
    assert got["furniture"] == first([asin(n) for n in range(1, 5)], "v1-item-3.2", 2)
    want = first([asin(n) for n in range(101, 107)], "v2-item-6.0b", 3) + first(
        [asin(n) for n in range(201, 205)], "v2-item-6.0b", 2
    )
    assert got["gizmos"] == sorted(want)


# =================================================================================================
# A new leaf is ranked with the v2 seed
# =================================================================================================
def test_the_v2_seed_and_its_rank_are_pinned_to_a_golden_value():
    """Not circular: a changed seed, or a reordered hash input, changes this value."""
    assert select_pqa.V2_SEED == "v2-item-6.0b"
    golden = "797c8738e4ae13aecd00a44401837239ee53250fb69017eeca5cddb51c408ea7"
    assert select_pqa.rank(asin(1), select_pqa.V2_SEED) == golden
    assert hashlib.sha256(b"v2-item-6.0b:B000000001").hexdigest() == golden
    assert select_pqa.rank(asin(1), "v2-item-6.0b") != select_pqa.rank(asin(1))


def test_the_v2_seed_changes_which_products_a_leaf_draws():
    eligible = {"new": [asin(n) for n in range(1, 41)]}
    v1_draw = select_pqa.draw(eligible, {"new": 12})
    v2_draw = select_pqa.draw(eligible, {"new": 12}, {"new": select_pqa.V2_SEED})
    assert v1_draw != v2_draw
    assert v2_draw["new"] == first(eligible["new"], "v2-item-6.0b", 12)


# =================================================================================================
# The quota is 13 / 12 in leaf order; a short leaf is filled from the other
# =================================================================================================
def test_a_new_department_takes_25_split_13_and_12_in_leaf_order():
    quota = select_pqa.v2_quota((GIZMO_A, GIZMO_B, SOLO))
    assert (quota["gizmo_a"], quota["gizmo_b"]) == (13, 12)
    assert quota["solo"] == 25  # one leaf takes the whole department
    assert {k: v for k, v in quota.items() if k in V1_LEAVES} == select_pqa.QUOTA


def test_every_real_v2_department_takes_25_and_the_corpus_is_277():
    quota = select_pqa.v2_quota(build_pqa.V2_NEW_LEAVES)
    by_department = {}
    for s in build_pqa.V2_NEW_LEAVES:
        by_department.setdefault(s.department, []).append(quota[s.leaf])
    assert len(by_department) == 5
    for department, parts in by_department.items():
        assert sum(parts) == 25, department
        assert parts in ([13, 12], [25]), department
    assert sum(quota.values()) == 152 + 5 * 25


def test_the_v2_new_leaves_are_the_final_five_departments_in_the_designs_order():
    """Design 3.3's order, after the terms step dropped wearables, apparel and home-security
    (2026-11-15)."""
    assert [(s.department, s.leaf) for s in build_pqa.V2_NEW_LEAVES] == [
        ("cameras", "slr_camera_lenses"),
        ("cameras", "sports_&_action_video_cameras"),
        ("mattresses", "mattresses"),
        ("mattresses", "bed_frames"),
        ("gaming", "consoles"),
        ("gaming", "games"),
        ("tablets", "tablets"),
        ("monitors", "monitors"),
        ("monitors", "video_projectors"),
    ]
    quota = select_pqa.v2_quota(build_pqa.V2_NEW_LEAVES)
    assert [quota[s.leaf] for s in build_pqa.V2_NEW_LEAVES] == [
        13, 12, 13, 12, 13, 12, 25, 13, 12,
    ]  # fmt: skip


def test_fallback_step_1_moves_a_short_second_leaf_to_the_first():
    quota = {"gizmo_a": 13, "gizmo_b": 12}
    out, notes = select_pqa.fill_short_leaves(
        quota, {"gizmo_a": 20, "gizmo_b": 8}, (GIZMO_A, GIZMO_B)
    )
    assert out == {"gizmo_a": 17, "gizmo_b": 8}
    assert notes == ("step 1: gizmo_b gives its shortfall of 4 to gizmo_a",)


def test_fallback_step_1_moves_a_short_first_leaf_to_the_second():
    quota = {"gizmo_a": 13, "gizmo_b": 12}
    out, notes = select_pqa.fill_short_leaves(
        quota, {"gizmo_a": 10, "gizmo_b": 30}, (GIZMO_A, GIZMO_B)
    )
    assert out == {"gizmo_a": 10, "gizmo_b": 15}
    assert notes == ("step 1: gizmo_a gives its shortfall of 3 to gizmo_b",)


def test_a_leaf_that_is_not_short_changes_nothing():
    quota = {"gizmo_a": 13, "gizmo_b": 12}
    out, notes = select_pqa.fill_short_leaves(
        quota, {"gizmo_a": 13, "gizmo_b": 12}, (GIZMO_A, GIZMO_B)
    )
    assert out == quota and notes == ()


@pytest.mark.parametrize(
    "eligible",
    [
        {"gizmo_a": 5, "gizmo_b": 5},  # both short
        {"gizmo_a": 10, "gizmo_b": 13},  # the other holds its own 12 but not 12 + 3
    ],
)
def test_a_case_the_pre_registration_does_not_cover_is_left_for_draw_to_stop_on(
    eligible,
):
    quota = {"gizmo_a": 13, "gizmo_b": 12}
    out, notes = select_pqa.fill_short_leaves(quota, eligible, (GIZMO_A, GIZMO_B))
    assert out == quota and notes == ()
    with pytest.raises(select_pqa.SelectionStop, match="too few eligible"):
        select_pqa.draw(
            {k: [asin(n) for n in range(v)] for k, v in eligible.items()}, out
        )


def test_a_single_leaf_department_and_a_v1_leaf_are_never_filled():
    quota = {"chairs": 5, "solo": 25}
    out, notes = select_pqa.fill_short_leaves(quota, {"chairs": 1, "solo": 3}, (SOLO,))
    assert out == quota and notes == ()


def test_select_fills_a_short_leaf_from_the_other_and_records_the_move(tmp_path):
    world, pins = build_world(tmp_path, a_count=6, b_count=1)
    quota = {"chairs": 2, "gizmo_a": 3, "gizmo_b": 2}  # gizmo_b has 1 eligible of 2
    assert run(world, pins, quota, (GIZMO_A, GIZMO_B)) == 0
    assert len(selected(world)["gizmos"]) == 4 + 1
    got = rule(world)
    assert got["fallback_applied"] == [
        "step 1: gizmo_b gives its shortfall of 1 to gizmo_a"
    ]
    assert got["quota"] == {"chairs": 2, "gizmo_a": 4, "gizmo_b": 1}
    assert got["quota_preregistered"] == {
        **select_pqa.QUOTA_PREREGISTERED,
        "gizmo_a": 3,
        "gizmo_b": 2,
    }
    assert got["seed"] == "v1-item-3.2"
    assert got["seed_new_leaves"] == "v2-item-6.0b"
    assert got["new_leaves"] == ["gizmo_a", "gizmo_b"]


def test_select_stops_when_a_short_leaf_has_nobody_to_fill_it(tmp_path, capsys):
    world, pins = build_world(tmp_path, a_count=2, b_count=1, solo_count=2)
    quota = {"chairs": 2, "gizmo_a": 3, "gizmo_b": 2, "solo": 5}
    assert run(world, pins, quota, (GIZMO_A, GIZMO_B, SOLO)) == 2
    err = capsys.readouterr().err
    assert "gizmo_a" in err and "solo" in err and "Nothing was written" in err
    assert not world["selection_path"].exists()


def test_select_with_a_full_quota_records_no_move(tmp_path):
    world, pins = build_world(tmp_path)
    quota = {"chairs": 2, "gizmo_a": 3, "gizmo_b": 2}
    assert run(world, pins, quota, (GIZMO_A, GIZMO_B)) == 0
    assert rule(world)["fallback_applied"] == []
    assert rule(world)["quota"] == quota


def test_select_checks_the_new_leaves_pins_too(tmp_path, capsys):
    world, pins = build_world(tmp_path)
    pins["capped"]["gizmo_a"] += 1
    quota = {"chairs": 2, "gizmo_a": 3, "gizmo_b": 2}
    assert run(world, pins, quota, (GIZMO_A, GIZMO_B)) == 2
    assert "gizmo_a: probe pool capped" in capsys.readouterr().err


# =================================================================================================
# --dataset v1 is unchanged
# =================================================================================================
def test_without_new_leaves_select_writes_the_same_bytes_as_before(tmp_path):
    outputs = []
    for name, extra in (("a", {}), ("b", {"new_leaves": ()})):
        root = tmp_path / name
        root.mkdir()
        manifest, interim = write_interim(
            root, {"chairs": ("furniture", chairs_records())}
        )
        world = {
            "manifest_path": manifest,
            "interim_dir": interim,
            "draft_dir": root / "v1-draft",
            "selection_path": root / "pqa-selection.json",
        }
        pins = {"capped": {"chairs": 9}, "adr002": {"chairs": 8}}
        assert (
            select_pqa.select(
                **world, quota={"chairs": 2}, pins=pins, chunker=fake_chunker, **extra
            )
            == 0
        )
        files = {
            p.name: p.read_bytes()
            for p in sorted((world["draft_dir"] / "products").iterdir())
        }
        outputs.append((files, world["selection_path"].read_bytes()))
    # Different folders, so the consumed manifest differs only by what the fixture wrote: compare
    # the product files and the selection's rule block, the part this step touched.
    assert outputs[0][0] == outputs[1][0]
    rules = [json.loads(sel)["rule"] for _, sel in outputs]
    assert rules[0] == rules[1]
    assert "seed_new_leaves" not in rules[0] and "new_leaves" not in rules[0]


def test_draw_and_rank_default_to_v1s_seed():
    eligible = {"x": [asin(n) for n in range(1, 11)]}
    assert select_pqa.draw(eligible, {"x": 4}) == select_pqa.draw(
        eligible, {"x": 4}, None
    )
    assert select_pqa.draw(eligible, {"x": 4}) == select_pqa.draw(
        eligible, {"x": 4}, {}
    )
    assert select_pqa.rank(asin(3)) == select_pqa.rank(asin(3), select_pqa.SEED)
    assert select_pqa.rank(asin(3)) == sha("v1-item-3.2", asin(3))


def test_v1s_constants_are_not_touched_by_the_v2_ones():
    assert select_pqa.SEED == "v1-item-3.2"
    assert set(select_pqa.PROBE_PINS["capped"]) == V1_LEAVES
    assert set(select_pqa.PROBE_PINS["adr002"]) == V1_LEAVES
    assert dataclasses.is_dataclass(build_pqa.LeafSpec)
    assert dataset_profile.profile("v1").quota is select_pqa.QUOTA


# =================================================================================================
# The new leaves' pins
# =================================================================================================
def test_v2_pins_keep_v1s_six_and_add_the_new_leaves():
    pins = select_pqa.v2_pins()
    new = {s.leaf for s in build_pqa.V2_NEW_LEAVES}
    for pool in ("capped", "adr002"):
        assert {k: v for k, v in pins[pool].items() if k in V1_LEAVES} == (
            select_pqa.PROBE_PINS[pool]
        )
        assert set(pins[pool]) == V1_LEAVES | new
        assert set(select_pqa.V2_PROBE_PINS[pool]) == new
    for leaf in new:
        capped = select_pqa.V2_PROBE_PINS["capped"][leaf]
        adr002 = select_pqa.V2_PROBE_PINS["adr002"][leaf]
        assert 0 < adr002 <= capped, leaf


def pool_table(block):
    """`leaf -> (capped, adr002)` from the rows of one pool-count table of the probe record."""
    table = {}
    for line in block.splitlines():
        m = re.match(r"\| `([^`]+)` \| ([\d,]+) \| ([\d,]+) \|", line)
        if m:
            table[m.group(1)] = (
                int(m.group(2).replace(",", "")),
                int(m.group(3).replace(",", "")),
            )
    return table


def test_the_new_leaves_pins_equal_the_probe_record():
    """The department probes wrote their tables from the run, not from the constant.

    The record holds two pool-count tables: the first probe's (seven leaves of the final set and the
    four of the two departments the terms step dropped) and the replacement probe's (four leaves, two
    of them dropped later at the terms step).
    The pins are the final nine; a dropped leaf stays in the record and out of the pins.
    """
    text = PROBE_MD.read_text(encoding="utf-8")
    first = text.split("## The pool counts for `PROBE_PINS`", 1)[1].split("\n## ", 1)[0]
    second = text.split("Pool counts for `V2_PROBE_PINS`:", 1)[1].split("\nFiles (", 1)[
        0
    ]
    table = {**pool_table(first), **pool_table(second)}
    pins = select_pqa.V2_PROBE_PINS
    dropped = {
        "smartwatches",
        "activity_&_fitness_trackers",
        "fashion_sneakers",
        "jeans",
        "home_security_systems",
        "dome_cameras",
    }
    assert set(table) - set(pins["capped"]) == dropped
    assert not dropped & set(pins["capped"]) and not dropped & set(pins["adr002"])
    assert {leaf: table[leaf] for leaf in pins["capped"]} == {
        leaf: (pins["capped"][leaf], pins["adr002"][leaf]) for leaf in pins["capped"]
    }
    assert len(pins["capped"]) == len(pins["adr002"]) == 9


def test_main_hands_the_new_leaves_pins_and_quota_to_select_under_v2(monkeypatch):
    calls = []
    monkeypatch.setattr(select_pqa, "select", lambda *a, **k: calls.append((a, k)) or 0)
    assert select_pqa.main(["--dataset", "v2"]) == 0
    _, kwargs = calls[0]
    assert kwargs["new_leaves"] == build_pqa.V2_NEW_LEAVES
    assert (
        kwargs["new_leaves"]
        == dataset_profile.profile("v2").leaves[len(build_pqa.LEAVES) :]
    )
    assert kwargs["pins"] == select_pqa.v2_pins()
    assert kwargs["quota"] == select_pqa.v2_quota(build_pqa.V2_NEW_LEAVES)
