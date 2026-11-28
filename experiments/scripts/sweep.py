"""Item 6.2: the configuration sweep driver (docs/work/2026-11-18-config-sweep/design.md).

    make sweep [SPLIT=validation|test] [CELLS=<file>] [DRY=1] [LIMIT=n]
    make sweep-status [SPLIT=] [CELLS=] [IDS=1]

`run` takes the cells of a cell file and runs each as a fixed chain of the existing Makefile targets:
`cache-reset`, the gateway with the cell's environment, `replay`, one SIGINT to the gateway, `run-manifest`
with the run's pressure samples, `ollama stop`, `judge`, `point-metrics`. It keeps no state file: on every
start it reads each cell's state from `experiments/results/`, matching a run to a cell by what its manifest
says, not by its name. The gateway's run must be green (pressure 1 at every 15-second sample, the samples
covering the run). The judge's readings are recorded by `judge.py` and stop it at 4 (design.md D1).

It never removes, renames or rewrites anything under `experiments/results/`. The only file it creates there
is each run's `pressure.jsonl`, in the folder the gateway made.

Exit codes: 0 done; 1 a rule or a step stopped the sweep (the message says which); 2 the command was refused
before it started (a cell file that exists, a test split whose plan is not committed); 3 the pressure was not
1 within 30 minutes of waiting.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import signal
import subprocess
import sys
import threading
import urllib.request
from collections.abc import Callable
from pathlib import Path

import point_metrics as pm
import run_manifest as rm
import yaml

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "experiments" / "results"
DEFAULT_EVIDENCE = ROOT / "docs" / "work" / "2026-11-18-config-sweep" / "evidence"
PREREGISTRATION = ROOT / "docs" / "preregistration.md"
DATASET = "v2"
SPLITS = ("validation", "test")
GATEWAY_PORT = 8080
RAG_PORT = 50051

# Entry 10: the grid, and the cells of configurations 3, 3', 4 (arms) over it.
TAUS = (0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98)
CONFIGS = ("1", "2", "3", "3p", "4")
ARMS_OF_4 = (("off", "off"), ("on", "off"), ("on", "on"))  # (support_gate, mixed_lane)
LANE_SIGMA_HI = {
    "off": "0.20",
    "on": "0.60",
}  # the closed band, and the MIXED band of Entry 12
CELL_KEYS = ("cell", "config", "support_gate", "mixed_lane", "tau")

# Every variable the gateway reads (design.md section 3, "The environment of a cell"). The driver removes
# each one from the environment it starts from, then sets the ones the cell needs.
GATEWAY_VARS = (
    "CONFIG_ID",
    "RUN_ID",
    "REUSE_TAU",
    "REUSE_TAU_HIGH",
    "REUSE_TAU_P",
    "REUSE_THETA",
    "CACHE_CAPACITY",
    "CACHE_WRITES",
    "SUPPORT_GATE",
    "LANE_SIGMA",
    "LANE_SIGMA_HI",
    "SCOPE_ARM",
    "MUTATION",
    "DATASET_EPOCH_FILE",
    "RESULTS_DIR",
)

WAIT_GREEN_S = 30 * 60
WAIT_GREEN_POLL_S = 15
STATS_WAIT_S = 180
STATS_POLL_S = 2
STOP_WAIT_S = 120
SAMPLE_EVERY_S = 15.0

# The states of a run (design.md section 3, "The state of a cell").
ABANDONED = "abandoned"
NOT_GREEN = "not green"
NOT_ADMISSIBLE = "not admissible"
TO_JUDGE = "to judge"
JUDGE_STOPPED = "judge stopped"
NOT_REPORTABLE = "not reportable"
DONE = "done"


class SweepStop(RuntimeError):
    """The sweep stops here. `code` is the exit code (1 a failure, 2 refused, 3 pressure)."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


# =================================================================================================
# The cells
# =================================================================================================
def cell_id(config: str, gate: str, mixed: str, tau: float | None) -> str:
    return config if tau is None else f"{config}-{gate}-{mixed}-{tau:.2f}"


