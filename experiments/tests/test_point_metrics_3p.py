"""Item 6.0, done condition 12, second half: `point_metrics.py` labels configuration 3' as `"3p"`.

Configuration 3 (similarity over the whole cache) and configuration 3' (similarity within the product) are both
`config_id` 3 in a record. `select_point.py` already builds one frontier per `config` label and reads `"3p"` as the
second baseline, so a `config` of `"3"` for both would pool twenty runs of two baselines into one frontier and print a
plausible number. The label comes from the manifest's `arms.search_scope`. Nothing else in `point_metrics.py`
changes: preregistration.md Entry 20 records the new hash and says counting is unchanged.
"""

import point_metrics as pm
import pytest
import select_point as sp
import yaml
from test_point_metrics import FLOOR, base_rows, write_run


@pytest.mark.parametrize(
    "arms, want",
    [
        ({"config_id": 3, "search_scope": "product"}, "3p"),
        ({"config_id": 3, "search_scope": "cache"}, "3"),
        ({"config_id": 4, "search_scope": "namespace"}, "4"),
        ({"config_id": 5, "search_scope": "namespace"}, "5"),
        ({"config_id": 1, "search_scope": "none"}, "1"),
        ({"config_id": 2, "search_scope": "none"}, "2"),
        # A manifest from before item 6.0 has no search_scope: read as it always was.
        ({"config_id": 3}, "3"),
        ({"config_id": 4}, "4"),
        # `product` only means 3' on configuration 3.
        ({"config_id": 4, "search_scope": "product"}, "4"),
        ({"config_id": "3", "search_scope": "product"}, "3p"),
    ],
)
def test_the_label_is_3p_only_for_configuration_3_within_the_product(arms, want):
    assert pm.config_label(arms) == want


def with_scope(run_dir, scope):
    """Add `arms.search_scope` to a fixture run's manifest, as a run from item 6.0 on has it."""
    path = run_dir / "manifest.yaml"
    manifest = yaml.safe_load(path.read_text())
    if scope is not None:
        manifest["arms"]["search_scope"] = scope
    path.write_text(yaml.safe_dump(manifest))
    return run_dir


def test_point_labels_each_run_from_its_manifest(tmp_path):
    cases = [
        ("p3p", 3, "product", "3p"),
        ("p3", 3, "cache", "3"),
        ("p4", 4, "namespace", "4"),
        ("p3-old", 3, None, "3"),
        ("p4-old", 4, None, "4"),
    ]
    for run_id, config_id, scope, want in cases:
        run = write_run(tmp_path, run_id, base_rows(), config_id=config_id)
        point = pm.point(with_scope(run, scope), FLOOR)
        assert point["config"] == want, run_id
        assert point["arms"]["config_id"] == config_id


def test_the_label_changes_nothing_that_is_counted(tmp_path):
    a = pm.point(with_scope(write_run(tmp_path, "a", base_rows(), config_id=3), "cache"), FLOOR)
    b = pm.point(with_scope(write_run(tmp_path, "b", base_rows(), config_id=3), "product"), FLOOR)
    drop = {"run_id", "config", "arms"}
    assert {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}
    assert (a["config"], b["config"]) == ("3", "3p")


def test_select_point_builds_one_frontier_per_baseline(tmp_path):
    points = [
        pm.point(with_scope(write_run(tmp_path, "r3", base_rows(), config_id=3), "cache"), FLOOR),
        pm.point(with_scope(write_run(tmp_path, "r3p", base_rows(), config_id=3), "product"), FLOOR),
    ]
    result = sp.select(points)
    assert sorted(result["configs"]) == ["3", "3p"], "3 and 3' were pooled into one configuration"
