"""Tests for the v2 code path of the workload builder (item 6.0b, plan step 5.1; design 3.6).

The failures guarded here raise no error. A `v1` unit that changes split when new units join leaks
the split. A `v1` row that answers a different `v2` task gives plausible queries with wrong labels.
A floor met by a miscount gives a workload that looks complete. So the builder is shown to keep
`v1`'s splits and fields when it is given the new departments, and each new rule (R10 - R13) is
shown on one side of its edge.

Products and questions are synthetic (invented names, no PQA text). The policy documents are the
tracked, author-written `data/policies-v1/` and the two `cameras` documents of `data/policies-v2/`.
"""

import csv
import hashlib
import json
import shutil
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import build_workload as bw
import dataset_profile
import pytest
from build_workload import (
    SPLITS,
    Context,
    Task,
    V2Plan,
    WorkloadStop,
    assign_split,
    build,
    check_row,
    check_tasks,
    construct,
    embed_all,
    load_inputs,
    plan_cells,
)
from test_build_workload import (
    NAMES,
    POLICY_DIR,
    _auto_layer,
    _auto_row,
    _cond_word,
    _fake_embed,
    _items,
    _tag,
)

REPO = Path(__file__).resolve().parents[2]
POLICIES_V2 = REPO / "data" / "policies-v2"

# =================================================================================================
# A synthetic v2: the v1 fixture of test_build_workload, plus one new department, cameras, in two
# leaves (three lenses and two action cameras), with two answerable questions a product.
# =================================================================================================
CAMERAS = [
    (
        "product-cameras-l1",
        "lenses",
        "Lumo 50mm F1.8 Prime Lens for Canon EF",
        {
            "Feature 1": "Focal length is 50mm with a widest aperture of f/1.8",
            "Feature 2": "Weighs only 160 grams without the caps",
            "Description": "A small prime lens for portraits.",
        },
    ),
    (
        "product-cameras-l2",
        "lenses",
        "Lumo 50mm F1.4 Prime Lens for Canon EF",
        {
            "Feature 1": "Focal length is 50mm with a widest aperture of f/1.4",
            "Feature 2": "Weighs 290 grams without the caps",
            "Description": "A bright prime lens for low light.",
        },
    ),
    (
        "product-cameras-l3",
        "lenses",
        "Brisa 85mm Portrait Lens for Nikon Z",
        {
            "Feature 1": "Focal length is 85mm with a widest aperture of f/1.8",
            "Feature 2": "Weighs 470 grams with the hood",
            "Description": "A longer lens for head and shoulders shots.",
        },
    ),
    (
        "product-cameras-a1",
        "action",
        "Vexa Action Camera 4K Waterproof",
        {
            "Feature 1": "Waterproof down to 10 metres without a case",
            "Feature 2": "Battery lasts 90 minutes of 4K video",
            "Description": "A small camera for sport and travel.",
        },
    ),
    (
        "product-cameras-a2",
        "action",
        "Vexa Action Camera 5K Waterproof Black",
        {
            "Feature 1": "Waterproof down to 12 metres without a case",
            "Feature 2": "Battery lasts 70 minutes of 5K video",
            "Description": "A camera with a bigger sensor.",
        },
    ),
]
CAMERA_LINES = [
    ("product-cameras-l1", 1, "What is the focal length?", "spec", True),
    ("product-cameras-l1", 2, "How much does it weigh?", "spec", True),
    ("product-cameras-l1", 3, "How long is the warranty on this lens?", "policy", None),
    ("product-cameras-l2", 1, "What is the focal length?", "spec", True),
    ("product-cameras-l2", 2, "How much does it weigh?", "spec", True),
    ("product-cameras-l3", 1, "What is the focal length?", "spec", True),
    ("product-cameras-l3", 2, "How much does it weigh?", "spec", True),
    ("product-cameras-a1", 1, "How deep can it go?", "spec", True),
    ("product-cameras-a1", 2, "How long does the battery last?", "spec", True),
    ("product-cameras-a2", 1, "How deep can it go?", "spec", True),
    ("product-cameras-a2", 2, "How long does the battery last?", "spec", True),
]
CAMERA_NAMES = {
    "product-cameras-l1": "Lumo 50mm F1.8",
    "product-cameras-l2": "Lumo 50mm F1.4",
    "product-cameras-l3": "Brisa 85mm",
    "product-cameras-a1": "Vexa 4K",
    "product-cameras-a2": "Vexa 5K",
}
CAMERA_EVIDENCE = {
    "product-cameras-l1:1": (
        "50mm.",
        "Focal length is 50mm with a widest aperture of f/1.8",
    ),
    "product-cameras-l1:2": ("160 grams.", "Weighs only 160 grams without the caps"),
    "product-cameras-l2:1": (
        "50mm.",
        "Focal length is 50mm with a widest aperture of f/1.4",
    ),
    "product-cameras-l2:2": ("290 grams.", "Weighs 290 grams without the caps"),
    "product-cameras-l3:1": (
        "85mm.",
        "Focal length is 85mm with a widest aperture of f/1.8",
    ),
    "product-cameras-l3:2": ("470 grams.", "Weighs 470 grams with the hood"),
    "product-cameras-a1:1": (
        "10 metres.",
        "Waterproof down to 10 metres without a case",
    ),
    "product-cameras-a1:2": ("90 minutes.", "Battery lasts 90 minutes of 4K video"),
    "product-cameras-a2:1": (
        "12 metres.",
        "Waterproof down to 12 metres without a case",
    ),
    "product-cameras-a2:2": ("70 minutes.", "Battery lasts 70 minutes of 5K video"),
}


def _v2_items():
    yield from _items()
    for doc_id, _leaf, title, specs in CAMERAS:
        yield (
            "product",
            {"doc_id": doc_id, "title": title, "category": "cameras", "specs": specs},
        )
    leaf = {doc_id: leaf for doc_id, leaf, _t, _s in CAMERAS}
    for doc_id, line_no, text, tag, r2 in CAMERA_LINES:
        yield (
            "question",
            {
                "doc_id": doc_id,
                "department": "cameras",
                "leaf": leaf[doc_id],
                "line_no": line_no,
                "question_text": text,
                "question_type": "WH",
                "tag": tag,
                "r2_answerable": r2,
            },
        )


@pytest.fixture(scope="module")
def policy_dir(tmp_path_factory):
    """v1's 12 documents and the two cameras documents: what `plan_cells` needs for 5 departments."""
    out = tmp_path_factory.mktemp("policies")
    for path in POLICY_DIR.glob("*.json"):
        shutil.copy(path, out)
    for name in ("policy-return-cameras", "policy-warranty-cameras"):
        shutil.copy(POLICIES_V2 / f"{name}.json", out)
    return out


def _row(task, inputs, layer, swap=None):
    """`test_build_workload._auto_row`, taught the cameras, R10's rewrite and a swap hook."""
    key, t, c = task.key, task.type, task.context
    names = bw.short_names(layer)
    if t == "name" and task.group in CAMERA_NAMES:
        return {"key": key, "type": t, "name": CAMERA_NAMES[task.group]}
    if t in ("label", "relabel") and c["ref"] in CAMERA_EVIDENCE:
        a, e = CAMERA_EVIDENCE[c["ref"]]
        return {"key": key, "type": t, "answerable": True, "answer": a, "evidence": e}
    if t == "retarget":
        word = _cond_word(inputs, c["cell"].doc_id)
        return {
            "key": key,
            "type": t,
            "question": f"What applies to the {names[task.group]} {word} case {_tag(key)}?",
        }
    row = (
        _auto_row(task, inputs, layer)
        if t != "name"
        else {"key": key, "type": t, "name": NAMES[task.group]}
    )
    if t == "swap" and swap is not None:
        row.update(swap(task))
    return row


def _fill(inputs, layer, swap=None):
    """Every open task of every round answered, until none is open (the next round opens as the
    last one closes)."""
    for round_ in bw.ROUNDS:
        while True:
            tasks = bw.open_tasks(inputs, layer, round_)
            if not tasks:
                break
            for task in tasks:
                row = _row(task, inputs, layer, swap)
                layer[task.key] = {
                    **row,
                    **bw.derived(task, inputs),
                    "_batch": "t",
                    "_round": round_,
                }
    return layer


@dataclass
class World:
    inputs1: bw.Inputs  # v1's four departments, no plan
    layer1: dict
    built1: bw.Workload
    inputs2: bw.Inputs  # plus cameras, with the plan
    layer2: dict
    built2: bw.Workload
    split_map: dict


