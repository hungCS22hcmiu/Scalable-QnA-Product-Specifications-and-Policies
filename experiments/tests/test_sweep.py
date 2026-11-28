"""Item 6.2, done conditions 2 and 7 (docs/work/2026-11-18-config-sweep/design.md): the sweep driver, on fakes.

A cell is a chain of steps on a real machine: Redis, a gateway, Ollama, 70 minutes. Its silent failures are
the ones these tests pin: a cell that starts before the pressure is green, a port held by a stale gateway,
a not-green run that is judged, a run that is silently repeated for ever, a resume that replays a finished
cell or picks one of two done runs, a variable left in the shell, and a sweep that edits a run it did not
make. Every machine fact is injected: make, the gateway, the pressure, the ports, the clock and git are fakes,
and the results tree is a temp folder. No Ollama, no Redis, no gateway, no network, no real run.
"""

import copy
import datetime
import hashlib
import json
from pathlib import Path

import pytest
import sweep
import yaml

CELLS = {c["cell"]: c for c in sweep.build_cells()}
C1, C4 = CELLS["1"], CELLS["4-on-off-0.86"]
C3P = CELLS["3p-off-off-0.90"]
T0 = datetime.datetime(2026, 12, 1, 8, 0, 0, tzinfo=datetime.timezone.utc)
SHA = "a" * 40


def manifest_for(
    run_id,
    env,
    *,
    green=True,
    admissible=True,
    capacity=None,
    dirty=False,
    sha=SHA,
    gate_ok=True,
):
    """The manifest the real `run-manifest` would write for a run started with `env`."""
    config = env["CONFIG_ID"]
    arms = {
        "config_id": 3 if config == "3p" else int(config),
        "mutation": env["MUTATION"],
        "support_gate": env["SUPPORT_GATE"],
        "mixed_lane": "on" if env["LANE_SIGMA_HI"] == "0.60" else "off",
        "scope_arm": env["SCOPE_ARM"],
        "search_scope": {"1": "none", "2": "none", "3": "cache", "3p": "product"}.get(
            config, "namespace"
        ),
        "cache_writes": "off" if config == "1" else "on",
    }
    verdict = {
        "rule_6": True,
        "rule_10": True,
        "rule_12": True,
        "i9": True,
        "green": green,
    }
    verdict["admissible"] = admissible and green
    return {
        "manifest_version": 2,
        "run_id": run_id,
        "gateway": {"git_sha": sha, "dirty": dirty},
        "arms": arms,
        "workload": {
            "file": "data/workload-v2-validation.json",
            "frozen_cache_capacity": 346,
        },
        "cache": {
            "capacity": int(env["CACHE_CAPACITY"]) if capacity is None else capacity,
            "tau_run": float(env.get("REUSE_TAU", "0.85")),
        },
        "generator": {"model": "gen:2b"},
        "records": {
            "count": 10,
            "by_cache": {"MISS": 6, "TIER1_HIT": 1, "TIER2_HIT": 3},
        },
        "pressure": {
            "first_at": "2026-12-01T08:00:00+00:00",
            "last_at": "2026-12-01T08:30:00+00:00",
        },
        "admissibility": verdict,
    }


def write_judged(run_dir, unparsed=0, reportable=True):
    (run_dir / "judge").mkdir()
    summary = {
        "verdicts": {"CORRECT": 5, "INCORRECT": 1, "UNPARSED": unparsed},
        "rates_reportable": reportable,
    }
    (run_dir / "judge" / "summary.json").write_text(json.dumps(summary))


class FakeGateway:
    def __init__(self, deps, env):
        self.deps, self.env, self.sigints, self.alive = deps, env, 0, True
        self.stalls = deps.stall_gateway

    def poll(self):
        return None if self.alive else 0

    def sigint(self):
        self.sigints += 1
        self.deps.events.append("sigint")
        self.alive = False

    def wait(self, timeout):
        if self.stalls:
            self.alive = True
            return None
        return 0


