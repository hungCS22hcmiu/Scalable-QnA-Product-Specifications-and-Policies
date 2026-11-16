"""Tests for `--dataset v1|v2` (item 6.0b, plan steps 1.3 and 1.4).

The failure this guards has no error: a `v2` run that reads a `v1` path by default gives plausible
numbers on the wrong data (design 3.8, mode 6). So every script is shown to take `v2`'s default
paths when told `v2`, to keep `v1`'s when told nothing, and to let an explicit path flag win.

Nothing here reads `data/` or the models. The scripts' own work is replaced by a recorder, and the
folders are temp folders. Where a profile has to point at a temp folder, the real profile is copied
with one field changed.
"""

import dataclasses
import json
import shutil
from pathlib import Path

import build_pqa
import build_workload
import check_policies
import corpus_gate
import dataset_profile
import freeze_corpus as fm
import judge
import judge_references as jr
import point_metrics
import pytest
import replay as rp
import run_manifest as rm
import select_pqa
import yaml
from test_run_manifest import FAKES, GOOD_LOG, RUN_ID, good_records, write_run

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
V1 = dataset_profile.profile("v1")
V2 = dataset_profile.profile("v2")


def patch_profile(monkeypatch, version="v2", **changes):
    """`dataset_profile.profile(version)` with some fields changed, every other version untouched."""
    real = dataset_profile.profile

    def fake(v):
        found = real(v)
        return dataclasses.replace(found, **changes) if v == version else found

    monkeypatch.setattr(dataset_profile, "profile", fake)


# =================================================================================================
# build_pqa
# =================================================================================================
def record_calls(monkeypatch, module, name, result=0):
    calls = []
    monkeypatch.setattr(module, name, lambda *a, **k: calls.append((a, k)) or result)
    return calls


def test_build_pqa_takes_v2s_interim_dir_and_manifest_under_dataset_v2(monkeypatch):
    calls = record_calls(monkeypatch, build_pqa, "build")
    assert build_pqa.main(["--dataset", "v2"]) == 0
    leaves, _raw, interim, manifest = calls[0][0]
    assert leaves == V2.leaves
    assert interim == DATA / "v2-draft" / "pqa"
    assert manifest == DATA / "pqa-manifest-v2.json"


def test_build_pqa_keeps_v1s_paths_when_told_nothing(monkeypatch):
    calls = record_calls(monkeypatch, build_pqa, "build")
    assert build_pqa.main([]) == 0
    _leaves, _raw, interim, manifest = calls[0][0]
    assert interim == build_pqa.INTERIM_DIR
    assert manifest == build_pqa.MANIFEST_PATH


def test_build_pqa_lets_an_explicit_path_win_over_the_profile(monkeypatch, tmp_path):
    calls = record_calls(monkeypatch, build_pqa, "verify")
    mine = tmp_path / "m.json"
    assert build_pqa.main(["--dataset", "v2", "--verify", "--manifest", str(mine)]) == 0
    manifest, _raw, interim = calls[0][0]
    assert manifest == mine
    assert interim == DATA / "v2-draft" / "pqa"


# =================================================================================================
# select_pqa
# =================================================================================================
def test_select_pqa_takes_v2s_paths_and_quota_under_dataset_v2(monkeypatch):
    calls = record_calls(monkeypatch, select_pqa, "select")
    assert select_pqa.main(["--dataset", "v2"]) == 0
    args, kwargs = calls[0]
    assert args == (
        DATA / "pqa-manifest-v2.json",
        DATA / "v2-draft" / "pqa",
        DATA / "v2-draft",
        DATA / "pqa-selection-v2.json",
    )
    # Plan step 2.4: the new leaves bring their own seed, pins and fallback (test_select_pqa_v2.py).
    assert kwargs == {
        "quota": V2.quota,
        "pins": select_pqa.v2_pins(),
        "fallback": select_pqa.FALLBACK_APPLIED,
        "new_leaves": build_pqa.V2_NEW_LEAVES,
    }


def test_select_pqa_calls_select_exactly_as_before_for_v1(monkeypatch):
    calls = record_calls(monkeypatch, select_pqa, "select")
    assert select_pqa.main([]) == 0
    assert calls == [
        (
            (
                build_pqa.MANIFEST_PATH,
                build_pqa.INTERIM_DIR,
                select_pqa.DRAFT_DIR,
                select_pqa.SELECTION_PATH,
            ),
            {},
        )
    ]


