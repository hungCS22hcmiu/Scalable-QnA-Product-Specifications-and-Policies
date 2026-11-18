"""Item 6.0, plan step 6.2: the live smoke probe of one configuration (citable: no).

    python3 smoke.py --config 3p --run-id smoke-3p [--gate off|on] [--mixed off|on] [--writes on|off]

Sends 20 validation queries of `v2`, drawn with seed 20261118 (`judge_references.load_split`), and then 5 of them again
word for word, to a gateway on :8080 that was started with `RUN_ID=<run-id>`. Then it reads that run's
`raw/requests.jsonl`, prints the counts by `cache` and the set of `config_id`, `search_scope`, `cache_writes`,
`support_gate` and `mixed_lane`, and exits 1 on a record that contradicts its path:

  - configuration 1: any hit at all;
  - configurations 1 and 2: a TIER2_HIT, or a record that carries a similarity or an embedding time;
  - a label that is not what the design (section 3.3) fixes for the configuration and the arm asked for;
  - `cache_writes` off and a MISS that names an entry.

The queries hold Amazon-PQA text, so this script prints counts and labels only, never a question. Exit codes: 0 clean;
1 a record contradicts its path, a request failed, or a record is missing; 2 the memory pressure reached 4 (red).
"""

import argparse
import json
import random
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "experiments" / "scripts"))

import judge_references as refs

SEED = 20261118
N_QUERIES, N_REPEATS = 20, 5
SCOPE = {
    "1": "none",
    "2": "none",
    "3": "cache",
    "3p": "product",
    "4": "namespace",
    "5": "namespace",
}
HITS = ("TIER1_HIT", "TIER2_HIT")


def pressure() -> int:
    out = subprocess.run(
        ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
        capture_output=True,
        text=True,
        check=False,
    )
    return int(out.stdout.strip() or 0)


def post(url: str, query: dict) -> int:
    body = json.dumps(
        {"question": query["question"], "product_id": query["product_id"]}
    ).encode()
    req = urllib.request.Request(
        url + "/ask",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Thesis-Stratum": query.get("stratum") or "",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            resp.read()
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code


def expected_labels(args) -> dict:
    gate_fixed = args.config in ("1", "2", "3", "3p")
    return {
        "config_id": 3 if args.config == "3p" else int(args.config),
        "search_scope": SCOPE[args.config],
        "cache_writes": "off" if args.config == "1" else args.writes,
        "support_gate": "off" if gate_fixed else args.gate,
        "mixed_lane": "off" if gate_fixed else args.mixed,
        "mutation": "off",
    }


def contradictions(records: list[dict], args) -> list[str]:
    want = expected_labels(args)
    problems = []
    for i, r in enumerate(records, 1):
        for key, value in want.items():
            if r.get(key) != value:
                problems.append(f"record {i}: {key} is {r.get(key)!r}, want {value!r}")
        cache = r.get("cache")
        if args.config == "1" and cache in HITS:
            problems.append(f"record {i}: configuration 1 has a hit ({cache})")
        if args.config in ("1", "2"):
            if cache == "TIER2_HIT":
                problems.append(
                    f"record {i}: configuration {args.config} has a TIER2_HIT"
                )
            for key in ("similarity", "t_embed_ms", "refusal_cause"):
                if r.get(key) is not None:
                    problems.append(
                        f"record {i}: configuration {args.config} has {key} {r.get(key)!r}, want null"
                    )
        if want["cache_writes"] == "off" and cache == "MISS" and r.get("entry_id"):
            problems.append(
                f"record {i}: cache_writes is off and a MISS names entry {r['entry_id']!r}"
            )
    return problems


def read_records(path: Path, n: int, wait: float = 60.0) -> list[dict]:
    """The run's records, polled until `n` are there (the log is written off the request path)."""
    deadline = time.time() + wait
    while True:
        rows = []
        if path.exists():
            rows = [
                json.loads(line)
                for line in path.read_text().splitlines()
                if line.strip()
            ]
        if len(rows) >= n or time.time() > deadline:
            return rows
        time.sleep(0.5)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", required=True, choices=sorted(SCOPE))
    ap.add_argument("--run-id", required=True)
    ap.add_argument(
        "--results-dir",
        default=str(Path(__file__).resolve().parent / "private" / "runs"),
    )
    ap.add_argument("--url", default="http://localhost:8080")
    ap.add_argument(
        "--gate",
        choices=("on", "off"),
        default="off",
        help="configurations 4 and 5 only",
    )
    ap.add_argument(
        "--mixed",
        choices=("on", "off"),
        default="off",
        help="configurations 4 and 5 only",
    )
    ap.add_argument(
        "--writes",
        choices=("on", "off"),
        default="on",
        help="CACHE_WRITES; configuration 1 is always off",
    )
    args = ap.parse_args()

    queries = sorted(refs.load_split("validation", "v2"), key=lambda q: q["qa_id"])
    queries = [q for q in queries if q.get("product_id") and q.get("question")]
    rng = random.Random(SEED)
    sent = rng.sample(queries, N_QUERIES)
    sent += rng.sample(sent, N_REPEATS)  # five of them again, word for word

    for i, query in enumerate(sent, 1):
        level = pressure()
        if level >= 4:
            print(
                f"STOP: memory pressure level {level} (red) before request {i}; the run is void"
            )
            return 2
        status = post(args.url, query)
        if status != 200:
            print(f"FAIL: request {i} got HTTP {status}")
            return 1
    print(
        f"sent {len(sent)} requests ({N_QUERIES} drawn with seed {SEED}, {N_REPEATS} repeated); pressure now {pressure()}"
    )

    log = Path(args.results_dir) / args.run_id / "raw" / "requests.jsonl"
    records = read_records(log, len(sent))
    print(f"records read: {len(records)} (want {len(sent)})")
    by_cache = Counter(r.get("cache") for r in records)
    print("counts by cache:", dict(sorted(by_cache.items())))
    for key in (
        "config_id",
        "search_scope",
        "cache_writes",
        "support_gate",
        "mixed_lane",
    ):
        print(f"{key}: {sorted({str(r.get(key)) for r in records})}")
    repeats = [r for r in records[N_QUERIES:]]
    print(
        f"the {len(repeats)} exact repeats: {dict(sorted(Counter(r.get('cache') for r in repeats).items()))}"
    )

    problems = contradictions(records, args)
    if len(records) != len(sent):
        problems.append(f"{len(records)} records for {len(sent)} requests")
    for p in problems[:20]:
        print("CONTRADICTION:", p)
    if problems:
        print(f"FAIL: {len(problems)} problem(s)")
        return 1
    print("OK: every record agrees with its path and its labels")
    return 0


if __name__ == "__main__":
    sys.exit(main())