@pytest.fixture(scope="module")
def world(policy_dir):
    mp = pytest.MonkeyPatch()
    mp.setattr(
        bw, "MIN_TWINS_PER_SPLIT", 1
    )  # nine products cannot reach 30 twins a split
    try:
        inputs1 = load_inputs(_items(), POLICY_DIR)
        layer1 = _auto_layer(inputs1)
        built1 = build(inputs1, layer1, embed_all(inputs1, layer1, _fake_embed))
        split_map = {r.split_unit: r.split for r in built1.records}
        inputs2 = load_inputs(_v2_items(), policy_dir, V2Plan(split_map))
        layer2 = _fill(
            inputs2, dict(layer1)
        )  # v1's rows first, as the real copy of the model layer
        built2 = build(inputs2, layer2, embed_all(inputs2, layer2, _fake_embed))
        yield World(inputs1, layer1, built1, inputs2, layer2, built2, split_map)
    finally:
        mp.undo()


# =================================================================================================
# The split: v1's units stay where v1 put them
# =================================================================================================
def test_every_v1_query_keeps_its_split_and_fields_when_the_new_department_joins(world):
    """Done condition 5, as a test: split, question, product_id, doc_ids, cluster_id, stratum and
    pair_of of a v1 query, except the 16 that R10 re-targets (design failure modes 1 and 4)."""
    by_id = {r.qa_id: r for r in world.built2.records}
    retargeted = []
    for r1 in world.built1.records:
        r2 = by_id[r1.qa_id]
        assert (r2.split, r2.doc_ids, r2.cluster_id, r2.stratum, r2.pair_of) == (
            r1.split,
            r1.doc_ids,
            r1.cluster_id,
            r1.stratum,
            r1.pair_of,
        ), r1.qa_id
        if (r2.question, r2.product_id) != (r1.question, r1.product_id):
            retargeted.append(r1.qa_id)
    assert len(retargeted) == 2 * bw.TWIN_WORDINGS_DEPT
    assert all(":dept-w" in q and by_id[q].product_id for q in retargeted)
    assert all(
        world.built1.records and r.product_id is None
        for r in world.built1.records
        if r.qa_id in retargeted
    )


def test_the_rule_alone_would_have_moved_a_v1_unit(world, policy_dir):
    """The test above means something only if the unpinned rule moves a v1 unit when the new
    department joins: that is the leak the pin closes."""
    unpinned = load_inputs(_v2_items(), policy_dir, None)
    moved = [
        u
        for u, s in assign_split(world.built2.records, unpinned).items()
        if u in world.split_map and world.split_map[u] != s
    ]
    assert moved


def _record(unit, department, doc="product-x"):
    return bw.Record(
        f"q-{unit}",
        "?",
        (doc,),
        None,
        "c",
        unit,
        "seed",
        "claude",
        True,
        None,
        department,
    )


def _stub_inputs(split_map, products=()):
    inputs = bw.Inputs(
        products={
            d: bw.Product(d, dept, leaf, "t", (), False) for d, dept, leaf in products
        },
        pool={},
        policies={},
        sections={},
        v2=V2Plan(split_map),
    )
    return inputs


def test_new_units_go_through_the_rule_and_continue_from_v1s_count():
    """Policy units alternate from `4 + v1's non-twin policy units` (v1 counted 4 twin units first)."""
    twin = [u for _, us in bw.TWIN_UNIT_PAIRS for u in us]
    pinned = {u: "test" for u in twin} | {
        "u-phones-warranty-what": "validation",
        "u-product-p1": "test",
    }
    inputs = _stub_inputs(
        pinned,
        [("product-n1", "cameras", "lenses"), ("product-n2", "cameras", "lenses")],
    )
    new = ["u-cameras-term", "u-cameras-return-what"]
    records = [_record(u, "cameras", "policy-return-cameras") for u in new]
    records += [
        _record("u-phones-warranty-what", "phones", "policy-warranty-phones-domestic"),
        _record("u-product-p1", "phones", "product-p1"),
        _record("u-product-n1", "cameras", "product-n1"),
    ]
    split_of = assign_split(records, inputs)
    # v1 pinned: its non-twin policy unit and its product unit keep what the map says.
    assert (
        split_of["u-phones-warranty-what"] == "validation"
        and split_of["u-product-p1"] == "test"
    )
    # Continuing: 4 twins + 1 non-twin policy unit = 5, so the first new unit takes SPLITS[5 % 2].
    ordered = sorted(new, key=lambda u: ("cameras", bw.h("policy-unit", u)))
    assert [split_of[u] for u in ordered] == [SPLITS[5 % 2], SPLITS[6 % 2]]
    # A new product unit goes to the split with fewer queries so far in its department.
    totals = {s: sum(1 for u in new if split_of[u] == s) for s in SPLITS}
    assert split_of["u-product-n1"] == min(
        SPLITS, key=lambda s: (totals[s], SPLITS.index(s))
    )


def test_a_v2_build_without_the_split_map_stops():
    inputs = _stub_inputs(None)
    with pytest.raises(WorkloadStop, match="split map is not loaded"):
        assign_split([_record("u-x", "phones")], inputs)


def _write_v1(tmp_path, records, tamper=False):
    whole = tmp_path / "workload-v1.json"
    whole.write_text(json.dumps(records))
    digest = hashlib.sha256(whole.read_bytes()).hexdigest()
    manifest = tmp_path / "workload-manifest.json"
    manifest.write_text(
        json.dumps({"outputs": {"workload-v1.json": "0" * 64 if tamper else digest}})
    )
    return whole, manifest


def test_the_v1_split_map_is_pinned_to_v1s_manifest(tmp_path):
    rows = [
        {"split_unit": "u-a", "split": "validation"},
        {"split_unit": "u-a", "split": "validation"},
        {"split_unit": "u-b", "split": "test"},
    ]
    assert bw.load_v1_split_map(*_write_v1(tmp_path, rows)) == {
        "u-a": "validation",
        "u-b": "test",
    }
    with pytest.raises(WorkloadStop, match="not pinned"):
        bw.load_v1_split_map(*_write_v1(tmp_path, rows, tamper=True))
    with pytest.raises(WorkloadStop, match="does not exist"):
        bw.load_v1_split_map(
            tmp_path / "nowhere.json", tmp_path / "workload-manifest.json"
        )
    two = [
        {"split_unit": "u-a", "split": "validation"},
        {"split_unit": "u-a", "split": "test"},
    ]
    with pytest.raises(WorkloadStop, match="in two splits"):
        bw.load_v1_split_map(*_write_v1(tmp_path, two))


def test_v1s_real_split_map_matches_its_tracked_manifest():
    """The pin on the real file (skipped where the gitignored workload is not on disk)."""
    whole = REPO / "data" / "workload-v1.json"
    if not whole.is_file():
        pytest.skip("data/workload-v1.json is gitignored and not on this machine")
    pinned = bw.load_v1_split_map(whole, REPO / "data" / bw.MANIFEST_NAME)
    assert len(pinned) == 118 and set(pinned.values()) == set(SPLITS)


# =================================================================================================
# v1's task list is v1's, with the new tasks beside it (failure mode 4)
# =================================================================================================
def test_v1_departments_open_exactly_the_tasks_v1_opened(world):
    plain = {
        t.key for r in bw.ROUNDS for t in bw.all_tasks(world.inputs1, world.layer1)[r]
    }
    planned = load_inputs(_items(), POLICY_DIR, V2Plan())
    with_plan = {
        t.key for r in bw.ROUNDS for t in bw.all_tasks(planned, world.layer1)[r]
    }
    assert plain <= with_plan
    extra = with_plan - plain
    assert extra and all(k.startswith("retarget:") for k in extra)
    assert (
        len(extra) == 2 * bw.TWIN_WORDINGS_DEPT
    )  # the 16 department-level laptops wordings


# =================================================================================================
# R10 (v2): no query without a product
# =================================================================================================
def test_r10_takes_the_product_by_the_hash_of_the_query_id(world):
    inputs, layer = world.inputs2, world.layer2
    eligible = bw.eligible_products(inputs, layer, "laptops")
    assert eligible == ["product-laptops-o14", "product-laptops-v15"]
    for qa_id in (
        "q-policy-return-laptops-new:term:dept-w1",
        "q-policy-return-laptops-renewed:term:dept-w8",
    ):
        n = int(hashlib.sha256(("v2-R10:" + qa_id).encode()).hexdigest(), 16)
        assert (
            bw.retarget_product(inputs, layer, qa_id, "laptops")
            == eligible[n % len(eligible)]
        )
    picks = {
        bw.retarget_product(inputs, layer, f"q-x-w{i}", "laptops") for i in range(20)
    }
    assert picks == set(
        eligible
    )  # both are reachable, so the hash is spreading and not constant