def build_cells() -> list[dict]:
    """Entry 10's 52 cells on one split, in run order: configurations 1 and 2 once, then 3, 3' and the three
    arms of 4, each over the ten values of tau. `mutation` is off for every one (the driver sets it)."""
    cells = [
        {
            "cell": cell_id(c, "off", "off", None),
            "config": c,
            "support_gate": "off",
            "mixed_lane": "off",
            "tau": None,
        }
        for c in ("1", "2")
    ]
    rows = [("3", "off", "off"), ("3p", "off", "off")] + [
        ("4", g, m) for g, m in ARMS_OF_4
    ]
    for config, gate, mixed in rows:
        for tau in TAUS:
            cells.append(
                {
                    "cell": cell_id(config, gate, mixed, tau),
                    "config": config,
                    "support_gate": gate,
                    "mixed_lane": mixed,
                    "tau": tau,
                }
            )
    return cells


def write_cells(out: Path) -> list[dict]:
    """Write Entry 10's cells to `out`, one object a line. Refuses an existing file."""
    out = Path(out)
    if out.exists():
        raise SweepStop(f"{out} exists; the cell file is written once", 2)
    cells = build_cells()
    out.parent.mkdir(parents=True, exist_ok=True)
    text = "[\n" + ",\n".join(json.dumps(c) for c in cells) + "\n]\n"
    with open(out, "x") as f:
        f.write(text)
    return cells


def load_cells(path: Path) -> list[dict]:
    """The cells of a cell file. Every cell must carry the five keys and name a configuration, and a cell
    id may not repeat. Extra keys (the test plan's roles) are kept."""
    try:
        cells = json.loads(Path(path).read_text())
    except OSError as e:
        raise SweepStop(f"cannot read {path}: {e.strerror}", 2) from None
    except ValueError:
        raise SweepStop(f"{path} is not JSON", 2) from None
    if not isinstance(cells, list) or not cells:
        raise SweepStop(f"{path} is not a list of cells", 2)
    seen = set()
    for c in cells:
        missing = [k for k in CELL_KEYS if not isinstance(c, dict) or k not in c]
        if missing:
            raise SweepStop(f"a cell in {path} lacks {missing}", 2)
        if c["config"] not in CONFIGS:
            raise SweepStop(
                f"cell {c['cell']}: configuration {c['config']!r} is not one of {CONFIGS}",
                2,
            )
        if c["cell"] in seen:
            raise SweepStop(f"cell {c['cell']} appears twice in {path}", 2)
        seen.add(c["cell"])
    return cells


def capacity_for(split: str, freeze: Path | None = None) -> int:
    """`run_files.<split>.cache_capacity` of `data/v2-freeze.json`: 346 on validation, 344 on test."""
    path = Path(freeze) if freeze else ROOT / "data" / f"{DATASET}-freeze.json"
    if split not in SPLITS:
        raise SweepStop(f"the split {split!r} is not one of {SPLITS}", 2)
    try:
        return int(json.loads(path.read_text())["run_files"][split]["cache_capacity"])
    except (OSError, ValueError, KeyError) as e:
        raise SweepStop(
            f"cannot read the capacity of {split} from {path}: {type(e).__name__}", 2
        ) from None


def env_for(
    cell: dict, split: str, run_id: str, capacity: int, base_env: dict[str, str]
) -> dict[str, str]:
    """The environment of a cell's gateway: `base_env` without any variable the gateway reads, then the cell's.

    A variable left in the shell (`LANE_SIGMA`, `REUSE_THETA`, `CACHE_WRITES=off`, `RESULTS_DIR`) would run a
    cell with other settings under its name, so every one of `GATEWAY_VARS` is removed first. `REUSE_TAU` is
    not set for configurations 1 and 2."""
    if split not in SPLITS:
        raise SweepStop(f"the split {split!r} is not one of {SPLITS}", 2)
    env = {k: v for k, v in base_env.items() if k not in GATEWAY_VARS}
    env.update(
        {
            "RUN_ID": run_id,
            "DATASET_VERSION": DATASET,
            "CONFIG_ID": cell["config"],
            "CACHE_CAPACITY": str(capacity),
            "SUPPORT_GATE": cell["support_gate"],
            "LANE_SIGMA_HI": LANE_SIGMA_HI[cell["mixed_lane"]],
            "MUTATION": "off",
            "SCOPE_ARM": "off",
        }
    )
    if cell["tau"] is not None:
        env["REUSE_TAU"] = f"{cell['tau']:.2f}"
    return env


def run_id_for(cell: dict, split: str, now: datetime.datetime) -> str:
    """`<UTC %Y-%m-%dT%H-%M-%S>_cfg<config>_sweep-<cell>`, or `_test-<cell>` on test. Never ends in -explore."""
    stamp = now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")
    tag = "sweep" if split == "validation" else "test"
    return f"{stamp}_cfg{cell['config']}_{tag}-{cell['cell']}"