def test_select_pqa_verifies_against_v2s_selection_under_dataset_v2(monkeypatch):
    loaded = []
    monkeypatch.setattr(
        select_pqa, "load_selection", lambda path: loaded.append(path) or {}
    )
    verified = []
    monkeypatch.setattr(
        select_pqa, "verify_selection", lambda sel, draft: verified.append(draft)
    )
    assert select_pqa.main(["--dataset", "v2", "--verify"]) == 0
    assert loaded == [DATA / "pqa-selection-v2.json"]
    assert verified == [DATA / "v2-draft"]


# =================================================================================================
# check_policies and G5's axes
# =================================================================================================
def policies_copy(tmp_path, name="policies"):
    folder = tmp_path / name
    shutil.copytree(check_policies.DEFAULT_DIR, folder)
    return folder


def test_check_policies_reads_v2s_folder_and_departments_under_dataset_v2(
    monkeypatch, tmp_path, capsys
):
    folder = policies_copy(tmp_path)
    extra_leaf = dataclasses.replace(
        build_pqa.LEAVES[0], leaf="tablets", department="tablets"
    )
    patch_profile(monkeypatch, policy_dir=folder, leaves=(*V2.leaves, extra_leaf))
    # The twelve documents of v1 cover v1's four departments and nothing else.
    assert check_policies.main(["--dataset", "v2"]) == 1
    out = capsys.readouterr().out
    assert str(folder) in out
    assert "no return document for tablets" in out
    assert "no warranty document for tablets" in out


def test_check_policies_keeps_v1s_folder_and_departments_when_told_nothing(capsys):
    assert check_policies.main([]) == 0
    assert str(check_policies.DEFAULT_DIR) in capsys.readouterr().out


def test_check_policies_lets_an_explicit_dir_win_over_the_profile(
    monkeypatch, tmp_path
):
    # `v1`'s six leaves: the twelve documents of the copy cover them, and the five new departments
    # of `v2` (plan step 2.3) have no document yet. This test is about the folder, not the leaves.
    patch_profile(
        monkeypatch, policy_dir=tmp_path / "does-not-exist", leaves=build_pqa.LEAVES
    )
    assert (
        check_policies.main(["--dataset", "v2", "--dir", str(policies_copy(tmp_path))])
        == 0
    )
    assert (
        check_policies.main(["--dataset", "v2"]) == 2
    )  # the profile's folder is empty


def policy_record(text):
    return {
        "doc_id": "policy-return-electronics",
        "policy_kind": "return",
        "category": "electronics",
        "condition": None,
        "title": "Return policy",
        "text": text,
    }


NEW_AXIS = {"wear": {"worn": ("worn",), "unworn": ("unworn",)}}


def test_g5_scans_a_new_axis_only_when_the_dataset_declares_it():
    record = policy_record("An unworn item may be returned.")
    assert corpus_gate.check_g5([record])[0].passed
    declared = {**corpus_gate.CONDITION_AXES, **NEW_AXIS}
    criterion, counts = corpus_gate.check_g5([record], declared)
    assert not criterion.passed
    assert counts["offending_documents"] == 1
    assert corpus_gate.condition_hits("an unworn item", declared) == {
        "wear": {"unworn": ["unworn"]}
    }
    assert corpus_gate.condition_hits("an unworn item") == {}


def test_check_policies_schema_accepts_an_axis_the_dataset_declares():
    declared = {**corpus_gate.CONDITION_AXES, **NEW_AXIS}
    record = policy_record("Return it within 30 days.")
    record["condition"] = {"axis": "wear", "value": "unworn"}
    record["title"] = "Return policy for unworn electronics"
    record["doc_id"] = "policy-return-electronics-unworn"
    undeclared = check_policies.check_schema([record])
    assert any("condition axis 'wear'" in p for p in undeclared)
    problems = check_policies.check_schema([record], condition_axes=declared)
    assert not any("condition axis" in p or "not a value" in p for p in problems)