def test_r10_skips_a_risky_product_and_one_whose_name_holds_a_condition_word(
    policy_dir,
):
    items = list(_items())
    items.append(
        (
            "product",
            {
                "doc_id": "product-laptops-x9",
                "title": "Orbis Refurbished Laptop",
                "category": "laptops",
                "specs": {"Feature 1": "Light"},
            },
        )
    )
    items.append(
        (
            "question",
            {
                "doc_id": "product-laptops-x9",
                "department": "laptops",
                "leaf": "traditional_laptops",
                "line_no": 1,
                "question_text": "Is it light?",
                "question_type": "WH",
                "tag": "spec",
                "r2_answerable": True,
            },
        )
    )
    inputs = load_inputs(iter(items), POLICY_DIR, V2Plan())
    layer = {
        f"name:{d}": {"key": f"name:{d}", "type": "name", "doc_id": d, "name": n}
        for d, n in NAMES.items()
    }
    layer["name:product-laptops-x9"] = {
        "key": "name:product-laptops-x9",
        "type": "name",
        "doc_id": "product-laptops-x9",
        "name": "Orbis Renewed",
    }
    assert bw.eligible_products(inputs, layer, "laptops") == [
        "product-laptops-o14",
        "product-laptops-v15",
    ]


def test_r10_opens_one_task_a_wording_on_the_sheet_of_its_product(world):
    tasks = bw.retarget_tasks(world.inputs2, world.layer2)
    assert len(tasks) == 2 * bw.TWIN_WORDINGS_DEPT
    for t in tasks:
        assert t.key == f"retarget:{t.context['qa_id']}" and t.round == "write"
        assert world.inputs2.products[t.group].department == "laptops"
        assert t.group == bw.retarget_product(
            world.inputs2, world.layer2, t.context["pick"], "laptops"
        )


def _dept_cells(world):
    return {
        c.cell_id: c
        for c in plan_cells(world.inputs2, world.layer2)
        if c.variant == "dept"
    }


def test_r10_the_two_sides_of_a_pair_hash_the_smaller_qa_id_and_share_one_product(world):
    cells = _dept_cells(world)
    new = cells["policy-return-laptops-new:term:dept"]
    renewed = cells["policy-return-laptops-renewed:term:dept"]
    assert new.pair_cell == renewed.cell_id and renewed.pair_cell == new.cell_id
    tasks = {t.context["qa_id"]: t for t in bw.retarget_tasks(world.inputs2, world.layer2)}
    for i in range(bw.TWIN_WORDINGS_DEPT):
        a, b = f"q-{new.cell_id}-w{i + 1}", f"q-{renewed.cell_id}-w{i + 1}"
        assert bw.retarget_pick_id(new, i) == bw.retarget_pick_id(renewed, i) == min(a, b)
        assert tasks[a].group == tasks[b].group  # one product for the pair
        assert tasks[a].context["pick"] == tasks[b].context["pick"] == min(a, b)
        assert tasks[a].group == bw.retarget_product(
            world.inputs2, world.layer2, min(a, b), "laptops"
        )
    # Both laptops are eligible, so independent hashes would split some of 8 pairs (a chance of
    # 1 in 256 that none splits): the pairs differ among themselves in which product they take.
    assert {t.group for t in tasks.values()} == {"product-laptops-o14", "product-laptops-v15"}


def test_r10_an_unpaired_query_keeps_its_own_hash():
    own = bw.Cell("policy-x:term:dept", "policy-x", "term", "dept", (), 8)
    assert bw.retarget_pick_id(own, 2) == "q-policy-x:term:dept-w3"
    paired = bw.Cell(
        "policy-x:term:dept", "policy-x", "term", "dept", (), 8, pair_cell="policy-a:term:dept"
    )
    assert bw.retarget_pick_id(paired, 2) == "q-policy-a:term:dept-w3"  # the smaller


def test_the_built_r10_pairs_name_one_product(world):
    by_id = {r.qa_id: r for r in world.built2.records}
    recs = [r for r in world.built2.records if ":dept-w" in r.qa_id]
    assert len(recs) == 2 * bw.TWIN_WORDINGS_DEPT
    for r in recs:
        assert by_id[r.pair_of].product_id == r.product_id


def _retarget_task(world, side="new", n=1):
    return next(
        t
        for t in bw.retarget_tasks(world.inputs2, world.layer2)
        if t.context["qa_id"] == f"q-policy-return-laptops-{side}:term:dept-w{n}"
    )


def test_a_retarget_row_must_name_the_product_and_its_own_condition(world):
    task = _retarget_task(world)
    name = bw.short_names(world.layer2)[task.group]
    ctx = Context(world.inputs2, world.layer2)
    keep = " ".join(sorted(bw.digits_besides(task.context["wording"], name)))  # the wording's numbers
    assert keep  # the fixture's wordings carry one, as the real ones carry "30 days"
    good = {
        "key": task.key,
        "type": "retarget",
        "question": f"Can I return the {name} if it is new, case {keep}?",
    }
    assert check_row(good, task, ctx) == []
    no_name = {**good, "question": f"Can I return a laptop if it is new, case {keep}?"}
    assert any("does not name the product" in p for p in check_row(no_name, task, ctx))
    other = {**good, "question": f"Can I return the {name} if it is renewed, case {keep}?"}
    assert any("renewed" in p for p in check_row(other, task, ctx))
    none = {**good, "question": f"Can I return the {name}, case {keep}?"}
    assert any("does not name its condition" in p for p in check_row(none, task, ctx))


def test_a_retarget_row_may_not_change_a_number_of_the_wording(world):
    task = _retarget_task(world)
    name = bw.short_names(world.layer2)[task.group]
    ctx = Context(world.inputs2, world.layer2)
    row = {
        "key": task.key,
        "type": "retarget",
        "question": f"Can I return the {name} if it is new, case 99?",
    }
    assert any("digits differ" in p for p in check_row(row, task, ctx))
    assert any("(R3)" in p for p in check_row(row, task, ctx))


def test_the_built_r10_queries_keep_their_cluster_and_unit_and_gain_a_product(world):
    recs = [r for r in world.built2.records if ":dept-w" in r.qa_id]
    assert len(recs) == 2 * bw.TWIN_WORDINGS_DEPT
    for r in recs:
        assert (
            r.product_id
            and world.inputs2.products[r.product_id].department == "laptops"
        )
        assert r.split_unit == "u-laptops-term" and r.stratum == "B-within"
        assert (
            r.probe_kind == "condition-department"
            and r.pair_of
            and r.cluster_id.startswith("c-policy-return-laptops")
        )
    assert all(
        r.product_id for r in world.built2.records
    )  # v2: no query without a product


# =================================================================================================
# R11 (real wording first)
# =================================================================================================
def test_r11_a_real_question_that_names_another_condition_does_not_fit(world):
    inputs = world.inputs2
    unopened = "policy-return-phones-unopened"
    assert bw.condition_clash(inputs, "Can I return it if it is opened?", unopened)
    assert not bw.condition_clash(
        inputs, "Can I return it if it is unopened?", unopened
    )
    assert not bw.condition_clash(inputs, "Can I return it within a month?", unopened)
    assert bw.condition_clash(
        inputs, "Is there a warranty on it?", unopened
    )  # another kind
    assert not bw.condition_clash(
        world.inputs1 and inputs,
        "How long is the warranty on this lens?",
        "policy-warranty-cameras",
    )


def _warranty_term_cell(world):
    return next(
        c
        for c in plan_cells(world.inputs2, world.layer2)
        if c.cell_id == "policy-warranty-cameras:term"
    )


def test_r11_a_cell_with_a_fitting_real_question_cannot_be_written_by_claude(world):
    cell = _warranty_term_cell(world)
    assert bw.cell_sources(world.inputs2, world.layer2, cell) == [
        "product-cameras-l1:3"
    ]
    task = Task(f"cell:{cell.cell_id}", "cell", "write", "cameras", {"cell": cell})
    ctx = Context(world.inputs2, world.layer2)
    wording = "How long is the warranty on {name}?"
    claude = {
        "key": task.key,
        "type": "cell",
        "wordings": [wording],
        "origin": "claude",
        "source": None,
    }
    assert any("R11" in p for p in check_row(claude, task, ctx))
    real = {**claude, "origin": "pqa-template", "source": "product-cameras-l1:3"}
    assert check_row(real, task, ctx) == []
    # v1 has no such rule: the same row on v1's own cell is accepted there, and refused in v2.
    cell_id = "policy-warranty-phones-domestic:term"
    wording = "How long is the domestic warranty on {name}?"
    ids = {}
    for label, inputs, layer in (
        ("v1", world.inputs1, world.layer1),
        ("v2", world.inputs2, world.layer2),
    ):
        phones = next(c for c in plan_cells(inputs, layer) if c.cell_id == cell_id)
        assert bw.cell_sources(inputs, layer, phones)
        task = Task(f"cell:{cell_id}", "cell", "write", "phones", {"cell": phones})
        row = {**claude, "key": task.key, "wordings": [wording]}
        ids[label] = check_row(row, task, Context(inputs, layer))
    assert ids["v1"] == []
    assert any("R11" in p for p in ids["v2"])


