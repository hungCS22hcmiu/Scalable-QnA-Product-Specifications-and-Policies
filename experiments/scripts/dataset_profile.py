"""One place that names every path and constant a dataset version needs (item 6.0b, design 3.2).

    from dataset_profile import profile
    prof = profile("v2")
    prof.corpus_dir        # data/v2

Each script that was bound to `v1` takes `--dataset v1|v2` (default `v1`) and sets its defaults from
the profile. An explicit path flag still wins.

`v1`'s profile is built from the existing module constants, by reference, never re-typed, so a script
run with the default sees exactly what it saw before. `v2`'s paths are the design's. The scripts are
imported inside `profile()` and not at module level, because the scripts import this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from build_pqa import LeafSpec

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = "v1"
DATASETS = ("v1", "v2")
V2_TRAIL = REPO_ROOT / "docs" / "work" / "2026-11-15-corpus-v2"

# G5's condition axes that `v2` adds to `corpus_gate.CONDITION_AXES`, declared before the first new
# policy document is written (design 3.4). Empty until plan step 3.2.
V2_NEW_AXES: dict[str, dict[str, tuple[str, ...]]] = {}


@dataclass(frozen=True)
class Profile:
    version: str  # "v1" | "v2"
    leaves: tuple[LeafSpec, ...]  # v1: build_pqa.LEAVES; v2: those six + V2_NEW_LEAVES
    quota: dict[str, int]  # per leaf; v1: select_pqa.QUOTA
    corpus_dir: Path  # data/v1 | data/v2
    draft_dir: Path  # data/v1-draft | data/v2-draft (gitignored)
    policy_dir: Path  # data/policies-v1 | data/policies-v2 (tracked)
    pqa_manifest: Path  # data/pqa-manifest.json | data/pqa-manifest-v2.json
    selection: Path  # data/pqa-selection.json | data/pqa-selection-v2.json
    workload_stem: str  # "workload-v1" | "workload-v2"
    workload_manifest: (
        Path  # data/workload-manifest.json | data/workload-v2-manifest.json
    )
    freeze: Path  # data/v1-freeze.json | data/v2-freeze.json
    references_dir: Path  # experiments/references | experiments/references/v2
    rules: Path  # the 2026-10-21 trail's rules.md | this trail's rules-v2.md
    condition_axes: dict  # v1: corpus_gate.CONDITION_AXES; v2: those + V2_NEW_AXES
    v1_split_map: Path | None  # None | data/workload-v1.json (design 3.6, "The split")

    @property
    def layer_path(self) -> Path:
        """The workload's model layer (item 3.4): `data/v1-draft/workload/model-layer.jsonl`."""
        return self.draft_dir / "workload" / "model-layer.jsonl"

    @property
    def interim_dir(self) -> Path:
        """Where item 3.1's interim files go: `data/v1-draft/pqa`, as `build_pqa.INTERIM_DIR`."""
        return self.draft_dir / "pqa"


def profile(version: str) -> Profile:
    """The profile of one dataset version. An unknown version raises ValueError naming the two."""
    if version not in DATASETS:
        raise ValueError(
            f"unknown dataset version {version!r}: the known ones are "
            f"{DATASETS[0]!r} and {DATASETS[1]!r}"
        )

    import build_pqa
    import build_workload
    import check_policies
    import corpus_gate
    import freeze_corpus
    import judge_references
    import select_pqa

    data = freeze_corpus.REPO_ROOT / "data"
    if version == "v1":
        # Not `freeze_corpus.default_paths()`: that reads this profile, so asking it would loop.
        return Profile(
            version="v1",
            leaves=build_pqa.LEAVES,
            quota=select_pqa.QUOTA,
            corpus_dir=data / freeze_corpus.VERSION,
            draft_dir=select_pqa.DRAFT_DIR,
            policy_dir=check_policies.DEFAULT_DIR,
            pqa_manifest=build_pqa.MANIFEST_PATH,
            selection=select_pqa.SELECTION_PATH,
            workload_stem=f"workload-{build_workload.WORKLOAD_VERSION}",
            workload_manifest=build_workload.DATA_DIR / build_workload.MANIFEST_NAME,
            freeze=data / f"{freeze_corpus.VERSION}-freeze.json",
            references_dir=judge_references.REFERENCES_DIR,
            rules=build_workload.RULES_PATH,
            condition_axes=corpus_gate.CONDITION_AXES,
            v1_split_map=None,
        )
    return Profile(
        version="v2",
        leaves=(*build_pqa.LEAVES, *build_pqa.V2_NEW_LEAVES),
        # `v1`'s quota for the six `v1` leaves (`v2`'s draw on them is `v1`'s), 25 per new department.
        quota=select_pqa.v2_quota(build_pqa.V2_NEW_LEAVES),
        corpus_dir=data / "v2",
        draft_dir=data / "v2-draft",
        policy_dir=data / "policies-v2",
        pqa_manifest=data / "pqa-manifest-v2.json",
        selection=data / "pqa-selection-v2.json",
        workload_stem="workload-v2",
        workload_manifest=data / "workload-v2-manifest.json",
        freeze=data / "v2-freeze.json",
        references_dir=judge_references.REFERENCES_DIR / "v2",
        rules=V2_TRAIL / "rules-v2.md",
        condition_axes={**corpus_gate.CONDITION_AXES, **V2_NEW_AXES},
        v1_split_map=data / f"workload-{build_workload.WORKLOAD_VERSION}.json",
    )