# =================================================================================================
# corpus_gate
# =================================================================================================
def run_gate(monkeypatch, tmp_path, *argv):
    monkeypatch.setattr(corpus_gate, "REPO_ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["corpus_gate.py", *argv, "--structural-only"])
    return corpus_gate.main()


def test_corpus_gate_looks_for_v2s_corpus_and_workload_under_dataset_v2(
    monkeypatch, tmp_path, capsys
):
    (tmp_path / "data" / "v2").mkdir(parents=True)
    assert run_gate(monkeypatch, tmp_path, "--dataset", "v2") == 1
    assert f"no workload at {tmp_path / 'data' / 'workload-v2.json'}" in (
        capsys.readouterr().out
    )


def test_corpus_gate_looks_for_v1s_when_told_nothing(monkeypatch, tmp_path, capsys):
    (tmp_path / "data" / "v1").mkdir(parents=True)
    assert run_gate(monkeypatch, tmp_path) == 1
    assert f"no workload at {tmp_path / 'data' / 'workload-v1.json'}" in (
        capsys.readouterr().out
    )


def test_corpus_gate_lets_an_explicit_version_win_over_the_dataset(
    monkeypatch, tmp_path, capsys
):
    (tmp_path / "data" / "v2").mkdir(parents=True)
    assert run_gate(monkeypatch, tmp_path, "--dataset", "v1", "--version", "v2") == 1
    assert f"no workload at {tmp_path / 'data' / 'workload-v2.json'}" in (
        capsys.readouterr().out
    )


# =================================================================================================
# freeze_corpus
# =================================================================================================
def test_freeze_corpus_paths_for_v2_are_the_designs_under_a_repo(tmp_path):
    p = fm.default_paths(tmp_path, "v2")
    data = tmp_path / "data"
    assert p.version == "v2"
    assert p.corpus_dir == data / "v2"
    assert p.draft_dir == data / "v2-draft"
    assert p.policies_dir == data / "policies-v2"
    assert p.selection == data / "pqa-selection-v2.json"
    assert p.workload == data / "workload-v2.json"
    assert p.manifest == data / "workload-v2-manifest.json"
    assert p.record == data / "v2-freeze.json"
    assert p.probe_flags == data / "v2-draft" / "gate" / "probe-flags.json"
    assert p.files_from == data / "v2-draft" / "gate" / "run1" / "report.json"


def test_freeze_corpus_paths_for_v1_are_the_ones_it_always_had(tmp_path):
    p = fm.default_paths(tmp_path)
    data = tmp_path / "data"
    assert p == fm.Paths(
        selection=data / "pqa-selection.json",
        draft_dir=data / "v1-draft",
        policies_dir=data / "policies-v1",
        corpus_dir=data / "v1",
        workload=data / "workload-v1.json",
        manifest=data / "workload-manifest.json",
        record=data / "v1-freeze.json",
        probe_flags=data / "v1-draft" / "gate" / "probe-flags.json",
        files_from=data / "v1-draft" / "gate" / "run1" / "report.json",
        version="v1",
    )


def test_freeze_corpus_main_hands_the_dataset_to_default_paths(monkeypatch, tmp_path):
    asked, seen = [], []
    real = fm.default_paths

    def spy(*a, **k):
        asked.append(k)
        return real(tmp_path, **k)

    monkeypatch.setattr(fm, "default_paths", spy)
    monkeypatch.setattr(fm, "cmd_verify", lambda p: seen.append(p) or 0)
    assert fm.main(["--dataset", "v2", "verify"]) == 0
    assert fm.main(["verify"]) == 0
    assert asked == [{"dataset": "v2"}, {"dataset": "v1"}]
    assert [p.version for p in seen] == ["v2", "v1"]


def assembly_world(tmp_path, monkeypatch, policies, version):
    """A repo with no products and `policies` valid policy documents, and a selection that agrees."""
    p = fm.default_paths(tmp_path, version)
    (p.draft_dir / select_pqa.PRODUCTS).mkdir(parents=True)
    p.policies_dir.mkdir(parents=True)
    for i in range(policies):
        doc_id = f"policy-return-d{i}"
        (p.policies_dir / f"{doc_id}.json").write_text(json.dumps({"doc_id": doc_id}))
    monkeypatch.setattr(
        select_pqa, "load_selection", lambda path: {"outputs": {"products": 0}}
    )
    monkeypatch.setattr(select_pqa, "verify_selection", lambda sel, draft: None)
    return p


def test_a_v2_assembly_needs_v1s_twelve_documents_and_a_pair_per_new_department(
    monkeypatch, tmp_path
):
    # `v1`'s six leaves only: the new departments of `v2` (plan step 2.3) are counted at the end.
    patch_profile(monkeypatch, leaves=build_pqa.LEAVES)
    p = assembly_world(tmp_path, monkeypatch, 11, "v2")
    with pytest.raises(fm.Refusal, match="11 policy document.s.; at least 12 expected"):
        fm.plan_assembly(p)
    assert (
        len(fm.plan_assembly(assembly_world(tmp_path / "b", monkeypatch, 12, "v2")))
        == 12
    )

    # One new department asks for two more, as design condition 4 says.
    extra = dataclasses.replace(
        build_pqa.LEAVES[0], leaf="tablets", department="tablets"
    )
    patch_profile(monkeypatch, leaves=(*build_pqa.LEAVES, extra))
    with pytest.raises(fm.Refusal, match="at least 14 expected"):
        fm.plan_assembly(assembly_world(tmp_path / "c", monkeypatch, 13, "v2"))

    # The real `v2` profile: 12 and a pair for each of the five new departments.
    monkeypatch.undo()
    new_departments = {s.department for s in build_pqa.V2_NEW_LEAVES}
    assert new_departments == {
        "cameras",
        "mattresses",
        "gaming",
        "tablets",
        "monitors",
    }
    with pytest.raises(fm.Refusal, match="at least 22 expected"):
        fm.plan_assembly(assembly_world(tmp_path / "d", monkeypatch, 21, "v2"))


def test_a_v1_assembly_still_needs_exactly_twelve(monkeypatch, tmp_path):
    p = assembly_world(tmp_path, monkeypatch, 13, "v1")
    with pytest.raises(fm.Refusal, match="13 policy document.s.; 12 expected"):
        fm.plan_assembly(p)


def complete_report(dataset):
    """A gate report with every key `run_problems` reads, and nothing wrong with it."""
    report = {k: None for k in fm.REQUIRED_REPORT_KEYS}
    report.update(
        dataset=dataset,
        passed=True,
        snapshot_digest="d" * 64,
        index_check={"passed": True},
        grounding={"ungrounded": 0, "own_chunk_missing": 0},
        git={"tree_clean": True},
        memory_pressure={"readings": [1]},
        statistics={"s5": {}, "run_files": 0, "pair_breakdown": 0},
    )
    return report


def test_run_problems_names_the_dataset_the_report_must_be_for():
    assert fm.run_problems("run 1", complete_report("v2"), "v2") == []
    wrong = fm.run_problems("run 1", complete_report("v1"), "v2")
    assert wrong == ["run 1: the report is for dataset 'v1', not 'v2'"]
    # With no version given it asks for v1's, as it always did.
    assert fm.run_problems("run 1", complete_report("v1")) == []


# =================================================================================================
# build_workload
# =================================================================================================
def test_build_workload_status_reads_v2s_inputs_under_dataset_v2(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        build_workload, "read_inputs", lambda *a: seen.setdefault("inputs", a) and "i"
    )
    monkeypatch.setattr(
        build_workload, "load_layer", lambda path: seen.setdefault("layer", path) and {}
    )
    monkeypatch.setattr(build_workload, "status_lines", lambda inputs, layer: iter(()))
    assert build_workload.main(["--dataset", "v2", "status"]) == 0
    # The fourth argument is the v2 plan (R10 - R13 and the pinned split, plan step 5.1).
    *paths, plan = seen["inputs"]
    assert tuple(paths) == (
        DATA / "pqa-selection-v2.json",
        DATA / "v2-draft",
        DATA / "policies-v2",
    )
    assert isinstance(plan, build_workload.V2Plan)
    assert seen["layer"] == DATA / "v2-draft" / "workload" / "model-layer.jsonl"


def test_build_workload_keeps_v1s_inputs_when_told_nothing(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        build_workload, "read_inputs", lambda *a: seen.setdefault("inputs", a) and "i"
    )
    monkeypatch.setattr(
        build_workload, "load_layer", lambda path: seen.setdefault("layer", path) and {}
    )
    monkeypatch.setattr(build_workload, "status_lines", lambda inputs, layer: iter(()))
    assert build_workload.main(["status"]) == 0
    assert seen["inputs"] == (
        build_workload.SELECTION_PATH,
        build_workload.DRAFT_DIR,
        build_workload.POLICY_DIR,
    )
    assert seen["layer"] == build_workload.LAYER_PATH


@pytest.mark.parametrize(
    "argv",
    [
        ["embed"],
        ["build"],
        ["sheets", "--round", "label", "--out", "scratch"],
        ["import", "rows.jsonl"],
    ],
)
def test_build_workload_asks_for_v2s_rules_file_under_dataset_v2(monkeypatch, argv):
    """The commands that need committed rules ask for v2's rules-v2.md, never v1's rules.md (plan
    step 5.1; it replaces the refusal batch A had, which held until v2's code path was written)."""
    import types

    asked = []

    def refuse(path):
        asked.append(path)
        raise build_workload.WorkloadStop("stop here")

    monkeypatch.setattr(
        build_workload, "read_inputs", lambda *a: types.SimpleNamespace(v2=a[-1])
    )
    monkeypatch.setattr(build_workload, "load_layer", lambda path: {})
    monkeypatch.setattr(build_workload, "rules_sha256_committed", refuse)
    assert build_workload.main(["--dataset", "v2", *argv]) == 2
    assert asked == [dataset_profile.V2_TRAIL / "rules-v2.md"]


def test_build_workload_layouts_name_each_versions_own_files():
    v1 = build_workload.layout_for("v1", dataset_profile.profile("v1"))
    assert (v1.rules, v1.vectors, v1.manifest_name) == (
        build_workload.RULES_PATH,
        build_workload.VECTORS_PATH,
        build_workload.MANIFEST_NAME,
    )
    assert v1.author_report_path(None) == build_workload.AUTHOR_REPORT_PATH
    prof = dataset_profile.profile("v2")
    v2 = build_workload.layout_for("v2", prof)
    assert v2.rules == prof.rules and v2.rules.name == "rules-v2.md"
    assert v2.vectors == DATA / "v2-draft" / "workload" / "vectors.json"
    assert v2.manifest_name == "workload-v2-manifest.json"
    assert v2.data_dir == DATA
    assert v2.author_report_path(60).name == "read-60.md"
    # Nothing a v2 command writes sits in v1's trail or on v1's files.
    v1_paths = {v1.batches, v1.build_report, v1.labels_report, v1.author_sheet, v1.author_report}
    v2_paths = {v2.batches, v2.build_report, v2.labels_report, v2.author_sheet, v2.author_report}
    assert not v1_paths & v2_paths


# =================================================================================================
# judge_references and replay
# =================================================================================================
def test_load_split_reads_the_workload_file_of_the_dataset(monkeypatch, tmp_path):
    monkeypatch.setattr(jr, "DATA_DIR", tmp_path)
    (tmp_path / "workload-v1-validation.json").write_text(
        json.dumps([{"qa_id": "one"}])
    )
    (tmp_path / "workload-v2-validation.json").write_text(
        json.dumps([{"qa_id": "two"}])
    )
    assert jr.load_split("validation") == [{"qa_id": "one"}]
    assert jr.load_split("validation", "v1") == [{"qa_id": "one"}]
    assert jr.load_split("validation", "v2") == [{"qa_id": "two"}]


def test_gold_check_and_build_take_v2s_corpus_and_references_under_dataset_v2(
    monkeypatch,
):
    checked = record_calls(monkeypatch, jr, "gold_check")
    built = record_calls(monkeypatch, jr, "build", result={})
    assert jr.main(["--dataset", "v2", "gold-check", "--split", "validation"]) == 0
    assert checked[0][0] == ("validation", DATA / "v2", "v2")
    assert jr.main(["--dataset", "v2", "build", "--split", "validation"]) == 0
    assert built[0][0] == (
        "validation",
        REPO / "experiments" / "references" / "v2" / "validation",
    )
    assert built[0][1] == {"dataset": "v2"}


def test_gold_check_and_build_keep_v1s_folders_when_told_nothing(monkeypatch):
    checked = record_calls(monkeypatch, jr, "gold_check")
    built = record_calls(monkeypatch, jr, "build", result={})
    assert jr.main(["gold-check", "--split", "validation"]) == 0
    assert checked[0][0] == ("validation", jr.CORPUS_DIR, "v1")
    assert jr.main(["build", "--split", "validation"]) == 0
    assert built[0][0] == ("validation", jr.REFERENCES_DIR / "validation")


def test_the_version_block_takes_its_corpus_from_the_dataset_freeze_file(monkeypatch):
    seen = []
    monkeypatch.setattr(jr, "generator_block", lambda http: {})
    monkeypatch.setattr(jr, "writer_block", lambda http: {})
    monkeypatch.setattr(jr, "retrieval_block", dict)
    monkeypatch.setattr(jr, "corpus_block", lambda path: seen.append(path) or {})
    jr.version_block(None, dataset="v2")
    jr.version_block(None)
    assert seen == [DATA / "v2-freeze.json", jr.FREEZE_PATH]


def test_replay_sends_the_dataset_split_and_calls_replay_as_before_for_v1(monkeypatch):
    loaded = []
    monkeypatch.setattr(
        rp.refs,
        "load_split",
        lambda split, dataset="v1": loaded.append((split, dataset)) or [{"qa_id": "q"}],
    )
    calls = record_calls(monkeypatch, rp, "replay", result=rp.Counter())
    assert rp.main(["--split", "validation", "--dataset", "v2"]) == 0
    assert loaded == [("validation", "v2")]
    assert calls[0][1] == {"skip_no_product_id": True, "queries": [{"qa_id": "q"}]}
    assert rp.main(["--split", "validation"]) == 0
    assert loaded == [("validation", "v2")]  # v1 loads nothing here: replay does it
    assert calls[1][1] == {"skip_no_product_id": True}


# =================================================================================================
# judge
# =================================================================================================
def judge_run_dir(tmp_path, workload_file, corpus_version):
    run_dir = tmp_path / "results" / "r1"
    run_dir.mkdir(parents=True)
    manifest = {
        "workload": {"file": workload_file},
        "corpus": {"dataset_version": corpus_version},
    }
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    return tmp_path / "results"


def judge_run(results):
    return judge.run(
        "r1",
        results_dir=results,
        ollama=lambda *a, **k: pytest.fail("the judge was called"),
    )


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_the_judge_accepts_the_split_names_of_both_versions_and_follows_the_dataset(
    monkeypatch, tmp_path, version
):
    results = judge_run_dir(
        tmp_path, f"data/workload-{version}-validation.json", version
    )
    patch_profile(monkeypatch, version, references_dir=tmp_path / f"refs-{version}")
    # No references exist in the temp folder, so it stops there, and the message names the folder it read.
    with pytest.raises(judge.JudgeRefused) as refused:
        judge_run(results)
    message = str(refused.value)
    assert str(tmp_path / f"refs-{version}" / "validation" / "version.json") in message


def test_the_judge_refuses_a_manifest_whose_corpus_is_not_its_workloads(tmp_path):
    results = judge_run_dir(tmp_path, "data/workload-v1-validation.json", "v2")
    with pytest.raises(
        judge.JudgeRefused, match="names corpus 'v2' but its workload file is v1"
    ):
        judge_run(results)


def test_the_judge_still_refuses_a_workload_file_that_is_no_split_of_v1_or_v2(tmp_path):
    results = judge_run_dir(tmp_path, "data/workload-v3-validation.json", "v3")
    with pytest.raises(judge.JudgeRefused, match="not a v1 or v2 split file"):
        judge_run(results)


def test_the_workload_pattern_gives_the_version_then_the_split():
    match = judge.WORKLOAD_SPLIT.search("data/workload-v2-test.json")
    assert match.groups() == ("2", "test")
    assert judge.WORKLOAD_SPLIT.search("data/workload-v1-validation.json").groups() == (
        "1",
        "validation",
    )
    assert judge.WORKLOAD_SPLIT.search("data/workload-v2.json") is None


# =================================================================================================
# run_manifest
# =================================================================================================
def make_repo(tmp_path, version="v2", digest="t" * 64, file_version=None):
    repo = tmp_path / "repo"
    (repo / "data").mkdir(parents=True, exist_ok=True)
    (repo / "rag" / "src" / "rag").mkdir(parents=True, exist_ok=True)
    (repo / "data" / f"{version}-freeze.json").write_text(
        json.dumps(
            {
                "dataset_version": file_version or version,
                "snapshot_digest": digest,
                "run_files": {
                    "validation": {"k_distinct_queries": 1500, "cache_capacity": 375},
                    "test": {"k_distinct_queries": 1520, "cache_capacity": 380},
                },
            }
        )
    )
    (repo / "data" / f"workload-{version}-validation.json").write_text("[]\n")
    (repo / "rag" / "src" / "rag" / "retrieve.py").write_text("# retrieval source\n")
    return repo


def built_manifest(tmp_path, repo, dataset):
    run_dir = write_run(tmp_path / "results", good_records())
    log = tmp_path / "gateway.log"
    log.write_text(GOOD_LOG)
    manifest = rm.build_manifest(
        run_dir,
        log,
        "validation",
        repo=repo,
        now=lambda: "2026-11-15T12:00:00+00:00",
        dataset=dataset,
        **FAKES,
    )
    return manifest, run_dir, log


def test_run_manifest_reads_v2s_freeze_and_workload_under_dataset_v2(tmp_path):
    repo = make_repo(tmp_path, "v2", digest="t" * 64)
    manifest, _run_dir, _log = built_manifest(tmp_path, repo, "v2")
    assert manifest["corpus"] == {"dataset_version": "v2", "snapshot_digest": "t" * 64}
    assert manifest["workload"]["file"] == "data/workload-v2-validation.json"
    assert manifest["workload"]["K"] == 1500
    assert manifest["workload"]["frozen_cache_capacity"] == 375


def test_run_manifest_refuses_a_freeze_file_that_is_another_versions(tmp_path):
    repo = make_repo(tmp_path, "v2", file_version="v1")
    with pytest.raises(rm.ManifestError, match="not of the run's dataset 'v2'"):
        built_manifest(tmp_path, repo, "v2")


def test_the_write_command_takes_the_dataset_from_its_option(monkeypatch):
    seen = []
    monkeypatch.setattr(rm, "write", lambda args: seen.append(args.dataset) or 0)
    base = [
        "write",
        "--run-id",
        "r",
        "--gateway-log",
        "l",
        "--split",
        "validation",
        "--frozen-np",
        "1",
        "--ollama-version",
        "v",
        "--llm-blob",
        "b",
        "--cache-ram",
        "0",
        "--ctx-checkpoints",
        "0",
    ]
    assert rm.main(base) == 0
    assert rm.main([*base, "--dataset", "v2"]) == 0
    assert seen == ["v1", "v2"]


def test_the_check_refuses_a_corpus_digest_that_is_not_the_freeze_files(
    tmp_path, capsys
):
    repo = make_repo(tmp_path, "v2", digest="t" * 64)
    manifest, run_dir, log = built_manifest(tmp_path, repo, "v2")
    (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    argv = [
        "check",
        "--run-id",
        RUN_ID,
        "--results-dir",
        str(tmp_path / "results"),
        "--gateway-log",
        str(log),
        "--repo",
        str(repo),
    ]
    assert rm.main(argv) == 0
    assert "run-manifest-check: ok" in capsys.readouterr().out

    # The freeze file moves on (or the manifest was written against another one).
    make_repo(tmp_path, "v2", digest="u" * 64)
    assert rm.main(argv) == 1
    out = capsys.readouterr().out
    assert "corpus.snapshot_digest is not v2-freeze.json's" in out


def test_the_freeze_check_looks_in_the_freeze_file_of_the_version_the_manifest_names(
    tmp_path,
):
    repo = make_repo(tmp_path, "v2", digest="t" * 64)
    manifest, _run_dir, _log = built_manifest(tmp_path, repo, "v2")
    assert rm.freeze_problems(manifest, repo) == []

    # The same digest under `v1` is refused: v2's manifest is compared with v2's file only.
    manifest["corpus"]["dataset_version"] = "v1"
    problems = rm.freeze_problems(manifest, repo)
    assert len(problems) == 1 and "v1-freeze.json" in problems[0]

    manifest["corpus"]["dataset_version"] = "../etc"
    assert "not a dataset version" in rm.freeze_problems(manifest, repo)[0]


def test_the_freeze_check_leaves_a_missing_field_to_the_manifest_check():
    assert rm.freeze_problems({"corpus": {"dataset_version": "v1"}}) == []
    assert rm.freeze_problems({}) == []


# =================================================================================================
# point_metrics (plan step 1.5)
# =================================================================================================
def test_point_metrics_maps_the_split_files_of_both_versions():
    assert point_metrics.SPLIT_FILES == {
        "workload-v1-validation.json": "validation",
        "workload-v1-test.json": "test",
        "workload-v2-validation.json": "validation",
        "workload-v2-test.json": "test",
    }