def _name_suffix(cell: dict, split: str) -> str:
    return f"_cfg{cell['config']}_{'sweep' if split == 'validation' else 'test'}-{cell['cell']}"


# =================================================================================================
# The state of a cell, read from experiments/results/
# =================================================================================================
def _load_manifest(run_dir: Path) -> dict | None:
    """The manifest as a dict; None when the folder has none; `{"_unreadable": True}` when it cannot be read."""
    path = Path(run_dir) / "manifest.yaml"
    if not path.is_file():
        return None
    try:
        doc = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError):
        return {"_unreadable": True}
    return doc if isinstance(doc, dict) else {"_unreadable": True}


def _same_tau(a, b) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) < 1e-9


def manifest_matches(cell: dict, split: str, manifest: dict) -> bool:
    """Whether a manifest is this cell's: the split's workload file; `config_label` equal to the cell's; its
    gate and MIXED arms; scope arm and mutation off; cache writes on (off for configuration 1, which never
    writes); and the tau it ran with (any tau for configurations 1 and 2)."""
    arms = manifest.get("arms")
    if not isinstance(arms, dict):
        return False
    workload = (manifest.get("workload") or {}).get("file")
    if workload != f"data/workload-{DATASET}-{split}.json":
        return False
    if pm.config_label(arms) != cell["config"]:
        return False
    if (
        arms.get("support_gate") != cell["support_gate"]
        or arms.get("mixed_lane") != cell["mixed_lane"]
    ):
        return False
    if arms.get("scope_arm") != "off" or arms.get("mutation") != "off":
        return False
    if arms.get("cache_writes") != ("off" if cell["config"] == "1" else "on"):
        return False
    if cell["config"] in ("1", "2"):
        return True
    return _same_tau((manifest.get("cache") or {}).get("tau_run"), cell["tau"])


def runs_of(cell: dict, split: str, results_dir: Path) -> list[Path]:
    """The run folders of a cell, oldest first. A run belongs by its manifest. A folder with no readable
    manifest belongs to the cell its RUN_ID names, only so that the status can list it. A run whose RUN_ID
    ends in -explore never belongs to a cell."""
    found = []
    results_dir = Path(results_dir)
    if not results_dir.is_dir():
        return found
    for d in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        if d.name.endswith("-explore"):
            continue
        manifest = _load_manifest(d)
        if manifest is None or manifest.get("_unreadable"):
            if d.name.endswith(_name_suffix(cell, split)):
                found.append(d)
        elif manifest_matches(cell, split, manifest):
            found.append(d)
    return found


def state_of(run_dir: Path) -> str:
    """One of the seven states of design.md section 3 (the table "The state of a cell")."""
    run_dir = Path(run_dir)
    manifest = _load_manifest(run_dir)
    if manifest is None:
        return ABANDONED
    if manifest.get("_unreadable"):
        return NOT_ADMISSIBLE
    verdict = manifest.get("admissibility") or {}
    if verdict.get("green") is False:
        return NOT_GREEN
    if verdict.get("admissible") is not True or verdict.get("green") is not True:
        return NOT_ADMISSIBLE
    capacity = (manifest.get("cache") or {}).get("capacity")
    frozen = (manifest.get("workload") or {}).get("frozen_cache_capacity")
    if not capacity or capacity != frozen:
        return NOT_ADMISSIBLE
    if (run_dir / "judge.partial").exists():
        return JUDGE_STOPPED
    if not (run_dir / "judge").exists():
        return TO_JUDGE
    try:
        summary = json.loads((run_dir / "judge" / "summary.json").read_text())
    except (OSError, ValueError):
        return NOT_REPORTABLE
    if (summary.get("verdicts") or {}).get("UNPARSED") != 0 or summary.get(
        "rates_reportable"
    ) is not True:
        return NOT_REPORTABLE
    return DONE


def done_ids(cells: list[dict], split: str, results_dir: Path) -> list[str]:
    """The RUN_IDs of the done runs, in cell order, for `make select-point RUNS=...`."""
    ids = []
    for c in cells:
        ids += [r.name for r in runs_of(c, split, results_dir) if state_of(r) == DONE]
    return ids