class FakeSampler:
    def __init__(self, deps, path):
        self.deps, self.path = deps, path

    def start(self):
        self.deps.events.append("sampler start")
        self.levels = self.deps.run_levels.pop(0) if self.deps.run_levels else [1, 1]
        self._write(self.levels[0])
        self.deps.sampler_made.append(self.path)

    def _write(self, level):
        with open(self.path, "a") as f:
            f.write(
                json.dumps({"t": "2026-12-01T08:00:00+00:00", "level": level}) + "\n"
            )

    def stop(self):
        self.deps.events.append("sampler stop")
        for level in self.levels[1:]:
            self._write(level)


class FakeDeps:
    """The machine. `results` is the fake results tree; `events` is every step in order."""

    def __init__(self, results):
        self.results, self.now_t = Path(results), T0
        self.events, self.calls, self.gateways, self.sampler_made = [], [], [], []
        self.pre_levels, self.busy, self.run_levels = [], set(), []
        self.stall_gateway = False
        self.replay_rc = self.judge_rc = self.manifest_rc = 0
        self.judge_mode, self.unparsed = "ok", 0
        self.manifest_over, self.envs = {}, {}
        self.git_tracked, self.git_time, self.diff_quiet = (
            True,
            "2026-12-02T09:00:00+00:00",
            True,
        )

    # time and pressure
    def now(self):
        self.now_t += datetime.timedelta(seconds=1)
        return self.now_t

    def sleep(self, seconds):
        self.events.append(f"sleep {seconds}")
        self.now_t += datetime.timedelta(seconds=seconds)

    def pressure(self):
        return self.pre_levels.pop(0) if self.pre_levels else 1

    def port_busy(self, port):
        return port in self.busy

    def stats_ok(self):
        return True

    # the gateway and the sampler
    def start_gateway(self, env, log_path):
        self.events.append("gateway start")
        run_id = env["RUN_ID"]
        (self.results / run_id / "raw").mkdir(parents=True)
        (self.results / run_id / "raw" / "requests.jsonl").write_text("{}\n")
        self.envs[run_id] = env
        gw = FakeGateway(self, env)
        self.gateways.append(gw)
        return gw

    def make_sampler(self, path):
        return FakeSampler(self, path)

    # make, ollama
    def run(self, argv, env, log_path, stdout_path=None):
        self.calls.append((argv, env))
        arg = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in argv if "=" in a}
        if argv[:2] == ["make", "cache-reset"]:
            self.events.append("cache-reset")
            return 0
        if argv[:2] == ["make", "replay"]:
            self.events.append("replay")
            if isinstance(self.replay_rc, BaseException):
                raise self.replay_rc
            return self.replay_rc
        if argv[:2] == ["make", "run-manifest"]:
            self.events.append("run-manifest")
            if self.manifest_rc:
                return self.manifest_rc
            run_id = arg["RUN_ID"]
            levels = [
                json.loads(line)["level"]
                for line in Path(arg["PRESSURE"]).read_text().splitlines()
            ]
            manifest = manifest_for(
                run_id,
                self.envs[run_id],
                green=all(lv == 1 for lv in levels),
                **self.manifest_over,
            )
            (self.results / run_id / "manifest.yaml").write_text(
                yaml.safe_dump(manifest)
            )
            return 0
        if argv[0] == "ollama":
            self.events.append(f"ollama stop {argv[2]}")
            return 0
        if argv[:2] == ["make", "judge"]:
            self.events.append("judge")
            run_dir = self.results / arg["RUN_ID"]
            if self.judge_mode == "partial":
                (run_dir / "judge.partial").mkdir()
                return 1
            if self.judge_rc:
                return self.judge_rc
            write_judged(run_dir, unparsed=self.unparsed)
            return 0
        if argv[:3] == ["make", "-s", "point-metrics"]:
            self.events.append("point-metrics")
            stdout_path.write_text("{}")
            return 0
        raise AssertionError(f"unexpected command {argv}")

    # git
    def git_diff_quiet(self, a, b, paths):
        return self.diff_quiet

    def git_tracked_clean(self, path):
        return self.git_tracked

    def git_added_time(self, needle, path):
        return self.git_time