def test_r11_a_source_naming_another_condition_is_refused_in_v2(world):
    cell = next(
        c
        for c in plan_cells(world.inputs2, world.layer2)
        if c.cell_id == "policy-return-phones-unopened:term"
    )
    line = world.inputs2.pool["product-phones-z1:5"]
    clash = bw.PoolLine(
        line.doc_id,
        5,
        line.department,
        "Can I return it if it is opened?",
        line.question_type,
        "policy",
        None,
    )
    inputs = world.inputs2
    inputs.pool[clash.ref] = clash
    try:
        layer = dict(world.layer2)
        layer["policy:product-phones-z1:5"] = {
            **layer["policy:product-phones-z1:5"],
            "assign": "policy-return-phones-unopened",
            "shape": "term",
        }
        assert bw.cell_sources(inputs, layer, cell) == []
        inputs.v2, plan = None, inputs.v2
        try:
            assert bw.cell_sources(inputs, layer, cell) == [
                "product-phones-z1:5"
            ]  # v1 lists it
        finally:
            inputs.v2 = plan
    finally:
        inputs.pool["product-phones-z1:5"] = line


# =================================================================================================
# R12: the swap partner
# =================================================================================================
def test_title_cosine_is_one_for_the_same_title_and_zero_for_none_shared(world):
    inputs = world.inputs2
    assert bw.title_cosine(
        inputs, "product-cameras-l1", "product-cameras-l1"
    ) == pytest.approx(1.0)
    assert bw.title_cosine(inputs, "product-cameras-l1", "product-phones-z1") == 0.0
    assert bw.title_cosine(
        inputs, "product-cameras-l1", "product-cameras-l2"
    ) > bw.title_cosine(inputs, "product-cameras-l1", "product-cameras-l3")


def test_r12_candidates_are_same_leaf_products_best_title_cosine_first(
    world, monkeypatch
):
    monkeypatch.setattr(bw, "R12_PARTNERS", 5)
    assert bw.r12_candidates(world.inputs2, "product-cameras-l1") == [
        "product-cameras-l2",
        "product-cameras-l3",
    ]  # the action cameras are another leaf
    assert bw.r12_candidates(world.inputs2, "product-cameras-a1") == [
        "product-cameras-a2"
    ]
    monkeypatch.setattr(bw, "R12_PARTNERS", 1)
    assert bw.r12_candidates(world.inputs2, "product-cameras-l1") == [
        "product-cameras-l2"
    ]


def test_r12_partner_is_the_highest_title_cosine_whose_answer_differs():
    ranked = ["b", "c", "d"]  # best title cosine first
    assert bw.r12_partner(ranked, {"b": True, "c": True, "d": True}) == "b"
    assert bw.r12_partner(ranked, {"b": False, "c": True, "d": True}) == "c"
    assert bw.r12_partner(ranked, {"b": False, "c": False, "d": True}) == "d"
    assert bw.r12_partner(ranked, {"b": False, "c": False, "d": False}) is None
    assert bw.r12_partner(ranked, {}) is None
    assert bw.r12_partner([], {"b": True}) is None


def test_r12_asks_only_for_new_departments_and_at_most_r12_partners_a_seed(
    world, monkeypatch
):
    tasks = [t for t in check_tasks(world.inputs2, world.layer2) if t.type == "swap"]
    from_cameras = [t for t in tasks if t.context["from"].startswith("product-cameras")]
    assert from_cameras
    per_seed: dict = {}
    for t in from_cameras:
        a, ref = t.context["from"], t.context["ref"]
        assert world.inputs2.products[t.group].leaf == world.inputs2.products[a].leaf
        per_seed.setdefault(ref, []).append(t.group)
    assert all(
        len(v) <= bw.R12_PARTNERS and len(set(v)) == len(v) for v in per_seed.values()
    )
    # v1's four departments keep v1's both-ways pairs: no R12 task is from a v1 product.
    v1_keys = {
        t.key for t in check_tasks(world.inputs1, world.layer1) if t.type == "swap"
    }
    assert {
        t.key for t in tasks if not t.context["from"].startswith("product-cameras")
    } == v1_keys


def test_the_r12_quota_is_per_leaf_and_does_not_move_with_the_seed_rows(
    world, monkeypatch
):
    pairs = bw.r12_pairs(world.inputs2, world.layer2)
    assert len({p for p in pairs}) == len(pairs) and pairs
    assert all(world.inputs2.products[a].department == "cameras" for a, _ in pairs)
    monkeypatch.setattr(bw, "R12_PAIRS_PER_LEAF", 1)
    capped = bw.r12_pairs(world.inputs2, world.layer2)
    assert len(capped) == 2  # one a leaf, two leaves
    assert {world.inputs2.products[a].leaf for a, _ in capped} == {"lenses", "action"}
    assert set(capped) <= set(pairs)
    without_seeds = {k: v for k, v in world.layer2.items() if v["type"] != "seed"}
    assert bw.r12_pairs(world.inputs2, without_seeds) == capped  # from the labels alone


def _swap_policy(differs):
    """A swap hook: `differs(a, ref, b)` says whether partner b's record gives another value."""

    def hook(task):
        c = task.context
        if differs(c["from"], c["ref"], task.group):
            return {"answerable": True, "answer": "Another.", "same_answer": False}
        return {"answerable": True, "answer": "Maybe.", "same_answer": True}

    return hook


def _build_with(world, policy_dir, swap, monkeypatch):
    monkeypatch.setattr(bw, "MIN_TWINS_PER_SPLIT", 1)
    inputs = load_inputs(_v2_items(), policy_dir, V2Plan(world.split_map))
    layer = _fill(inputs, dict(world.layer1), swap)
    records, drops = construct(inputs, layer)
    return inputs, layer, records, drops


def test_the_build_keeps_the_first_partner_whose_answer_differs(
    world, policy_dir, monkeypatch
):
    first = bw.r12_candidates(world.inputs2, "product-cameras-l1")[0]
    # A swap to the best-cosine partner has the same answer, so the build goes on to the next one.
    inputs, layer, records, _drops = _build_with(
        world,
        policy_dir,
        _swap_policy(lambda a, ref, b: not (a == "product-cameras-l1" and b == first)),
        monkeypatch,
    )
    by_id = {r.qa_id: r for r in records}
    for ref in (r for a, r in bw.r12_pairs(inputs, layer) if a == "product-cameras-l1"):
        line = inputs.pool[ref].line_no
        seed_id = f"q-product-cameras-l1-{line}-seed"
        probes = [
            r for r in records if r.pair_of == seed_id and r.probe_kind == "name-swap"
        ]
        assert len(probes) == 1
        probe = probes[0]
        assert probe.product_id != first and probe.product_id in bw.r12_candidates(
            inputs, "product-cameras-l1"
        )
        assert (probe.probe_kind, probe.origin, probe.role) == (
            "name-swap",
            "pqa-template",
            "probe",
        )
        assert probe.qa_id == f"q-{probe.product_id}-x-product-cameras-l1-{line}"
        assert probe.cluster_id == f"c-{probe.product_id}-x-product-cameras-l1-{line}"
        assert by_id[seed_id].product_id == "product-cameras-l1"


def test_the_build_drops_a_pair_when_no_partner_answers_differently(
    world, policy_dir, monkeypatch
):
    inputs, layer, records, drops = _build_with(
        world,
        policy_dir,
        _swap_policy(lambda a, ref, b: a != "product-cameras-l1"),
        monkeypatch,
    )
    assert not [
        r
        for r in records
        if r.pair_of
        and r.pair_of.startswith("q-product-cameras-l1-")
        and r.probe_kind == "name-swap"
    ]
    n = sum(1 for a, _ in bw.r12_pairs(inputs, layer) if a == "product-cameras-l1")
    assert drops["name swap: no partner answers with a different value (R12)"] >= n


def test_a_built_r12_probe_is_b_cross_and_never_same_answer(world):
    probes = [
        r
        for r in world.built2.records
        if r.probe_kind in ("name-swap", "name-swap-same")
        and r.product_id.startswith("product-cameras")
    ]
    assert probes and {r.probe_kind for r in probes} == {"name-swap"}
    assert {r.stratum for r in probes} == {"B-cross"}


# =================================================================================================
# R12's placement: a name-swap probe joins its seed's unit (design 4, decision of 2026-11-16)
# =================================================================================================
def _swap_rec(probe_unit, seed, dept="cameras", kind="name-swap", n=0):
    """A probe of department `dept` in `probe_unit`, paired with the record `seed`."""
    return bw.Record(
        f"swap-{probe_unit}-{n}",
        "?",
        ("product-x",),
        None,
        f"c-{probe_unit}-{n}",
        probe_unit,
        "probe",
        "pqa-template",
        True,
        None,
        dept,
        pair_of=seed.qa_id,
        probe_kind=kind,
    )


