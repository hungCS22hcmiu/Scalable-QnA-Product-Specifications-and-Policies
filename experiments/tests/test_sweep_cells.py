"""Item 6.2, done condition 3 (docs/work/2026-11-18-config-sweep/design.md): the cell file is Entry 10's.

Entry 10 of docs/preregistration.md names the sweep: configurations 1 and 2 once; 3, 3' and the three arms of 4
at each of ten tau values; 52 runs. The expected list is spelled out here, not taken from `sweep.build_cells`,
so a driver that drifted from the entry would fail. A wrong or missing cell is a silent failure: the sweep
would still finish, on a different design. No Ollama, no Redis, no gateway.
"""

import json
from pathlib import Path

import pytest
import sweep

CELL_FILE = Path(__file__).resolve().parents[1] / "sweep" / "cells-v2-validation.json"

# Entry 10, written out: the grid, and (configuration, support gate, MIXED lane) of every tau-dependent row.
ENTRY_10_TAUS = [0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98]
ENTRY_10_ROWS = [
    ("3", "off", "off"),
    ("3p", "off", "off"),
    ("4", "off", "off"),
    ("4", "on", "off"),
    ("4", "on", "on"),
]


def entry_10():
    cells = {("1", "off", "off", None), ("2", "off", "off", None)}
    cells |= {(c, g, m, t) for c, g, m in ENTRY_10_ROWS for t in ENTRY_10_TAUS}
    return cells


def keyed(cells):
    return [(c["config"], c["support_gate"], c["mixed_lane"], c["tau"]) for c in cells]


def test_entry_10_has_52_cells():
    assert len(entry_10()) == 52  # 5 x 10 + 2, as Entry 10 says


def test_the_cell_file_has_exactly_entry_10s_52_cells_no_other_and_no_repeat():
    cells = json.loads(CELL_FILE.read_text())
    assert len(cells) == 52
    assert len(set(keyed(cells))) == 52
    assert set(keyed(cells)) == entry_10()
    assert len({c["cell"] for c in cells}) == 52


def test_the_cell_file_is_what_write_cells_writes(tmp_path):
    out = tmp_path / "cells.json"
    sweep.write_cells(out)
    assert out.read_text() == CELL_FILE.read_text()


def test_the_cell_file_loads_and_every_cell_has_the_five_keys():
    cells = sweep.load_cells(CELL_FILE)
    assert all(set(sweep.CELL_KEYS) <= set(c) for c in cells)


def test_configurations_1_and_2_have_no_tau_and_both_arms_off():
    cells = {
        c["config"]: c
        for c in json.loads(CELL_FILE.read_text())
        if c["config"] in ("1", "2")
    }
    assert set(cells) == {"1", "2"}
    for c in cells.values():
        assert (c["tau"], c["support_gate"], c["mixed_lane"]) == (None, "off", "off")


def test_configurations_3_and_3p_have_no_gate_and_no_mixed_lane():
    for c in json.loads(CELL_FILE.read_text()):
        if c["config"] in ("3", "3p"):
            assert (c["support_gate"], c["mixed_lane"]) == ("off", "off")


def test_each_tau_dependent_row_has_the_ten_taus_in_order():
    cells = json.loads(CELL_FILE.read_text())
    for config, gate, mixed in ENTRY_10_ROWS:
        taus = [
            c["tau"]
            for c in cells
            if (c["config"], c["support_gate"], c["mixed_lane"])
            == (config, gate, mixed)
        ]
        assert taus == ENTRY_10_TAUS


def test_write_cells_refuses_an_existing_file(tmp_path):
    out = tmp_path / "cells.json"
    out.write_text("[]")
    with pytest.raises(sweep.SweepStop, match="exists"):
        sweep.write_cells(out)
    assert out.read_text() == "[]"


def test_load_cells_refuses_a_repeated_cell_a_missing_key_and_an_unknown_configuration(
    tmp_path,
):
    good = {
        "cell": "1",
        "config": "1",
        "support_gate": "off",
        "mixed_lane": "off",
        "tau": None,
    }
    for cells, why in (
        ([good, good], "twice"),
        ([{k: v for k, v in good.items() if k != "tau"}], "lacks"),
        ([{**good, "config": "6"}], "not one of"),
    ):
        path = tmp_path / "bad.json"
        path.write_text(json.dumps(cells))
        with pytest.raises(sweep.SweepStop, match=why):
            sweep.load_cells(path)


