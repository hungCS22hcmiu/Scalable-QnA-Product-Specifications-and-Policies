"""Done condition 9 of docs/work/2026-11-14-sweep-preregistration/design.md: is the gate-on run the arm-off run
in every setting but the gate? Read-only; it writes nothing.

    python3 compare_manifests.py OFF/manifest.yaml GATE/manifest.yaml

Compared (must be equal): `arms` without `support_gate`, `envelope` without its process IDs (`server_pid`,
`runner_pid`), `redis.redis_version`, `corpus`, `workload`, `cache`, `retrieval`, `generator` and
`records.count`. Allowed to differ: `run_id`, the times (`written_at`, `redis.rdb_last_save_time`), the gateway
SHA and `dirty`, the process IDs, and the results (`records.by_cache`). The script lists every leaf field that
differs, and says whether each is compared or allowed. Exit 0 when every compared field is equal and nothing
else differs; 1 otherwise.

It needs PyYAML (installed in the user site), so it is run without `-I`: its inputs are this repository's
own manifests, read with `yaml.safe_load`.
"""

import re
import sys

import yaml

PID = re.compile(r"\b(server_pid|runner_pid)=\d+")
ALLOWED = {
    "run_id",
    "written_at",
    "gateway.git_sha",
    "gateway.dirty",
    "redis.rdb_last_save_time",
    "records.by_cache.MISS",
    "records.by_cache.TIER1_HIT",
    "records.by_cache.TIER2_HIT",
    "arms.support_gate",
}


def load(path):
    with open(path) as f:
        return yaml.safe_load(f)


def leaves(node, prefix=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from leaves(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, node


def compared(m):
    """The parts of a manifest that must be equal, by name."""
    envelope = PID.sub(r"\1=<id>", m["envelope"])
    return {
        "arms without support_gate": {
            k: v for k, v in m["arms"].items() if k != "support_gate"
        },
        "envelope without process IDs": envelope,
        "redis.redis_version": m["redis"]["redis_version"],
        "corpus": m["corpus"],
        "workload": m["workload"],
        "cache": m["cache"],
        "retrieval": m["retrieval"],
        "generator": m["generator"],
        "records.count": m["records"]["count"],
    }


def main(off_path, gate_path):
    off, gate = load(off_path), load(gate_path)
    ok = True
    a, b = compared(off), compared(gate)
    print(f"arm off : {off['run_id']}  arms {off['arms']}")
    print(f"gate on : {gate['run_id']}  arms {gate['arms']}")
    print("\ncompared fields (must be equal):")
    for name in a:
        same = a[name] == b[name]
        ok &= same
        print(f"  {'equal' if same else 'DIFFERENT':9} {name}")
        if not same:
            print(f"      arm off: {a[name]}\n      gate on: {b[name]}")
    print(
        "\nsupport_gate (the one arm that must differ): "
        f"{off['arms'].get('support_gate')!r} -> {gate['arms'].get('support_gate')!r}"
    )
    if off["arms"].get("support_gate") == gate["arms"].get("support_gate"):
        ok = False
        print(
            "  the two runs have the same support_gate: this is not a comparison of the gate"
        )
    flat_off, flat_gate = dict(leaves(off)), dict(leaves(gate))
    print(
        "\nevery leaf field that differs (allowed: run_id, times, gateway SHA and dirty, process IDs, records.by_cache):"
    )
    for key in sorted(set(flat_off) | set(flat_gate)):
        if flat_off.get(key) == flat_gate.get(key):
            continue
        va, vb = flat_off.get(key), flat_gate.get(key)
        if key == "envelope" and PID.sub(r"\1=<id>", str(va)) == PID.sub(r"\1=<id>", str(vb)):
            print(f"  allowed   {key}: only the process IDs differ")
            continue
        allowed = key in ALLOWED
        ok &= allowed
        print(f"  {'allowed' if allowed else 'NOT ALLOWED':9} {key}: {va!r} -> {vb!r}")
    print(
        "\nresult:",
        "every compared field is equal and only allowed fields differ"
        if ok
        else "DIFFERENCES FOUND",
    )
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: compare_manifests.py OFF/manifest.yaml GATE/manifest.yaml")
    sys.exit(main(sys.argv[1], sys.argv[2]))