def _hits(manifest: dict) -> int:
    by = (manifest.get("records") or {}).get("by_cache") or {}
    return int(by.get("TIER1_HIT", 0)) + int(by.get("TIER2_HIT", 0))


def _minutes(manifest: dict) -> float | None:
    block = manifest.get("pressure") or {}
    try:
        span = rm.parse_time(block["last_at"]) - rm.parse_time(block["first_at"])
    except (KeyError, ValueError, TypeError):
        return None
    return round(span.total_seconds() / 60, 1)


def status(
    cells: list[dict], split: str, results_dir: Path, git: Deps
) -> tuple[list[dict], list[str]]:
    """The status table and its problems. Exit 0 only when `problems` is empty: every cell has exactly one done
    run, every done run has `gateway.dirty` false, and `gateway/` and `rag/src/` are the same at every
    `gateway.git_sha` the done runs name (`git diff --quiet <first sha> <sha> -- gateway rag/src`)."""
    rows, problems, shas = [], [], []
    for c in cells:
        runs = runs_of(c, split, results_dir)
        states = [(r, state_of(r)) for r in runs]
        done = [r for r, s in states if s == DONE]
        shown, shown_state = (
            (done[0], DONE) if done else (states[-1] if states else (None, "none"))
        )
        manifest = (_load_manifest(shown) or {}) if shown else {}
        rows.append(
            {
                "cell": c["cell"],
                "run_id": shown.name if shown else "-",
                "state": shown_state,
                "attempts": len(runs),
                "hits": _hits(manifest) if manifest else None,
                "minutes": _minutes(manifest) if manifest else None,
            }
        )
        if len(done) != 1:
            problems.append(f"cell {c['cell']}: {len(done)} done runs, not exactly one")
            continue
        gateway = manifest.get("gateway") or {}
        if gateway.get("dirty") is not False:
            problems.append(
                f"cell {c['cell']}: {shown.name} has gateway.dirty {gateway.get('dirty')!r}"
            )
        shas.append((shown.name, gateway.get("git_sha")))
    if shas:
        first = shas[0][1]
        for name, sha in shas:
            if sha != first and not git.git_diff_quiet(
                first, sha, ("gateway", "rag/src")
            ):
                problems.append(
                    f"gateway/ or rag/src/ differ between {first[:10]} and {sha[:10]} ({name})"
                )
    return rows, problems


def format_status(rows: list[dict]) -> list[str]:
    head = f"{'cell':<18}{'run_id':<58}{'state':<16}{'tries':>6}{'hits':>7}{'min':>8}"
    out = [head]
    for r in rows:
        hits = "-" if r["hits"] is None else r["hits"]
        mins = "-" if r["minutes"] is None else r["minutes"]
        out.append(
            f"{r['cell']:<18}{r['run_id']:<58}{r['state']:<16}{r['attempts']:>6}{hits!s:>7}{mins!s:>8}"
        )
    return out


# =================================================================================================
# What the driver does to the machine (injected, so the tests use fakes)
# =================================================================================================
class Sampler:
    """One `{"t", "level"}` line every `interval` seconds into `path`, from a thread. It samples once when it
    starts and once when it stops, so the first and the last sample bracket the run."""

    def __init__(
        self,
        path: Path,
        read_level: Callable[[], int | None],
        now: Callable[[], datetime.datetime],
        interval: float = SAMPLE_EVERY_S,
    ):
        self.path, self.read_level, self.now, self.interval = (
            Path(path),
            read_level,
            now,
            interval,
        )
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._file = None

    def sample_once(self) -> None:
        level = self.read_level()
        line = {
            "t": self.now().astimezone(datetime.timezone.utc).isoformat(),
            "level": level,
        }
        self._file.write(json.dumps(line) + "\n")
        self._file.flush()

    def start(self) -> None:
        # the run's folder exists (the gateway made it); the file must not
        self._file = open(self.path, "x")  # noqa: SIM115
        self.sample_once()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self.sample_once()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join()
        self.sample_once()
        self._file.close()


class Gateway:
    """A started gateway: its own process group, so one SIGINT reaches make, go run, the gateway and rag.server."""

    def __init__(self, proc: subprocess.Popen):
        self.proc = proc

    def poll(self) -> int | None:
        return self.proc.poll()

    def sigint(self) -> None:
        try:
            os.killpg(self.proc.pid, signal.SIGINT)
        except ProcessLookupError:
            pass

    def wait(self, timeout: float) -> int | None:
        try:
            return self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None