def _units(records):
    return {r.qa_id: r.split_unit for r in records}


def test_a_swap_probe_and_its_seed_become_one_unit_and_the_whole_unit_moves():
    seed = _record("u-product-a", "cameras")
    other_b = _record("u-product-b", "cameras")
    other_b.qa_id = "q-other-in-b"  # a record of the probe's unit that is not the probe
    records = [seed, other_b, _swap_rec("u-product-b", seed)]
    moved = bw.merge_swap_units(records, _stub_inputs({}))
    assert moved == {"u-product-b": "u-product-a"}
    assert {r.split_unit for r in records} == {"u-product-a"}


def test_the_smallest_unit_id_names_the_group_whichever_side_it_is_on():
    low, high = _record("u-product-a", "cameras"), _record("u-product-b", "cameras")
    forward = [low, high, _swap_rec("u-product-b", low)]  # the probe is in the larger unit
    backward = [_record("u-product-a", "cameras"), _record("u-product-b", "cameras")]
    backward.append(_swap_rec("u-product-a", backward[1]))  # the probe is in the smaller unit
    for records in (forward, backward):
        bw.merge_swap_units(records, _stub_inputs({}))
        assert {r.split_unit for r in records} == {"u-product-a"}


def test_a_chain_of_swaps_gives_one_group_named_by_the_smallest_id_in_any_order():
    links = [("c", "b"), ("b", "a"), ("d", "c")]  # probe unit, seed unit: a-b, b-c, c-d
    for order in (links, links[::-1], [links[1], links[0], links[2]]):
        records = [_record(f"u-product-{u}", "cameras") for u in "abcd"]
        by_unit = {r.split_unit: r for r in records}
        records += [
            _swap_rec(f"u-product-{p}", by_unit[f"u-product-{s}"], n=i)
            for i, (p, s) in enumerate(order)
        ]
        moved = bw.merge_swap_units(records, _stub_inputs({}))
        assert {r.split_unit for r in records} == {"u-product-a"}
        assert moved == {f"u-product-{u}": "u-product-a" for u in "bcd"}


def test_two_separate_chains_make_two_groups_and_a_lone_unit_keeps_its_id():
    a, b, c, d, e = (_record(f"u-product-{u}", "cameras") for u in "abcde")
    records = [a, b, c, d, e, _swap_rec("u-product-b", a), _swap_rec("u-product-d", c)]
    moved = bw.merge_swap_units(records, _stub_inputs({}))
    assert moved == {"u-product-b": "u-product-a", "u-product-d": "u-product-c"}
    assert (a.split_unit, b.split_unit) == ("u-product-a", "u-product-a")
    assert (c.split_unit, d.split_unit) == ("u-product-c", "u-product-c")
    assert e.split_unit == "u-product-e"  # no probe of its own: unchanged


def test_a_probe_inside_its_own_seeds_unit_merges_nothing():
    seed = _record("u-product-a", "cameras")
    records = [seed, _swap_rec("u-product-a", seed)]
    assert bw.merge_swap_units(records, _stub_inputs({})) == {}
    assert {r.split_unit for r in records} == {"u-product-a"}


def test_a_unit_that_holds_a_v1_query_never_joins():
    pinned = {"u-product-a": "validation", "u-product-c": "test"}
    seed_pinned = _record("u-product-a", "cameras")
    seed_new = _record("u-product-m", "cameras")
    new_probe_unit = _record("u-product-n", "cameras")
    pinned_probe_unit = _record("u-product-c", "cameras")
    records = [
        seed_pinned,
        seed_new,
        new_probe_unit,
        pinned_probe_unit,
        _swap_rec("u-product-n", seed_pinned, n=1),  # the seed's unit is pinned
        _swap_rec("u-product-c", seed_new, n=2),  # the probe's unit is pinned
    ]
    before = _units(records)
    assert bw.merge_swap_units(records, _stub_inputs(pinned)) == {}
    assert _units(records) == before


def test_only_a_name_swap_of_a_new_department_asks_for_a_merge():
    for dept, kind in (
        ("phones", "name-swap"),  # a v1 department keeps v1's units
        ("cameras", "name-swap-same"),
        ("cameras", "natural"),
        ("cameras", "spec-attribute"),
    ):
        seed = _record("u-product-a", dept)
        records = [seed, _record("u-product-b", dept), _swap_rec("u-product-b", seed, dept, kind)]
        assert bw.merge_swap_units(records, _stub_inputs({})) == {}, (dept, kind)
        assert {r.split_unit for r in records} == {"u-product-a", "u-product-b"}


def test_a_probe_whose_seed_is_missing_is_left_alone_and_v1_has_no_merge():
    ghost = _record("u-product-a", "cameras")  # not in the list: its probe names no record here
    probe = _swap_rec("u-product-b", ghost)
    assert bw.merge_swap_units([probe], _stub_inputs({})) == {}
    seed = _record("u-product-a", "cameras")
    records = [seed, _swap_rec("u-product-b", seed)]
    no_plan = bw.Inputs(products={}, pool={}, policies={}, sections={}, v2=None)
    assert bw.merge_swap_units(records, no_plan) == {}  # v1: the function does nothing
    assert records[1].split_unit == "u-product-b"


LENS4 = (
    "product-cameras-l4",
    "lenses",
    "Brisa 135mm Telephoto Lens for Nikon Z",
    {
        "Feature 1": "Focal length is 135mm with a widest aperture of f/2.8",
        "Feature 2": "Weighs 790 grams with the hood",
        "Description": "A long lens for distant subjects.",
    },
)


def _v2_items_four_lenses():
    """The synthetic v2 with a fourth lens: the lenses leaf holds 4 products, so it has two units."""
    yield from _v2_items()
    doc_id, _leaf, title, specs = LENS4
    yield ("product", {"doc_id": doc_id, "title": title, "category": "cameras", "specs": specs})
    for line_no, text in ((1, "What is the focal length?"), (2, "How much does it weigh?")):
        yield (
            "question",
            {
                "doc_id": doc_id,
                "department": "cameras",
                "leaf": "lenses",
                "line_no": line_no,
                "question_text": text,
                "question_type": "WH",
                "tag": "spec",
                "r2_answerable": True,
            },
        )


@pytest.fixture(scope="module")
def four_lenses(world, policy_dir):
    """A build whose R12 partners all sit in the other unit of the lenses leaf (the swap hook
    answers differently only for a partner in another unit), so every probe needs the merge."""
    mp = pytest.MonkeyPatch()
    mp.setattr(bw, "MIN_TWINS_PER_SPLIT", 1)
    mp.setitem(CAMERA_NAMES, LENS4[0], "Brisa 135mm")
    mp.setitem(CAMERA_EVIDENCE, "product-cameras-l4:1", ("135mm.", "Focal length is 135mm with a widest aperture of f/2.8"))
    mp.setitem(CAMERA_EVIDENCE, "product-cameras-l4:2", ("790 grams.", "Weighs 790 grams with the hood"))
    try:
        inputs = load_inputs(_v2_items_four_lenses(), policy_dir, V2Plan(world.split_map))
        unit_of = bw.unit_of_products(inputs)
        layer = _fill(
            inputs,
            dict(world.layer1),
            _swap_policy(lambda a, ref, b: unit_of[a] != unit_of[b]),
        )
        yield inputs, layer, unit_of
    finally:
        mp.undo()


def test_the_four_lens_leaf_has_two_units_and_every_built_probe_crosses_them(four_lenses):
    inputs, layer, unit_of = four_lenses
    records, _drops = construct(inputs, layer)
    by_id = {r.qa_id: r for r in records}
    lens_units = {unit_of[d] for d, p in inputs.products.items() if p.leaf == "lenses"}
    assert len(lens_units) == 2
    probes = [
        r
        for r in records
        if r.probe_kind == "name-swap" and inputs.products[r.product_id].leaf == "lenses"
    ]
    assert probes
    assert all(r.split_unit != by_id[r.pair_of].split_unit for r in probes)


def test_every_swap_probe_lands_in_its_seeds_split_when_units_merge(four_lenses):
    inputs, layer, _unit_of = four_lenses
    built = build(inputs, layer, embed_all(inputs, layer, _fake_embed))
    by_id = {r.qa_id: r for r in built.records}
    swaps = [r for r in built.records if r.probe_kind == "name-swap" and r.product_id.startswith("product-cameras")]
    assert swaps and built.merged
    assert all(r.split == by_id[r.pair_of].split and r.split_unit == by_id[r.pair_of].split_unit for r in swaps)
    assert not [r for r in built.records if r.pair_of and by_id[r.pair_of].split != r.split]
    assert {r.stratum for r in swaps} == {"B-cross"}


