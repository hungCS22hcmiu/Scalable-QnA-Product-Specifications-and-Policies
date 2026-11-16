"""Tests for the dataset profile (item 6.0b, design 3.2).

The profile is the one place that names a version's paths and constants. If `v1`'s profile held a
re-typed path or quota, a script run with the default would rebuild `v1` differently and raise no
error. So every `v1` field is compared with the constant it mirrors, and `v2` must differ from `v1`
on every path.
"""

import dataclasses
from pathlib import Path

import build_pqa
import build_workload
import check_policies
import corpus_gate
import dataset_profile
import freeze_corpus
import judge_references
import pytest
import select_pqa
from dataset_profile import DATASETS, Profile, profile

REPO = Path(__file__).resolve().parents[2]


def test_the_known_versions_are_v1_and_v2_and_the_default_is_v1():
    assert DATASETS == ("v1", "v2")
    assert dataset_profile.DEFAULT_DATASET == "v1"


def test_v1_fields_equal_the_constants_they_mirror():
    p = profile("v1")
    v1_paths = freeze_corpus.default_paths()
    assert p.version == "v1"
    assert p.leaves is build_pqa.LEAVES
    assert p.quota is select_pqa.QUOTA
    assert p.corpus_dir == v1_paths.corpus_dir
    assert p.draft_dir == select_pqa.DRAFT_DIR
    assert p.policy_dir == check_policies.DEFAULT_DIR
    assert p.pqa_manifest == build_pqa.MANIFEST_PATH
    assert p.selection == select_pqa.SELECTION_PATH
    assert p.workload_stem == f"workload-{build_workload.WORKLOAD_VERSION}"
    assert p.workload_manifest == build_workload.DATA_DIR / build_workload.MANIFEST_NAME
    assert p.freeze == v1_paths.record
    assert p.references_dir == judge_references.REFERENCES_DIR
    assert p.rules == build_workload.RULES_PATH
    assert p.condition_axes is corpus_gate.CONDITION_AXES
    assert p.v1_split_map is None


def test_v1_paths_are_the_ones_the_scripts_used_before_the_profile_existed():
    p = profile("v1")
    data = REPO / "data"
    assert p.corpus_dir == data / "v1"
    assert p.draft_dir == data / "v1-draft"
    assert p.policy_dir == data / "policies-v1"
    assert p.pqa_manifest == data / "pqa-manifest.json"
    assert p.selection == data / "pqa-selection.json"
    assert p.workload_stem == "workload-v1"
    assert p.workload_manifest == data / "workload-manifest.json"
    assert p.freeze == data / "v1-freeze.json"
    assert p.references_dir == REPO / "experiments" / "references"


def test_every_v2_path_differs_from_v1s():
    v1, v2 = profile("v1"), profile("v2")
    checked = []
    for field in dataclasses.fields(Profile):
        a, b = getattr(v1, field.name), getattr(v2, field.name)
        if isinstance(a, Path):
            assert a != b, f"{field.name} is the same path in v1 and v2: {a}"
            checked.append(field.name)
    assert v1.workload_stem != v2.workload_stem
    assert v2.version == "v2"
    # Every path field was looked at, none skipped by a type slip.
    assert set(checked) == {
        "corpus_dir",
        "draft_dir",
        "policy_dir",
        "pqa_manifest",
        "selection",
        "workload_manifest",
        "freeze",
        "references_dir",
        "rules",
    }


def test_v2_paths_are_the_designs():
    p = profile("v2")
    data = REPO / "data"
    assert p.corpus_dir == data / "v2"
    assert p.draft_dir == data / "v2-draft"
    assert p.policy_dir == data / "policies-v2"
    assert p.pqa_manifest == data / "pqa-manifest-v2.json"
    assert p.selection == data / "pqa-selection-v2.json"
    assert p.workload_stem == "workload-v2"
    assert p.workload_manifest == data / "workload-v2-manifest.json"
    assert p.freeze == data / "v2-freeze.json"
    assert p.references_dir == REPO / "experiments" / "references" / "v2"
    assert p.rules == (REPO / "docs" / "work" / "2026-11-15-corpus-v2" / "rules-v2.md")
    assert p.v1_split_map == data / "workload-v1.json"


def test_v2_leaves_start_with_v1s_six_in_order():
    p = profile("v2")
    assert p.leaves[: len(build_pqa.LEAVES)] == build_pqa.LEAVES
    assert p.leaves[len(build_pqa.LEAVES) :] == build_pqa.V2_NEW_LEAVES
    assert len(build_pqa.LEAVES) == 6


def test_v2_keeps_v1s_quota_for_the_six_v1_leaves():
    quota = profile("v2").quota
    for leaf, n in select_pqa.QUOTA.items():
        assert quota[leaf] == n


def test_v2_axes_hold_every_v1_axis_unchanged():
    axes = profile("v2").condition_axes
    for axis, values in corpus_gate.CONDITION_AXES.items():
        assert axes[axis] == values


def test_a_new_axis_cannot_change_a_v1_axis():
    # V2_NEW_AXES is added after v1's axes, so a name clash would silently replace v1's word list.
    assert not set(dataset_profile.V2_NEW_AXES) & set(corpus_gate.CONDITION_AXES)


@pytest.mark.parametrize("version", ["v3", "", "dev-v0", "V1"])
def test_an_unknown_version_raises_value_error_naming_the_two_known_ones(version):
    with pytest.raises(ValueError, match="'v1' and 'v2'"):
        profile(version)


def test_the_profile_is_frozen():
    p = profile("v1")
    with pytest.raises(dataclasses.FrozenInstanceError):
        p.version = "v2"
