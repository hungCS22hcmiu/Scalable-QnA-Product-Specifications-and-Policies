"""Item 6.0: one hash over the gateway's cache and dependency keys.

    make cache-digest OUT=<file>

Prints and writes `{"sha256", "counts", "written_at"}`. The hash covers every key under the five prefixes the
gateway writes, `t1:`, `t2:`, `lru:`, `dep:` and `entry:` (the same five `cache_reset.py` deletes), and nothing
else. It reads each key by its Redis type (hash, string, set, sorted set with its scores, list), sorts, and hashes
key, type and value. So it changes when any one field, member, score, string or list item changes: a `hit_count`
bump, an LRU `touch`, a new Tier-1 key, a dependency registration.

It exists for the static-cache arm (ADR-034, item 6.5). That arm must not change the cache it reads, or the M15
join (`provenance_join.py`) would compare two runs on two different caches and print a rate. Run it before and
after a write-disabled run: the two hashes must be equal. It never writes to Redis.

A key of a type the digest does not know (a stream, say) is an error that names the key. Skipping it would let a
changed key read as equal, which is the failure this script exists to catch.

`--out FILE` refuses a file that already exists: a digest taken is a record, and a second one under the same name
would hide that something ran in between.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

PREFIXES = ("t1:", "t2:", "lru:", "dep:", "entry:")
BATCH = 1000


class UnknownKeyType(RuntimeError):
    """A key under one of the five prefixes has a Redis type the digest cannot read."""


def _b(x) -> bytes:
    """Bytes of a key, field or value, whether the client decodes responses or not."""
    if isinstance(x, bytes):
        return x
    if isinstance(x, str):
        return x.encode("utf-8")
    return repr(x).encode("utf-8")


def _frame(h, label: bytes, data: bytes) -> None:
    """Feed one labelled, length-prefixed item. The lengths make the hash unambiguous: no concatenation of
    two shorter items can read as one longer one."""
    h.update(label + b":" + str(len(data)).encode() + b":" + data + b"\n")


def _read(client, key, ktype: str):
    """The canonical value of one key: a list of byte items, in an order that does not depend on Redis."""
    if ktype == "string":
        return [_b(client.get(key))]
    if ktype == "hash":
        items = client.hgetall(key)
        return [x for f, v in sorted((_b(f), _b(v)) for f, v in items.items()) for x in (f, v)]
    if ktype == "set":
        return sorted(_b(m) for m in client.smembers(key))
    if ktype == "zset":
        pairs = client.zrange(key, 0, -1, withscores=True)
        # The score goes in as its repr, so 1.0 and 1.5 differ and so do two scores that print alike at low precision.
        return [x for m, s in sorted((_b(m), float(s)) for m, s in pairs) for x in (m, repr(s).encode())]
    if ktype == "list":
        return [_b(x) for x in client.lrange(key, 0, -1)]  # order is part of a list's value
    raise UnknownKeyType(f"key {key!r} has type {ktype!r}, which the digest does not read")


def digest(client) -> dict:
    """The hash of every key under the five prefixes, and how many keys each prefix has.

    Returns {"sha256": <hex>, "counts": {prefix: n}}. `client` needs scan_iter, type, get, hgetall, smembers,
    zrange(withscores=True) and lrange: redis.Redis has them, and the tests pass a fake.
    """
    counts = {p: 0 for p in PREFIXES}
    keys: list[tuple[bytes, object]] = []
    for prefix in PREFIXES:
        for key in client.scan_iter(match=f"{prefix}*", count=BATCH):
            keys.append((_b(key), key))
            counts[prefix] += 1
    h = hashlib.sha256()
    for kb, key in sorted(keys, key=lambda k: k[0]):
        ktype = _b(client.type(key)).decode()
        _frame(h, b"key", kb)
        _frame(h, b"type", ktype.encode())
        for item in _read(client, key, ktype):
            _frame(h, b"item", item)
    return {"sha256": h.hexdigest(), "counts": counts}


def main(argv: list[str] | None = None) -> int:
    import redis

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True, help="the file to write; it must not exist")
    parser.add_argument(
        "--redis-url", default=os.environ.get("REDIS_URL", "redis://localhost:6379")
    )
    args = parser.parse_args(argv)

    if os.path.exists(args.out):
        print(f"cache-digest FAILED: {args.out} already exists; a digest is a record and is never overwritten", file=sys.stderr)
        return 2
    client = redis.from_url(args.redis_url)
    try:
        result = digest(client)
    except UnknownKeyType as e:
        print(f"cache-digest FAILED: {e}", file=sys.stderr)
        return 1
    except redis.RedisError as e:
        print(f"cache-digest FAILED: redis: {e!r}", file=sys.stderr)
        return 1
    result["written_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    # "x" refuses an existing file atomically, so two writers cannot both pass the check above.
    with open(args.out, "x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