def test_the_merge_moves_no_v1_unit_and_names_each_group_by_its_smallest_unit(four_lenses, world):
    inputs, layer, unit_of = four_lenses
    built = build(inputs, layer, embed_all(inputs, layer, _fake_embed))
    assert all(built.split_of[u] == s for u, s in world.split_map.items() if u in built.split_of)
    assert not set(built.merged) & set(world.split_map)
    assert not set(built.merged.values()) & set(world.split_map)
    lens_units = sorted({unit_of[d] for d, p in inputs.products.items() if p.leaf == "lenses"})
    assert built.merged == {lens_units[1]: lens_units[0]}  # two units, one group, the smaller id
    assert lens_units[1] not in built.split_of


def test_without_the_merge_the_build_stops_on_w2(four_lenses, monkeypatch):
    """The two tests above mean something only if the unmerged build really crosses the splits."""
    inputs, layer, _unit_of = four_lenses
    monkeypatch.setattr(bw, "merge_swap_units", lambda records, inputs: {})
    with pytest.raises(WorkloadStop, match="the pair crosses the splits"):
        build(inputs, layer, embed_all(inputs, layer, _fake_embed))


def test_the_build_report_names_the_merge_only_when_there_was_one(four_lenses, world):
    inputs, layer, _unit_of = four_lenses
    merged = build(inputs, layer, embed_all(inputs, layer, _fake_embed))
    assert merged.merged and world.built2.merged == {}
    for built, named in ((merged, True), (world.built2, False)):
        manifest = bw.make_manifest(built, {}, {}, version="v2", stage="6.0b-workload")
        assert ("Units merged" in bw.build_report(built, manifest)) is named


# =================================================================================================
# R13: more far paraphrases and D questions
# =================================================================================================
def test_r13_new_products_get_extra_far_paraphrases_and_v1_products_do_not(
    world, monkeypatch
):
    inputs = world.inputs2
    assert bw.para_kinds(inputs, "product-phones-z1") == ("close", "far")
    far = bw.V2_FAR_PARAPHRASES_PER_SEED
    assert bw.para_kinds(inputs, "product-cameras-l1") == (
        "close",
        "far",
        *(f"far{n}" for n in range(2, far + 1)),
    )
    monkeypatch.setattr(bw, "V2_FAR_PARAPHRASES_PER_SEED", 1)
    assert bw.para_kinds(inputs, "product-cameras-l1") == ("close", "far")
    assert bw.para_kinds(world.inputs1, "product-phones-z1") == ("close", "far")


def test_r13_the_built_cameras_clusters_hold_one_paraphrase_a_kind(world):
    by_id = {r.qa_id: r for r in world.built2.records}
    seeds = [
        r
        for r in world.built2.records
        if r.role == "seed"
        and r.product_id
        and r.product_id.startswith("product-cameras")
        and r.qa_id.endswith("-seed")
        and "-u-" not in r.qa_id
        and not r.doc_ids[0].startswith("policy-")
    ]
    assert seeds
    for seed in seeds:
        stem = seed.qa_id[: -len("-seed")]
        for kind in bw.para_kinds(world.inputs2, seed.product_id):
            assert f"{stem}-para-{kind}" in by_id, (stem, kind)
    v1_phone_far = [q for q in by_id if "product-phones" in q and "-para-far2" in q]
    assert not v1_phone_far


def test_r13_d_every_eligible_new_product_twice_and_v1_every_other_once(world):
    inputs, layer = world.inputs2, world.layer2
    first, second = bw.d_assignments(inputs, layer), bw.d2_assignments(inputs, layer)
    cameras = {d for d, p in inputs.products.items() if p.department == "cameras"}
    assert cameras <= set(first) and set(second) == cameras  # stride 1, two each
    for d in cameras:
        kinds = {
            inputs.policies[first[d]]["policy_kind"],
            inputs.policies[second[d]]["policy_kind"],
        }
        assert kinds == {"return", "warranty"}
    plain = bw.d_assignments(world.inputs1, world.layer1)
    assert {
        d: p for d, p in first.items() if d not in cameras
    } == plain  # v1's, unchanged
    assert bw.d2_assignments(world.inputs1, world.layer1) == {}
    built = {r.qa_id: r for r in world.built2.records}
    for d in cameras:
        assert built[f"q-{d}-d"].stratum == "D" and built[f"q-{d}-d2"].stratum == "D"


def test_r13_a_second_d_per_product_can_be_switched_off(world, monkeypatch):
    monkeypatch.setattr(bw, "V2_D_PER_PRODUCT", 1)
    assert bw.d2_assignments(world.inputs2, world.layer2) == {}
    monkeypatch.setattr(bw, "V2_D_PRODUCT_STRIDE", 2)
    cameras = [
        d
        for d in bw.d_assignments(world.inputs2, world.layer2)
        if d.startswith("product-cameras")
    ]
    assert len(cameras) == 3  # every other of five


# =================================================================================================
# The floors
# =================================================================================================
def _rec(n, split, stratum, **kw):
    base = {
        "qa_id": f"q-product-p{n}-{n}-seed",
        "split": split,
        "stratum": stratum,
        "doc_ids": [f"product-p{n}"],
        "product_id": f"product-p{n}",
        "origin": "pqa",
        "pair_of": None,
        "split_unit": f"u-product-p{n}",
        "role": "seed",
        "probe_kind": None,
    }
    base.update(kw)
    return base


def _workload(counts, real_policy=True):
    """Records with exactly the given count per (split, stratum); a B-cross record points at a partner.
    A few fixed records come first (the policy-lane wording, and two lenses at title cosine 0.875, so
    the corpus holds one same-leaf pair at 0.85 or more with a usable question, counted in the split
    of the second), and the rest of each count is filled with plain ones."""
    fixed = [
        _rec(0, "validation", "A", qa_id="q-product-p0-1-seed", doc_ids=["product-p0"]),
        _rec(
            1,
            "validation",
            "A",
            qa_id="q-product-cameras-l1-1-seed",
            doc_ids=["product-cameras-l1"],
            product_id="product-cameras-l1",
            split_unit="u-product-cameras-l1",
        ),
        _rec(
            2,
            "test",
            "A",
            qa_id="q-product-cameras-l2-1-para-far",
            doc_ids=["product-cameras-l2"],
            product_id="product-cameras-l2",
            split_unit="u-product-cameras-l2",
            role="paraphrase",
        ),
    ]
    for i in range(4):  # the policy-lane A and C queries
        fixed.append(
            _rec(
                9000 + i,
                "test",
                "A" if i % 2 else "C",
                doc_ids=["policy-return-x"],
                qa_id=f"q-policy-return-x:term-{i}",
                origin="pqa-template" if real_policy else "claude",
            )
        )
    have = Counter((r["split"], r["stratum"]) for r in fixed)
    out = list(fixed)
    n = 100
    for (split, stratum), k in counts.items():
        for _ in range(k - have[(split, stratum)]):
            n += 1
            if stratum == "B-cross":
                out.append(
                    _rec(
                        n,
                        split,
                        stratum,
                        qa_id=f"q-product-p{n}-x-product-p0-1",
                        pair_of="q-product-p0-1-seed",
                        role="probe",
                        probe_kind="name-swap",
                    )
                )
            elif stratum == "D":
                out.append(
                    _rec(
                        n,
                        split,
                        stratum,
                        qa_id=f"q-product-p{n}-d",
                        role="d",
                        doc_ids=[f"product-p{n}", "policy-return-x"],
                    )
                )
            else:
                out.append(_rec(n, split, stratum))
    return out


def _counts(**over):
    """Counts per (split, stratum) that clear every floor, with `over` applied to both splits. A
    stratum left out of `over` takes up the slack, so the whole file stays at about 2,900."""
    base = {"A": 820, "B-within": 200, "C": 150, "D": 100, "B-cross": 100}
    base.update(over)
    pad = "C" if "A" in over else "A"
    base[pad] += 1450 - sum(base.values())
    return {(s, st): n for s in SPLITS for st, n in base.items()}


def _write_floors(tmp_path, records, vectors=True):
    whole = tmp_path / "workload-v2.json"
    whole.write_text(json.dumps(records))
    vec = tmp_path / "vectors.json"
    if vectors:
        vec.write_text(
            json.dumps(
                {r["qa_id"]: {"question": "?", "vector": [1.0, 0.0]} for r in records}
            )
        )
    return ["--whole", str(whole), "--vectors", str(vec)]


@pytest.fixture
def floors_main(world, monkeypatch):
    monkeypatch.setattr(bw, "read_inputs", lambda *a: world.inputs2)
    monkeypatch.setattr(bw, "load_layer", lambda path: {})
    return lambda *argv: bw.main(["--dataset", "v2", "floors", *argv])


def test_floors_exits_0_when_every_floor_holds(tmp_path, floors_main, capsys):
    argv = _write_floors(tmp_path, _workload(_counts()))
    assert floors_main(*argv) == 0
    assert "all floors hold" in capsys.readouterr().out