@pytest.fixture
def world(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    deps = FakeDeps(results)
    base = {"PATH": "/bin", **{v: "stale" for v in sweep.GATEWAY_VARS}}
    ctx = sweep.Ctx(
        "validation",
        results,
        tmp_path / "evidence",
        346,
        base,
        deps,
        out=lambda m: None,
    )
    return ctx, deps, results


def add_run(results, cell, name, *, judged=True, unparsed=0, **over):
    """A run already in the tree: the manifest a gateway of that cell would give, and (judged) its judge/."""
    run_id = f"2026-11-30T10-00-0{name}_cfg{cell['config']}_sweep-{cell['cell']}"
    env = sweep.env_for(cell, "validation", run_id, 346, {})
    run_dir = results / run_id
    (run_dir / "raw").mkdir(parents=True)
    (run_dir / "raw" / "requests.jsonl").write_text("{}\n")
    (run_dir / "manifest.yaml").write_text(
        yaml.safe_dump(manifest_for(run_id, env, **over))
    )
    if judged:
        write_judged(run_dir, unparsed=unparsed)
    return run_dir


def tree_hash(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


# =================================================================================================
# One cell
# =================================================================================================
def test_a_cell_runs_its_steps_in_the_order_of_the_design(world):
    ctx, deps, results = world
    assert sweep.run_sweep([C4], ctx) == 0
    assert deps.events == [
        "cache-reset", "gateway start", "sampler start", "replay", "sigint", "sampler stop",
        "run-manifest", "ollama stop gen:2b", "judge", "point-metrics",
    ]  # fmt: skip
    (run_dir,) = [p for p in results.iterdir()]
    assert sweep.state_of(run_dir) == sweep.DONE
    assert (ctx.evidence / "points" / f"{run_dir.name}.json").read_text() == "{}"


def test_the_gateway_gets_the_cells_environment_and_the_steps_get_none_of_the_gateways_variables(
    world,
):
    ctx, deps, _ = world
    sweep.run_sweep([C4], ctx)
    env = deps.gateways[0].env
    assert (
        env["CONFIG_ID"],
        env["REUSE_TAU"],
        env["CACHE_CAPACITY"],
        env["MUTATION"],
    ) == ("4", "0.86", "346", "off")
    for argv, step_env in deps.calls:
        assert not (set(sweep.GATEWAY_VARS) & set(step_env)), (
            argv
        )  # make steps see no stale gateway setting
        assert step_env["DATASET_VERSION"] == "v2"


@pytest.mark.parametrize("var", sweep.GATEWAY_VARS)
def test_env_for_removes_each_gateway_variable_that_the_cell_does_not_set(var):
    env = sweep.env_for(C1, "validation", "R", 346, {var: "stale", "PATH": "/bin"})
    assert env.get(var) != "stale"
    assert env["PATH"] == "/bin"


def test_the_pressure_must_be_1_before_a_cell_starts_it_waits_then_runs(world):
    ctx, deps, _ = world
    deps.pre_levels = [2, 4, 2, 1]
    assert sweep.run_sweep([C1], ctx) == 0
    first = deps.events.index("cache-reset")
    assert (
        deps.events[:first].count("sleep 15") == 3
    )  # three readings of 2 or 4, then 1


def test_the_sweep_exits_3_after_30_minutes_of_pressure_2_and_starts_nothing(world):
    ctx, deps, results = world
    deps.pre_levels = [2] * 10_000
    assert sweep.run_sweep([C1], ctx) == 3
    assert "cache-reset" not in deps.events and "gateway start" not in deps.events
    assert list(results.iterdir()) == []
    waited = (deps.now_t - T0).total_seconds()
    assert 30 * 60 <= waited <= 31 * 60


@pytest.mark.parametrize("port", [8080, 50051])
def test_the_sweep_refuses_while_a_stale_gateway_or_rag_server_holds_a_port(
    world, port
):
    ctx, deps, results = world
    deps.busy = {port}
    assert sweep.run_sweep([C1], ctx) == 1
    assert deps.events == [] and list(results.iterdir()) == []


# =================================================================================================
# Pressure during the run
# =================================================================================================
@pytest.mark.parametrize("bad", [2, 4])
def test_a_sample_of_2_or_4_while_the_gateway_runs_marks_the_run_not_green_and_it_is_not_judged(
    world, bad
):
    ctx, deps, results = world
    deps.run_levels = [[1, bad], [1, bad]]
    assert sweep.run_sweep([C4], ctx) == 1  # twice in a row: stops
    assert "judge" not in deps.events and "point-metrics" not in deps.events
    assert all(sweep.state_of(p) == sweep.NOT_GREEN for p in results.iterdir())


def test_a_not_green_run_is_repeated_once_under_a_new_run_id_and_the_second_one_is_judged(
    world,
):
    ctx, deps, results = world
    deps.run_levels = [[1, 2, 1], [1, 1]]
    assert sweep.run_sweep([C4], ctx) == 0
    runs = sorted(results.iterdir())
    assert len(runs) == 2 and len({p.name for p in runs}) == 2
    assert [sweep.state_of(p) for p in runs] == [sweep.NOT_GREEN, sweep.DONE]
    assert deps.events.count("replay") == 2 and deps.events.count("judge") == 1
    # the not-green run is still there, untouched: a failed run is history, never deleted
    assert (runs[0] / "manifest.yaml").exists() and not (runs[0] / "judge").exists()


def test_two_not_green_runs_in_a_row_stop_the_sweep_and_the_next_cell_is_not_started(
    world,
):
    ctx, deps, results = world
    deps.run_levels = [[1, 2], [2, 2]]
    assert sweep.run_sweep([C4, C1], ctx) == 1
    assert deps.events.count("replay") == 2
    assert len(list(results.iterdir())) == 2


def test_a_resume_tries_again_after_two_not_green_runs_of_an_earlier_call(world):
    ctx, deps, results = world
    add_run(results, C4, "1", judged=False, green=False)
    add_run(results, C4, "2", judged=False, green=False)
    assert (
        sweep.run_sweep([C4], ctx) == 0
    )  # the count of "once in a row" is within one call
    assert deps.events.count("replay") == 1


# =================================================================================================
# Every other failure stops
# =================================================================================================
def test_a_run_that_is_not_admissible_for_another_rule_stops_the_sweep_and_is_not_judged(
    world,
):
    ctx, deps, _ = world
    deps.manifest_over = {"admissible": False}
    assert sweep.run_sweep([C4, C1], ctx) == 1
    assert "judge" not in deps.events and deps.events.count("replay") == 1


def test_a_failed_replay_stops_the_sweep_with_one_sigint_and_leaves_the_run_without_a_manifest(
    world,
):
    ctx, deps, results = world
    deps.replay_rc = 1
    assert sweep.run_sweep([C4], ctx) == 1
    assert deps.gateways[0].sigints == 1 and "sampler stop" in deps.events
    (run_dir,) = list(results.iterdir())
    assert sweep.state_of(run_dir) == sweep.ABANDONED


@pytest.mark.parametrize("what", ["manifest_rc", "judge_rc"])
def test_a_make_step_that_fails_stops_the_sweep(world, what):
    ctx, deps, _ = world
    setattr(deps, what, 1)
    assert sweep.run_sweep([C4, C1], ctx) == 1
    assert deps.events.count("cache-reset") == 1  # the second cell never started


def test_a_judge_that_leaves_judge_partial_stops_the_sweep_on_resume_too(world):
    ctx, deps, results = world
    deps.judge_mode = "partial"
    assert sweep.run_sweep([C4], ctx) == 1
    (run_dir,) = list(results.iterdir())
    assert sweep.state_of(run_dir) == sweep.JUDGE_STOPPED
    before = len(deps.events)
    assert sweep.run_sweep([C4], ctx) == 1  # the author moves it aside by hand
    assert len(deps.events) == before  # no replay, no judge


def test_a_judged_run_with_unparsed_verdicts_stops_the_sweep(world):
    ctx, deps, results = world
    deps.unparsed = 2
    assert sweep.run_sweep([C4], ctx) == 1
    (run_dir,) = list(results.iterdir())
    assert sweep.state_of(run_dir) == sweep.NOT_REPORTABLE


def test_a_gateway_that_does_not_exit_after_one_sigint_gets_no_second_one(world):
    ctx, deps, _ = world
    deps.stall_gateway = True
    assert sweep.run_sweep([C4], ctx) == 1
    assert deps.gateways[0].sigints == 1
    assert "run-manifest" not in deps.events


def test_a_ctrl_c_during_the_replay_sends_the_gateway_one_sigint_and_stops_its_sampler(
    world,
):
    ctx, deps, _ = world
    deps.replay_rc = KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):
        sweep.run_sweep([C4], ctx)
    assert deps.gateways[0].sigints == 1 and "sampler stop" in deps.events


def test_a_cell_whose_gateway_never_answers_stops_it_with_one_sigint(world):
    ctx, deps, _ = world
    deps.stats_ok = lambda: False
    assert sweep.run_sweep([C4], ctx) == 1
    assert deps.gateways[0].sigints == 1 and "replay" not in deps.events


# =================================================================================================
# Resume
# =================================================================================================
def test_a_resumed_sweep_skips_a_cell_that_has_a_done_run(world):
    ctx, deps, results = world
    add_run(results, C4, "1")
    assert sweep.run_sweep([C4], ctx) == 0
    assert deps.events == []


def test_a_resumed_sweep_judges_a_run_that_waits_for_its_judge_without_a_new_replay(
    world,
):
    ctx, deps, results = world
    waiting = add_run(results, C4, "1", judged=False)
    assert sweep.run_sweep([C4], ctx) == 0
    assert deps.events == ["ollama stop gen:2b", "judge", "point-metrics"]
    assert sweep.state_of(waiting) == sweep.DONE and len(list(results.iterdir())) == 1


def test_a_folder_with_no_manifest_is_listed_as_abandoned_and_a_new_run_is_started(
    world,
):
    ctx, deps, results = world
    old = results / f"2026-11-30T09-00-00_cfg4_sweep-{C4['cell']}"
    (old / "raw").mkdir(parents=True)
    assert sweep.state_of(old) == sweep.ABANDONED
    assert sweep.runs_of(C4, "validation", results) == [old]
    assert sweep.run_sweep([C4], ctx) == 0
    assert deps.events.count("replay") == 1 and old.exists()


def test_two_done_runs_for_one_cell_stop_the_sweep_and_fail_the_status(world):
    ctx, deps, results = world
    add_run(results, C4, "1")
    add_run(results, C4, "2")
    assert sweep.run_sweep([C4], ctx) == 1
    assert deps.events == []
    _, problems = sweep.status([C4], "validation", results, deps)
    assert any("2 done runs" in p for p in problems)


def test_the_limit_stops_after_that_many_cells(world):
    ctx, deps, _ = world
    assert sweep.run_sweep([C4, C1, C3P], ctx, limit=1) == 0
    assert deps.events.count("replay") == 1


def test_a_cell_that_is_already_done_does_not_count_against_the_limit(world):
    ctx, deps, results = world
    add_run(results, C1, "1")
    assert sweep.run_sweep([C1, C4], ctx, limit=1) == 0
    assert deps.events.count("replay") == 1


# =================================================================================================
# The results tree
# =================================================================================================
def test_the_sweep_never_edits_or_removes_a_run_it_did_not_make(world):
    ctx, _deps, results = world
    done = add_run(results, C1, "1")
    bad = add_run(results, C4, "2", judged=False, green=False)
    explore = results / "2026-11-16T20-16-46_cfg4_v2-smoke-explore"
    (explore / "raw").mkdir(parents=True)
    (explore / "raw" / "requests.jsonl").write_text("{}\n")
    (explore / "manifest.yaml").write_text(
        yaml.safe_dump(
            manifest_for(explore.name, sweep.env_for(C4, "validation", "x", 346, {}))
        )
    )
    before = tree_hash(results)
    assert sweep.run_sweep([C1, C4], ctx) == 0
    after = tree_hash(results)
    for name, digest in before.items():
        assert after.get(name) == digest, f"{name} was changed or removed"
    new = {n.split("/")[0] for n in after if n not in before}
    assert new and not (new & {done.name, bad.name, explore.name})
    assert all(
        n.endswith("sweep-4-on-off-0.86") for n in new
    )  # only the new run's folder grew


def test_an_explore_run_never_belongs_to_a_cell(world):
    _, _, results = world
    explore = results / "2026-11-16T20-16-46_cfg4_sweep-4-on-off-0.86-explore"
    (explore / "raw").mkdir(parents=True)
    assert sweep.runs_of(C4, "validation", results) == []


def test_a_run_belongs_to_a_cell_by_its_manifest_not_by_its_name(world):
    _, _, results = world
    run = add_run(results, C4, "1")
    renamed = run.rename(results / "2026-11-30T10-00-01_cfg4_sweep-something-else")
    assert sweep.runs_of(C4, "validation", results) == [renamed]
    assert (
        sweep.runs_of(CELLS["4-on-off-0.88"], "validation", results) == []
    )  # another tau
    assert (
        sweep.runs_of(CELLS["4-off-off-0.86"], "validation", results) == []
    )  # another arm
    assert sweep.runs_of(C3P, "validation", results) == []  # another configuration


def test_3_and_3_prime_are_never_pooled(world):
    _, _, results = world
    cell3 = CELLS["3-off-off-0.90"]
    run3 = add_run(results, cell3, "1")
    run3p = add_run(results, C3P, "2")
    assert sweep.runs_of(cell3, "validation", results) == [run3]
    assert sweep.runs_of(C3P, "validation", results) == [run3p]


# =================================================================================================
# The status
# =================================================================================================
def status_world(world, cells=(C1, C4)):
    _ctx, deps, results = world
    for i, c in enumerate(cells, 1):
        add_run(results, c, str(i))
    return list(cells), deps, results


def test_the_status_passes_only_when_every_rule_of_condition_5_holds(world):
    cells, deps, results = status_world(world)
    rows, problems = sweep.status(cells, "validation", results, deps)
    assert problems == []
    assert [r["state"] for r in rows] == [sweep.DONE, sweep.DONE]
    assert (
        rows[1]["hits"] == 4 and rows[1]["minutes"] == 30.0 and rows[1]["attempts"] == 1
    )


def test_the_status_fails_on_a_cell_with_no_done_run(world):
    cells, deps, results = status_world(world)
    _, problems = sweep.status([*cells, C3P], "validation", results, deps)
    assert any(C3P["cell"] in p and "0 done runs" in p for p in problems)


def test_the_status_fails_on_capacity_0(world):
    _, deps, results = world
    add_run(results, C4, "1", capacity=0)
    rows, problems = sweep.status([C4], "validation", results, deps)
    assert rows[0]["state"] == sweep.NOT_ADMISSIBLE and problems


def test_the_status_fails_on_a_tau_that_is_not_the_cells(world):
    _, deps, results = world
    run = add_run(results, C4, "1")
    manifest = yaml.safe_load((run / "manifest.yaml").read_text())
    manifest["cache"]["tau_run"] = 0.85
    (run / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    _, problems = sweep.status([C4], "validation", results, deps)
    assert any("0 done runs" in p for p in problems)


def test_the_status_fails_when_a_done_run_is_dirty(world):
    _, deps, results = world
    add_run(results, C4, "1", dirty=True)
    _, problems = sweep.status([C4], "validation", results, deps)
    assert any("dirty" in p for p in problems)


def test_the_status_fails_when_gateway_changed_between_two_shas_and_not_when_it_did_not(
    world,
):
    _, deps, results = world
    add_run(results, C1, "1", sha="a" * 40)
    add_run(results, C4, "2", sha="b" * 40)
    deps.diff_quiet = True  # only documents changed between the two commits
    assert sweep.status([C1, C4], "validation", results, deps)[1] == []
    deps.diff_quiet = False
    _, problems = sweep.status([C1, C4], "validation", results, deps)
    assert any("differ between" in p for p in problems)


def test_the_status_command_exits_0_only_with_every_cell_done_and_ids_lists_them(
    world, tmp_path
):
    _ctx, deps, results = world
    cells_file = tmp_path / "cells.json"
    cells_file.write_text(json.dumps([C1, C4]))
    lines = []
    argv = ["status", "--cells", str(cells_file), "--results-dir", str(results)]
    add_run(results, C1, "1")
    assert sweep.main(argv, deps, lines.append) == 1  # C4 has no run
    add_run(results, C4, "2")
    assert sweep.main(argv, deps, lines.append) == 0
    lines.clear()
    assert sweep.main([*argv, "--ids"], deps, lines.append) == 0
    assert (
        len(lines) == 1
        and len(lines[0].split()) == 2
        and "_cfg1_" in lines[0].split()[0]
    )


# =================================================================================================
# The command: dry run, and the test-split guard
# =================================================================================================
class Untouchable:
    """A machine that must not be touched: a dry run starts nothing."""

    def now(self):
        return T0

    def __getattr__(self, name):
        raise AssertionError(f"a dry run touched the machine: {name}")


def test_a_dry_run_prints_the_52_cells_and_their_environments_and_starts_nothing(
    tmp_path,
):
    lines = []
    cells_file = tmp_path / "cells.json"
    cells_file.write_text(json.dumps(sweep.build_cells()))
    assert (
        sweep.main(
            ["run", "--dry", "--cells", str(cells_file)], Untouchable(), lines.append
        )
        == 0
    )
    body = lines[1:]
    assert "52 cells" in lines[0] and len(body) == 52
    assert all("CACHE_CAPACITY=346" in line and "MUTATION=off" in line for line in body)
    assert "REUSE_TAU=" not in body[0] and "REUSE_TAU=0.80" in body[2]


@pytest.fixture
def test_plan(tmp_path):
    cells = tmp_path / "cells-v2-test.json"
    cells.write_text(
        json.dumps([{**C1, "roles": ["baseline"], "validation_run_id": "x"}])
    )
    prereg = tmp_path / "preregistration.md"
    prereg.write_text(
        f"## Entry\nthe plan: sha256 {hashlib.sha256(cells.read_bytes()).hexdigest()}\n"
    )
    return cells, prereg


def run_test_split(cells, prereg, deps):
    lines = []
    argv = [
        "run",
        "--split",
        "test",
        "--dry",
        "--cells",
        str(cells),
        "--preregistration",
        str(prereg),
    ]
    return sweep.main(argv, deps, lines.append), lines


def test_guard_lets_a_committed_plan_whose_sha_is_in_the_entry_through(
    test_plan, tmp_path
):
    cells, prereg = test_plan
    deps = FakeDeps(tmp_path)
    code, lines = run_test_split(cells, prereg, deps)
    assert code == 0 and "capacity 344" in lines[0] and "CACHE_CAPACITY=344" in lines[1]


def test_guard_refuses_a_plan_that_is_not_committed_or_differs_from_head(
    test_plan, tmp_path, capsys
):
    cells, prereg = test_plan
    deps = FakeDeps(tmp_path)
    deps.git_tracked = False
    code, lines = run_test_split(cells, prereg, deps)
    assert code == 2 and lines == []
    assert "not committed" in capsys.readouterr().err


def test_guard_refuses_a_sha_that_is_absent_from_the_preregistration(
    test_plan, tmp_path, capsys
):
    cells, prereg = test_plan
    prereg.write_text("## Entry\nno hash here\n")
    code, _ = run_test_split(cells, prereg, FakeDeps(tmp_path))
    assert code == 2 and "is not in preregistration.md" in capsys.readouterr().err


def test_guard_refuses_an_entry_that_no_commit_added(test_plan, tmp_path, capsys):
    cells, prereg = test_plan
    deps = FakeDeps(tmp_path)
    deps.git_time = None
    code, _ = run_test_split(cells, prereg, deps)
    assert code == 2 and "no commit added it" in capsys.readouterr().err


def test_guard_refuses_a_plan_edited_after_its_hash_was_written(
    test_plan, tmp_path, capsys
):
    cells, prereg = test_plan
    cells.write_text(cells.read_text().replace('"baseline"', '"delta-0.05"'))
    code, _ = run_test_split(cells, prereg, FakeDeps(tmp_path))
    assert code == 2 and "is not in preregistration.md" in capsys.readouterr().err


def test_guard_refuses_when_the_plan_file_does_not_exist(tmp_path, capsys):
    code, _ = run_test_split(
        tmp_path / "none.json", tmp_path / "p.md", FakeDeps(tmp_path)
    )
    assert code == 2


def test_guard_does_not_apply_to_validation(tmp_path):
    cells_file = tmp_path / "cells.json"
    cells_file.write_text(json.dumps([C1]))
    deps = FakeDeps(tmp_path)
    deps.git_tracked = False
    lines = []
    assert (
        sweep.main(["run", "--dry", "--cells", str(cells_file)], deps, lines.append)
        == 0
    )


# =================================================================================================
# The sampler
# =================================================================================================
def test_the_sampler_writes_one_line_at_start_and_one_at_stop_and_never_overwrites(
    tmp_path,
):
    clock = [T0]
    path = tmp_path / "pressure.jsonl"
    sampler = sweep.Sampler(path, lambda: 1, lambda: clock[0], interval=3600)
    sampler.start()
    sampler.stop()
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["level"] for r in rows] == [1, 1]
    assert rows[0]["t"] == "2026-12-01T08:00:00+00:00"
    with pytest.raises(FileExistsError):
        sweep.Sampler(path, lambda: 1, lambda: clock[0]).start()


def test_the_sampler_writes_null_for_an_unread_level(tmp_path):
    path = tmp_path / "pressure.jsonl"
    sampler = sweep.Sampler(path, lambda: None, lambda: T0, interval=3600)
    sampler.start()
    sampler.stop()
    assert {json.loads(line)["level"] for line in path.read_text().splitlines()} == {
        None
    }


def test_the_sampler_and_the_manifest_agree_on_what_a_sample_is(tmp_path):
    import run_manifest as rm

    path = tmp_path / "pressure.jsonl"
    sampler = sweep.Sampler(path, lambda: 1, lambda: T0, interval=3600)
    sampler.start()
    sampler.stop()
    assert [s["level"] for s in rm.read_pressure(path)] == [1, 1]


def test_the_cells_the_tests_use_are_not_edited_by_a_run():
    before = copy.deepcopy(CELLS)
    sweep.env_for(C4, "validation", "R", 346, {})
    assert before == CELLS