def test_capacity_is_346_on_validation_and_344_on_test():
    assert sweep.capacity_for("validation") == 346
    assert sweep.capacity_for("test") == 344


def test_capacity_is_read_from_the_freeze_file_it_is_given(tmp_path):
    freeze = tmp_path / "freeze.json"
    freeze.write_text(
        json.dumps(
            {
                "run_files": {
                    "validation": {"cache_capacity": 7},
                    "test": {"cache_capacity": 9},
                }
            }
        )
    )
    assert (
        sweep.capacity_for("validation", freeze),
        sweep.capacity_for("test", freeze),
    ) == (7, 9)


@pytest.mark.parametrize("split", ["validation", "test"])
def test_env_for_gives_mutation_off_and_scope_arm_off_on_every_cell(split):
    capacity = sweep.capacity_for(split)
    for cell in json.loads(CELL_FILE.read_text()):
        env = sweep.env_for(cell, split, "RUN", capacity, {})
        assert (env["MUTATION"], env["SCOPE_ARM"]) == ("off", "off")
        assert env["CACHE_CAPACITY"] == str(capacity)
        assert env["CONFIG_ID"] == cell["config"] and env["RUN_ID"] == "RUN"


def test_env_for_sets_tau_and_the_arms_of_the_cell_and_no_tau_for_1_and_2():
    cells = {c["cell"]: c for c in json.loads(CELL_FILE.read_text())}
    env = sweep.env_for(cells["4-on-on-0.86"], "validation", "R", 346, {})
    assert (env["REUSE_TAU"], env["SUPPORT_GATE"], env["LANE_SIGMA_HI"]) == (
        "0.86",
        "on",
        "0.60",
    )
    env = sweep.env_for(cells["4-off-off-0.80"], "validation", "R", 346, {})
    assert (env["REUSE_TAU"], env["SUPPORT_GATE"], env["LANE_SIGMA_HI"]) == (
        "0.80",
        "off",
        "0.20",
    )
    for one in ("1", "2"):
        assert "REUSE_TAU" not in sweep.env_for(
            cells[one], "validation", "R", 346, {"REUSE_TAU": "0.5"}
        )


def test_env_for_never_leaves_a_variable_of_the_shell_in_the_gateways_environment():
    assert len(sweep.GATEWAY_VARS) == 15
    cell = json.loads(CELL_FILE.read_text())[0]
    base = {v: "stale" for v in sweep.GATEWAY_VARS} | {"PATH": "/bin", "HOME": "/h"}
    env = sweep.env_for(cell, "validation", "R", 346, base)
    assert (
        env["PATH"] == "/bin" and env["HOME"] == "/h"
    )  # what the cell does not touch is kept
    for var in (
        "LANE_SIGMA",
        "REUSE_THETA",
        "CACHE_WRITES",
        "RESULTS_DIR",
        "REUSE_TAU_HIGH",
        "REUSE_TAU_P",
        "DATASET_EPOCH_FILE",
        "REUSE_TAU",
    ):
        assert var not in env  # stale and not set by this cell
    assert (
        env["RUN_ID"] == "R"
    )  # a variable the cell sets is the cell's, never the shell's
    assert base["LANE_SIGMA"] == "stale"  # the caller's dict is not edited


def test_run_id_is_utc_names_the_config_and_the_cell_and_never_ends_in_explore():
    import datetime

    cell = {"cell": "4-on-off-0.86", "config": "4"}
    now = datetime.datetime(
        2026, 11, 29, 17, 5, 9, tzinfo=datetime.timezone(datetime.timedelta(hours=7))
    )
    assert (
        sweep.run_id_for(cell, "validation", now)
        == "2026-11-29T10-05-09_cfg4_sweep-4-on-off-0.86"
    )
    assert (
        sweep.run_id_for(cell, "test", now)
        == "2026-11-29T10-05-09_cfg4_test-4-on-off-0.86"
    )
    for c in json.loads(CELL_FILE.read_text()):
        assert not sweep.run_id_for(c, "validation", now).endswith("-explore")