def test_the_floors_are_the_numbers_of_done_condition_5():
    """Design 1, condition 5. A change here is a change of the condition, so it is the author's."""
    assert bw.FLOORS == {"A": 400, "B-within": 150, "C": 100, "D": 60, "B-cross": 50}
    assert bw.TOTAL_RANGE == (2500, 3300)  # 2,700 at the design, lowered for 9 departments
    assert bw.BCROSS_REACH_MIN == 20
    assert bw.REAL_WORDING_V1 == (57, 171)  # v1's own share, not the 0.5 first written
    assert bw.V2_READ_N == 60 and bw.DRY_MARGIN == 1.10


def test_the_real_wording_floor_is_v1s_own_share_compared_exactly():
    assert bw.real_share_holds(57, 171) and not bw.real_share_holds(56, 171)
    assert bw.real_share_holds(1, 3) and not bw.real_share_holds(0, 3)
    assert bw.real_share_holds(125, 336) and not bw.real_share_holds(2, 8)
    assert not bw.real_share_holds(0, 0)  # no policy A or C queries is no evidence


def test_the_real_wording_share_is_checked_against_v1s_share(
    tmp_path, floors_main, capsys
):
    """Over the policy A and C queries of the whole workload: 2 in 8 (0.25) fails v1's 57 / 171
    (0.333), 3 in 8 holds. The per-split shares are printed and gate nothing."""

    def records(real):
        out = _workload(_counts())
        lane = [r for r in out if r["doc_ids"][0].startswith("policy-")]
        for r in lane:
            r["stratum"] = "A"
        extra = [dict(lane[0], qa_id=f"q-policy-return-x:term-extra{i}") for i in range(4)]
        for i, r in enumerate(lane + extra):
            r["origin"] = "pqa-template" if i < real else "claude"
        return [*out, *extra]

    assert floors_main(*_write_floors(tmp_path, records(2))) == 1
    out = capsys.readouterr().out
    assert "real-wording share 0.250 is below v1's 57 of 171 = 0.333" in out
    assert floors_main(*_write_floors(tmp_path, records(3))) == 0
    out = capsys.readouterr().out
    assert "whole workload: 3 of 8 = 0.375" in out
    assert "validation: 0 of 0" in out and "test: 3 of 8" in out  # printed per split


@pytest.mark.parametrize("stratum,floor", list(bw.FLOORS.items()))
def test_floors_exits_1_when_a_floor_fails(
    tmp_path, floors_main, capsys, stratum, floor
):
    """Each stratum's floor, on its edge: one below fails, the floor itself passes."""
    below = _workload(_counts(**{stratum: floor - 1}))
    assert floors_main(*_write_floors(tmp_path, below)) == 1
    out = capsys.readouterr().out
    assert f"{stratum}: {floor - 1} is below the floor {floor}" in out
    at = _workload(_counts(**{stratum: floor}))
    assert floors_main(*_write_floors(tmp_path, at)) == 0


def test_floors_exits_1_when_the_total_is_out_of_range(tmp_path, floors_main, capsys):
    counts = _counts()
    counts[("validation", "A")] -= 200
    counts[("test", "A")] -= 220  # about 2,485 left, and every floor still holds
    assert floors_main(*_write_floors(tmp_path, _workload(counts))) == 1
    assert "outside 2500 - 3300" in capsys.readouterr().out
    counts[("test", "A")] += 20  # 2,505: inside
    assert floors_main(*_write_floors(tmp_path, _workload(counts))) == 0
    high = _workload(_counts(A=1850))
    assert floors_main(*_write_floors(tmp_path, high)) == 1
    assert "outside 2500 - 3300" in capsys.readouterr().out


def test_floors_exits_1_when_a_query_has_no_product(tmp_path, floors_main, capsys):
    records = _workload(_counts())
    records[0]["product_id"] = None
    assert floors_main(*_write_floors(tmp_path, records)) == 1
    assert "no product_id" in capsys.readouterr().out


def test_floors_exits_1_when_too_few_b_cross_probes_reach_cosine_085(
    tmp_path, floors_main, capsys
):
    records = _workload(_counts())
    argv = _write_floors(tmp_path, records)
    vec = json.loads(Path(argv[3]).read_text())
    for r in records:
        if r["stratum"] == "B-cross":
            vec[r["qa_id"]]["vector"] = [0.0, 1.0]  # orthogonal to the partner
    Path(argv[3]).write_text(json.dumps(vec))
    assert floors_main(*argv) == 1
    assert "B-cross reach" in capsys.readouterr().out


def test_floors_exits_1_when_none_of_the_policy_wording_is_real(
    tmp_path, floors_main, capsys
):
    assert (
        floors_main(*_write_floors(tmp_path, _workload(_counts(), real_policy=False)))
        == 1
    )
    assert "real-wording share" in capsys.readouterr().out


def test_floors_stops_without_a_workload_and_refuses_v1(tmp_path, floors_main, capsys):
    assert floors_main("--whole", str(tmp_path / "nowhere.json")) == 2
    assert bw.main(["--dataset", "v1", "floors"]) == 2
    assert "run it with --dataset v2" in capsys.readouterr().out


def test_floors_takes_the_dataset_after_the_subcommand_too(
    tmp_path, world, monkeypatch
):
    """Plan 5.3 writes `build_workload.py floors --dataset v2 --dry`."""
    monkeypatch.setattr(bw, "read_inputs", lambda *a: world.inputs2)
    monkeypatch.setattr(bw, "load_layer", lambda path: {})
    argv = _write_floors(tmp_path, _workload(_counts()))
    assert bw.main(["floors", "--dataset", "v2", *argv]) == 0


# =================================================================================================
# The dry count (plan 5.3)
# =================================================================================================
def test_the_dry_count_projects_the_new_units_and_pins_the_old(world, capsys):
    v1_records = [r.to_json() for r in world.built1.records]
    lines, fails = bw.dry_floors(
        world.inputs2, world.layer2, v1_records, world.split_map
    )
    text = "\n".join(lines)
    assert (
        "of 8 v1 units are in v1's map" not in text
        and "v1 units are in v1's map" in text
    )
    assert fails  # nine products cannot clear the floors, and the count says so
    rates = bw.v1_rates(world.inputs2, world.layer2, v1_records)
    proj, info = bw.project_new(world.inputs2, world.layer2, rates, world.split_map)
    cameras = [
        d for d, p in world.inputs2.products.items() if p.department == "cameras"
    ]
    assert info["new_products"] == len(cameras)
    # D is exact: stride 1 and two a product.
    assert sum(proj[s]["D"] for s in SPLITS) == pytest.approx(2 * len(cameras))
    assert all(v >= 0 for s in SPLITS for v in proj[s].values())


def test_the_dry_count_stops_when_a_v1_unit_is_missing_from_the_map(world):
    v1_records = [r.to_json() for r in world.built1.records]
    lacking = {u: s for u, s in world.split_map.items() if u != "u-laptops-term"}
    _lines, fails = bw.dry_floors(world.inputs2, world.layer2, v1_records, lacking)
    assert any("not in v1's split map" in f for f in fails)


def test_v1_rates_come_from_v1s_queries_by_the_shape_of_their_ids(world):
    rates = bw.v1_rates(
        world.inputs2, world.layer2, [r.to_json() for r in world.built1.records]
    )
    assert rates["products"] == 9
    kinds = [bw.classify_v1(r.to_json()) for r in world.built1.records]
    assert rates["seeds_per_product"] == kinds.count("seed") / 9
    assert 0 <= rates["far_c_share"] <= 1


# =================================================================================================
# The read of N rows (condition 6)
# =================================================================================================
def test_the_read_takes_the_same_number_from_each_department_plus_the_extra(world):
    depts = {p.department for p in world.inputs2.products.values()}
    sample, sizes = bw.author_sample(world.inputs2, world.layer2, 11)
    per = {
        d: sum(1 for i in sample if bw.item_department(world.inputs2, i) == d)
        for d in depts
    }
    assert sum(per.values()) == 11 and sorted(per.values()) == [
        2,
        2,
        2,
        2,
        3,
    ]  # 5 departments
    extra = next(d for d, n in per.items() if n == 3)
    assert extra == min(sorted(depts), key=lambda d: bw.h("read-n", d))
    assert bw.author_sample(world.inputs2, world.layer2, 11)[0] == sample  # seeded
    assert len({i.key for i in sample}) == 11
    assert sizes["cell"] > 0


def test_a_department_with_too_few_rows_stops_the_read(world):
    with pytest.raises(WorkloadStop, match="kept rows in"):
        bw.author_sample(world.inputs2, world.layer2, 5000)