class Deps:
    """The real machine. `run_cell` and the rest take any object with these methods."""

    def now(self) -> datetime.datetime:
        return datetime.datetime.now(datetime.timezone.utc)

    def sleep(self, seconds: float) -> None:
        import time

        time.sleep(seconds)

    def pressure(self) -> int | None:
        try:
            out = subprocess.run(
                ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                capture_output=True,
                text=True,
                timeout=5,
                check=True,
            )
            return int(out.stdout.strip())
        except (OSError, subprocess.SubprocessError, ValueError):
            return None

    def port_busy(self, port: int) -> bool:
        out = subprocess.run(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"],
            capture_output=True,
            text=True,
            check=False,
        )
        return bool(out.stdout.strip())

    def stats_ok(self) -> bool:
        try:
            with urllib.request.urlopen(
                f"http://localhost:{GATEWAY_PORT}/stats", timeout=2
            ) as r:
                return r.status == 200
        except (OSError, ValueError):
            return False

    def run(
        self,
        argv: list[str],
        env: dict,
        log_path: Path,
        stdout_path: Path | None = None,
    ) -> int:
        """Run a command in the repository root; its output goes to `log_path` (and stdout to `stdout_path`)."""
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(log_path, "ab") as lf:
                lf.write(f"$ {' '.join(argv)}\n".encode())
                lf.flush()
                if stdout_path is not None:
                    with open(stdout_path, "wb") as of:
                        return subprocess.run(
                            argv, cwd=ROOT, env=env, stdout=of, stderr=lf, check=False
                        ).returncode
                return subprocess.run(
                    argv,
                    cwd=ROOT,
                    env=env,
                    stdout=lf,
                    stderr=subprocess.STDOUT,
                    check=False,
                ).returncode
        except OSError:
            return 127

    def start_gateway(self, env: dict, log_path: Path) -> Gateway:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "ab") as lf:
            proc = subprocess.Popen(
                ["make", "dev"],
                cwd=ROOT,
                env=env,
                stdout=lf,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        return Gateway(proc)

    def make_sampler(self, path: Path) -> Sampler:
        return Sampler(path, self.pressure, self.now)

    def git_diff_quiet(self, a: str, b: str, paths: tuple[str, ...]) -> bool:
        return (
            subprocess.run(
                ["git", "-C", str(ROOT), "diff", "--quiet", a, b, "--", *paths],
                check=False,
            ).returncode
            == 0
        )

    def git_tracked_clean(self, path: Path) -> bool:
        """The file is tracked and equals HEAD (no staged or unstaged edit)."""
        rel = str(Path(path).resolve().relative_to(ROOT))
        tracked = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
            capture_output=True,
            check=False,
        )
        if tracked.returncode != 0:
            return False
        return (
            subprocess.run(
                ["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", rel],
                check=False,
            ).returncode
            == 0
        )

    def git_added_time(self, needle: str, path: Path) -> str | None:
        """The commit time (ISO 8601) of the earliest commit that changed the number of `needle` in `path`."""
        rel = str(Path(path).resolve().relative_to(ROOT))
        out = subprocess.run(
            [
                "git",
                "-C",
                str(ROOT),
                "log",
                "--reverse",
                "--format=%cI",
                f"-S{needle}",
                "--",
                rel,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        lines = out.stdout.split()
        return lines[0] if lines else None


# =================================================================================================
# One cell
# =================================================================================================
class Ctx:
    """What a run of the driver shares: the split, the folders, the environment, and the log."""

    def __init__(
        self,
        split: str,
        results_dir: Path,
        evidence: Path,
        capacity: int,
        base_env: dict,
        deps: Deps,
        out: Callable[[str], None] = print,
    ):
        self.split, self.results_dir, self.evidence = (
            split,
            Path(results_dir),
            Path(evidence),
        )
        self.capacity, self.base_env, self.deps, self._out = (
            capacity,
            base_env,
            deps,
            out,
        )

    def log(self, message: str) -> None:
        """A line for the screen and for `evidence/sweep.log`: counts and ids only, never a question."""
        stamp = self.deps.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        line = f"{stamp} {message}"
        self._out(line)
        self.evidence.mkdir(parents=True, exist_ok=True)
        with open(self.evidence / "sweep.log", "a") as f:
            f.write(line + "\n")

    def private_log(self, run_id: str) -> Path:
        return self.evidence / "private" / "logs" / f"{run_id}.log"

    def child_env(self) -> dict:
        env = {k: v for k, v in self.base_env.items() if k not in GATEWAY_VARS}
        env["DATASET_VERSION"] = DATASET
        return env


def wait_green(
    deps: Deps, limit_s: float = WAIT_GREEN_S, poll_s: float = WAIT_GREEN_POLL_S
) -> bool:
    """Wait for macOS pressure level 1, at most `limit_s`. True when it is 1."""
    start = deps.now()
    while True:
        if deps.pressure() == 1:
            return True
        if (deps.now() - start).total_seconds() >= limit_s:
            return False
        deps.sleep(poll_s)


def _stop_gateway(ctx: Ctx, gateway, run_id: str) -> bool:
    """One SIGINT, then wait at most 120 s. A second is never sent: it loses records. True when it exited."""
    if gateway.poll() is not None:
        return True
    gateway.sigint()
    if gateway.wait(STOP_WAIT_S) is None and gateway.poll() is None:
        ctx.log(
            f"{run_id}: the gateway did not exit in {STOP_WAIT_S} s after one SIGINT"
        )
        return False
    return True


def run_cell(cell: dict, ctx: Ctx) -> str:
    """Run one cell as far as its manifest, and return the new RUN_ID. Any failure raises `SweepStop`.

    The order is design.md's diagram: wait for pressure 1; the two ports free; `cache-reset`; the gateway with
    the cell's environment; `/stats`; the sampler; `replay`; one SIGINT; the sampler stops; `run-manifest`."""
    deps = ctx.deps
    if not wait_green(deps):
        raise SweepStop(
            f"cell {cell['cell']}: the memory pressure was not 1 within {WAIT_GREEN_S // 60} minutes",
            3,
        )
    busy = [p for p in (GATEWAY_PORT, RAG_PORT) if deps.port_busy(p)]
    if busy:
        raise SweepStop(
            f"cell {cell['cell']}: port(s) {busy} in use (a stale gateway or rag.server); stop it first"
        )
    run_id = run_id_for(cell, ctx.split, deps.now())
    log_path = ctx.private_log(run_id)
    run_dir = ctx.results_dir / run_id
    ctx.log(f"{run_id}: start (cell {cell['cell']}, capacity {ctx.capacity})")
    env = env_for(cell, ctx.split, run_id, ctx.capacity, ctx.base_env)
    child = ctx.child_env()

    if deps.run(["make", "cache-reset"], child, log_path) != 0:
        raise SweepStop(f"{run_id}: make cache-reset failed (see {log_path})")
    gateway = deps.start_gateway(env, log_path)
    sampler = None
    try:
        waited = 0.0
        while True:
            if gateway.poll() is not None:
                raise SweepStop(
                    f"{run_id}: the gateway exited before it answered (see {log_path})"
                )
            if deps.stats_ok():
                break
            if waited >= STATS_WAIT_S:
                raise SweepStop(
                    f"{run_id}: the gateway did not answer /stats in {STATS_WAIT_S} s"
                )
            deps.sleep(STATS_POLL_S)
            waited += STATS_POLL_S
        sampler = deps.make_sampler(run_dir / "pressure.jsonl")
        sampler.start()
        if deps.run(["make", "replay", f"SPLIT={ctx.split}"], child, log_path) != 0:
            raise SweepStop(
                f"{run_id}: make replay failed (see {log_path}); the run is left without a manifest"
            )
    finally:
        exited = _stop_gateway(ctx, gateway, run_id)
        if sampler is not None:
            sampler.stop()
    if not exited:
        raise SweepStop(f"{run_id}: the gateway is still running; stop it by hand")

    argv = [
        "make",
        "run-manifest",
        f"RUN_ID={run_id}",
        f"GATEWAY_LOG={log_path}",
        f"SPLIT={ctx.split}",
        f"PRESSURE={run_dir / 'pressure.jsonl'}",
    ]
    if deps.run(argv, child, log_path) != 0:
        raise SweepStop(f"{run_id}: make run-manifest failed (see {log_path})")
    return run_id


def finish_run(run_dir: Path, ctx: Ctx) -> None:
    """Judge an admissible, green run: unload the generator the manifest names, `make judge`, then the point's
    numbers to `<evidence>/points/<RUN_ID>.json`. Any failure raises `SweepStop`."""
    deps, run_id = ctx.deps, Path(run_dir).name
    log_path, child = ctx.private_log(run_id), ctx.child_env()
    model = ((_load_manifest(run_dir) or {}).get("generator") or {}).get("model")
    if not model:
        raise SweepStop(f"{run_id}: the manifest names no generator to unload")
    ctx.log(f"{run_id}: judge")
    deps.run(
        ["ollama", "stop", model], child, log_path
    )  # a model that is not loaded is not an error
    if deps.run(["make", "judge", f"RUN_ID={run_id}"], child, log_path) != 0:
        raise SweepStop(f"{run_id}: make judge failed (see {log_path})")
    points = ctx.evidence / "points"
    points.mkdir(parents=True, exist_ok=True)
    part, final = points / f"{run_id}.json.part", points / f"{run_id}.json"
    argv = [
        "make",
        "-s",
        "point-metrics",
        f"RUN_ID={run_id}",
        f"WORKLOAD=data/workload-{DATASET}-{ctx.split}.json",
    ]
    if deps.run(argv, child, log_path, stdout_path=part) != 0:
        part.unlink(missing_ok=True)
        raise SweepStop(f"{run_id}: make point-metrics failed (see {log_path})")
    os.replace(part, final)


# =================================================================================================
# The sweep
# =================================================================================================
def run_cell_to_done(cell: dict, ctx: Ctx) -> bool:
    """Bring one cell to done. True when it ran work, False when it was already done. Raises `SweepStop`."""
    ran = False
    consecutive_not_green = 0
    while True:
        states = [(r, state_of(r)) for r in runs_of(cell, ctx.split, ctx.results_dir)]
        done = [r for r, s in states if s == DONE]
        if len(done) > 1:
            raise SweepStop(
                f"cell {cell['cell']}: {len(done)} done runs ({', '.join(r.name for r in done)}); choose none by hand"
            )
        if done:
            return ran
        for r, s in states:
            if s == JUDGE_STOPPED:
                raise SweepStop(
                    f"{r.name}: judge.partial/ exists; move it aside by hand"
                )
            if s == NOT_ADMISSIBLE:
                raise SweepStop(
                    f"{r.name}: the run is not admissible for a reason other than pressure"
                )
            if s == NOT_REPORTABLE:
                raise SweepStop(
                    f"{r.name}: judged, but UNPARSED is above 0 or rates_reportable is false"
                )
            if s == ABANDONED and r.name.endswith(_name_suffix(cell, ctx.split)):
                ctx.log(f"{r.name}: abandoned (no manifest); starting a new run")
        waiting = [r for r, s in states if s == TO_JUDGE]
        if waiting:
            ran = True
            finish_run(waiting[0], ctx)
            continue
        ran = True
        run_id = run_cell(cell, ctx)
        state = state_of(ctx.results_dir / run_id)
        if state == NOT_GREEN:
            consecutive_not_green += 1
            ctx.log(f"{run_id}: not green ({consecutive_not_green} in a row)")
            if consecutive_not_green >= 2:
                raise SweepStop(
                    f"cell {cell['cell']}: two runs in a row were not green; lower the load and resume"
                )
        elif state != TO_JUDGE:
            raise SweepStop(f"{run_id}: the new run is {state!r}")
        else:
            consecutive_not_green = 0


def run_sweep(cells: list[dict], ctx: Ctx, limit: int | None = None) -> int:
    """Every cell in order. Returns the exit code."""
    started = 0
    for cell in cells:
        if limit is not None and started >= limit:
            ctx.log(f"stopping after {limit} cell(s) (LIMIT)")
            break
        try:
            if run_cell_to_done(cell, ctx):
                started += 1
                ctx.log(f"cell {cell['cell']}: done")
        except SweepStop as e:
            ctx.log(f"STOPPED: {e}")
            return e.code
    return 0


def check_test_guard(
    cells_path: Path, prereg: Path, deps: Deps
) -> tuple[str | None, list[str]]:
    """The test split's guard: the cell file is tracked and unchanged from HEAD, its sha256 is in
    `preregistration.md`, and a commit added it there. Returns (the entry's commit time, problems)."""
    problems = []
    cells_path = Path(cells_path)
    if not cells_path.is_file():
        return None, [f"{cells_path} does not exist; run `make test-plan` first"]
    if not deps.git_tracked_clean(cells_path):
        problems.append(f"{cells_path.name} is not committed, or differs from HEAD")
    sha = hashlib.sha256(cells_path.read_bytes()).hexdigest()
    try:
        text = Path(prereg).read_text()
    except OSError:
        text = ""
    if sha not in text:
        problems.append(
            f"the sha256 of {cells_path.name} ({sha}) is not in {Path(prereg).name}"
        )
    when = deps.git_added_time(sha, prereg) if sha in text else None
    if sha in text and when is None:
        problems.append(
            f"{Path(prereg).name} holds the sha256 of {cells_path.name} but no commit added it"
        )
    return when, problems


def default_cells(split: str) -> Path:
    return ROOT / "experiments" / "sweep" / f"cells-{DATASET}-{split}.json"


def dry_run(
    cells: list[dict],
    split: str,
    capacity: int,
    base_env: dict,
    now: datetime.datetime,
    out: Callable[[str], None],
) -> None:
    out(
        f"dry run: {len(cells)} cells on {split}, capacity {capacity}; nothing is started"
    )
    for c in cells:
        run_id = run_id_for(c, split, now)
        env = env_for(c, split, run_id, capacity, base_env)
        shown = " ".join(
            f"{k}={env[k]}" for k in GATEWAY_VARS if k in env and k != "RESULTS_DIR"
        )
        out(f"{c['cell']:<18}{shown}")


# =================================================================================================
# The command
# =================================================================================================
def main(
    argv: list[str] | None = None,
    deps: Deps | None = None,
    out: Callable[[str], None] = print,
) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    r = sub.add_parser("run", help="run the cells of a cell file (loads the models)")
    r.add_argument("--split", choices=SPLITS, default="validation")
    r.add_argument("--cells", type=Path)
    r.add_argument(
        "--dry",
        action="store_true",
        help="print the cells and their environments, start nothing",
    )
    r.add_argument("--limit", type=int, help="run at most this many cells")
    r.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    r.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    r.add_argument("--preregistration", type=Path, default=PREREGISTRATION)

    s = sub.add_parser(
        "status",
        help="one row per cell; exit 0 only when every cell has exactly one done run",
    )
    s.add_argument("--split", choices=SPLITS, default="validation")
    s.add_argument("--cells", type=Path)
    s.add_argument(
        "--ids",
        action="store_true",
        help="print only the done RUN_IDs, space-separated",
    )
    s.add_argument("--results-dir", type=Path, default=RESULTS_DIR)

    w = sub.add_parser(
        "write-cells", help="write the validation cell file (refuses an existing file)"
    )
    w.add_argument("--out", type=Path, required=True)

    args = ap.parse_args(argv)
    deps = deps or Deps()
    try:
        if args.command == "write-cells":
            cells = write_cells(args.out)
            out(f"wrote {len(cells)} cells to {args.out}")
            return 0
        cells = load_cells(args.cells or default_cells(args.split))
        if args.command == "status":
            if args.ids:
                out(" ".join(done_ids(cells, args.split, args.results_dir)))
                rows, problems = status(cells, args.split, args.results_dir, deps)
                return 1 if problems else 0
            rows, problems = status(cells, args.split, args.results_dir, deps)
            for line in format_status(rows):
                out(line)
            for p in problems:
                out(f"PROBLEM  {p}")
            out(
                f"sweep-status: {sum(1 for x in rows if x['state'] == DONE)}/{len(cells)} cells done"
                + ("" if not problems else f", {len(problems)} problem(s)")
            )
            return 1 if problems else 0

        # run
        capacity = capacity_for(args.split)
        if args.split == "test":
            _when, problems = check_test_guard(
                args.cells or default_cells("test"), args.preregistration, deps
            )
            if problems:
                raise SweepStop("the test split is refused: " + "; ".join(problems), 2)
        if args.dry:
            dry_run(cells, args.split, capacity, dict(os.environ), deps.now(), out)
            return 0
        ctx = Ctx(
            args.split,
            args.results_dir,
            args.evidence,
            capacity,
            dict(os.environ),
            deps,
            out,
        )

        def interrupted(signum, frame):
            raise KeyboardInterrupt

        signal.signal(signal.SIGTERM, interrupted)
        try:
            return run_sweep(cells, ctx, args.limit)
        except KeyboardInterrupt:
            ctx.log(
                "interrupted: the gateway was sent one SIGINT; the run is abandoned or not green"
            )
            return 1
    except SweepStop as e:
        print(f"sweep: {e}", file=sys.stderr)
        return e.code
    except rm.ManifestError as e:
        print(f"sweep: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