def test_the_v2_read_reports_its_breaks_and_never_stops(world, tmp_path):
    sample, sizes = bw.author_sample(world.inputs2, world.layer2, 10)
    sheet = tmp_path / "sheet.csv"
    bw.write_author_sheet(sample, sheet)
    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["rule_ok"], r["shopper"] = "no", "yes"
    with sheet.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=bw.AUTHOR_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    text, stop = bw.author_report(sample, sizes, sheet, gated=False)
    assert stop is False and "10 of 10" in text and "not an independent check" in text
    assert (
        bw.author_report(sample, sizes, sheet)[1] is True
    )  # v1's gated read stops on the same marks


def test_n_is_refused_on_v1(capsys):
    assert bw.main(["author-sheet", "--n", "60"]) == 2
    assert "--n is v2's read" in capsys.readouterr().out


# =================================================================================================
# rules-v2.md states the v2 constants (the builder's own W18 rule, for v2)
# =================================================================================================
def test_rules_v2_states_every_v2_constant_and_the_floors():
    import re

    rules = dataset_profile.profile("v2").rules
    if not rules.is_file():
        pytest.skip("rules-v2.md is written in plan step 5.4")
    text = rules.read_text()
    for name in bw.V2_CONSTANTS:
        value = getattr(bw, name)
        shown = value if not isinstance(value, tuple) else f"{value[0]} – {value[1]}"
        assert re.search(rf"`{name}`\s*\|\s*`?{re.escape(str(shown))}`?", text), name
    for stratum, floor in bw.FLOORS.items():
        assert re.search(rf"{re.escape(stratum)}\D{{0,12}}{floor}\b", text), (
            stratum,
            floor,
        )
    assert "`R10`" in text or "R10" in text


def test_rules_v2_keeps_v1s_rules_word_for_word():
    rules = dataset_profile.profile("v2").rules
    if not rules.is_file():
        pytest.skip("rules-v2.md is written in plan step 5.4")
    assert rules.read_text().startswith(bw.RULES_PATH.read_text())


# =================================================================================================
# The read of 60: three paraphrases are dropped after the split (design 4; plan step 15.1)
# =================================================================================================
REAL_READ_DROPS = bw.V2_READ_DROPS  # taken at import, before the fixture below empties the set


@pytest.fixture(scope="module", autouse=True)
def _no_read_drops():
    """The real set names three queries of the real corpus; no synthetic fixture holds them, and a
    key that matches no kept query stops the build. Each test below sets the set it wants."""
    mp = pytest.MonkeyPatch()
    mp.setattr(bw, "V2_READ_DROPS", frozenset())
    try:
        yield
    finally:
        mp.undo()


def _para_key(rec):
    """The layer key a paraphrase record was made from: `para:<doc_id>:<line_no>:<kind>`."""
    stem, kind = rec.qa_id.rsplit("-para-", 1)
    line_no = stem[len(f"q-{rec.product_id}-") :]
    return f"para:{rec.product_id}:{line_no}:{kind}"


def _cameras_paras(built, kind):
    return sorted(
        (
            r
            for r in built.records
            if r.role == "paraphrase"
            and r.department == "cameras"
            and r.qa_id.endswith(f"-para-{kind}")
        ),
        key=lambda r: r.qa_id,
    )


def _rebuild(world):
    return build(world.inputs2, world.layer2, embed_all(world.inputs2, world.layer2, _fake_embed))


def test_the_real_read_set_is_three_para_keys_of_new_departments():
    assert len(REAL_READ_DROPS) == 3
    assert all(k.startswith("para:product-") and k.count(":") == 3 for k in REAL_READ_DROPS)
    assert not any(
        f"product-{d}-" in k for k in REAL_READ_DROPS for d in bw.V1_DEPARTMENTS
    ), "a v1 department's query is never dropped"


def test_a_read_drop_key_is_dropped_and_counted(world, monkeypatch):
    victims = _cameras_paras(world.built2, "far")[:1] + _cameras_paras(
        world.built2, "far2"
    )[:1]
    assert len(victims) == 2
    keys = frozenset(_para_key(r) for r in victims)
    assert all(k in world.layer2 for k in keys)  # the helper rebuilds a real layer key
    monkeypatch.setattr(bw, "V2_READ_DROPS", keys)
    built = _rebuild(world)
    ids = {r.qa_id for r in built.records}
    assert not ids & {r.qa_id for r in victims}
    assert ids == {r.qa_id for r in world.built2.records} - {r.qa_id for r in victims}
    assert built.drops[bw.READ_DROP_LABEL] == 2
    assert world.built2.drops[bw.READ_DROP_LABEL] == 0
    manifest = bw.make_manifest(built, {}, {}, version="v2", stage="6.0b-workload")
    assert (
        f"- {bw.READ_DROP_LABEL}: 2" in bw.build_report(built, manifest)
    )


def test_the_key_names_the_qa_id_the_build_gave_the_paraphrase(world):
    for kind in ("close", "far", "far2", "far3"):
        for r in _cameras_paras(world.built2, kind):
            assert bw.read_drop_qa_id(world.inputs2, _para_key(r)) == r.qa_id


def test_a_read_drop_changes_no_other_querys_split(world, monkeypatch):
    victims = [
        _cameras_paras(world.built2, k)[0] for k in ("far", "far2", "far3")
    ]
    monkeypatch.setattr(bw, "V2_READ_DROPS", frozenset(_para_key(r) for r in victims))
    built = _rebuild(world)
    before = {r.qa_id: r for r in world.built2.records}
    assert len(built.records) == len(world.built2.records) - 3
    for r in built.records:
        assert (r.split, r.split_unit) == (before[r.qa_id].split, before[r.qa_id].split_unit)
    assert built.split_of == world.built2.split_of


def test_the_split_is_assigned_with_the_dropped_queries_and_the_strata_without_them(
    world, monkeypatch
):
    """The order is the point: dropped before the split, the units' sizes move and another query
    can change split; dropped after the strata, a dropped paraphrase still decides its cluster's A or C."""
    victim = _cameras_paras(world.built2, "far")[0]
    monkeypatch.setattr(bw, "V2_READ_DROPS", frozenset({_para_key(victim)}))
    split_saw, strata_saw = [], []
    real_split, real_stratum = bw.assign_split, bw.assign_stratum

    def split_spy(records, inputs):
        split_saw.append({r.qa_id for r in records})
        return real_split(records, inputs)

    def stratum_spy(rec, by_id, members, vectors):
        strata_saw.append(({r.qa_id for r in members}, set(by_id)))
        return real_stratum(rec, by_id, members, vectors)

    monkeypatch.setattr(bw, "assign_split", split_spy)
    monkeypatch.setattr(bw, "assign_stratum", stratum_spy)
    _rebuild(world)
    assert len(split_saw) == 1 and victim.qa_id in split_saw[0]
    assert strata_saw
    assert all(victim.qa_id not in members | by_id for members, by_id in strata_saw)


def test_an_unknown_read_drop_key_stops_the_build(world, monkeypatch):
    real = _para_key(_cameras_paras(world.built2, "far")[0])
    for bad in (
        "para:product-cameras-nope:1:far",  # no such question
        real.replace(":far", ":far9"),  # the question exists, this paraphrase was never written
        "seed:product-cameras-l1:1",  # not a para key
        "para:product-cameras-l1:far",  # a missing part
    ):
        monkeypatch.setattr(bw, "V2_READ_DROPS", frozenset({real, bad}))
        with pytest.raises(WorkloadStop, match="V2_READ_DROPS"):
            _rebuild(world)


def test_a_key_the_blind_check_already_dropped_stops_the_build(world):
    """A key whose paraphrase is not among the kept queries is a key that drops nothing."""
    victim = _cameras_paras(world.built2, "far")[0]
    records, drops = construct(world.inputs2, world.layer2)
    without = [r for r in records if r.qa_id != victim.qa_id]
    with pytest.raises(WorkloadStop, match="match no kept query"):
        bw.drop_read_queries(without, world.inputs2, drops, [_para_key(victim)])


def test_the_v1_path_ignores_the_read_set(world, monkeypatch):
    v1_para = next(r for r in world.built1.records if "-para-" in r.qa_id)
    stem, kind = v1_para.qa_id.rsplit("-para-", 1)
    key = f"para:{v1_para.product_id}:{stem[len(f'q-{v1_para.product_id}-'):]}:{kind}"
    assert key in world.layer1
    for keys in (frozenset({key}), frozenset({"para:product-nope:1:far"})):
        monkeypatch.setattr(bw, "V2_READ_DROPS", keys)
        built = build(
            world.inputs1, world.layer1, embed_all(world.inputs1, world.layer1, _fake_embed)
        )
        assert [r.qa_id for r in built.records] == [r.qa_id for r in world.built1.records]
        assert built.drops[bw.READ_DROP_LABEL] == 0
    assert bw.drop_read_queries([v1_para], world.inputs1, Counter(), [key]) == [v1_para]
