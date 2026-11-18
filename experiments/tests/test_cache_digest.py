"""Item 6.0, done condition 8, Python side: the cache digest changes when any one thing in the cache changes.

A fake client holds keys of the five types the gateway writes (hash, string, set, sorted set, list). No Redis, no
gateway. The digest must (a) not depend on the order keys or fields come back in, (b) change when one field of a
hash, one member of a set, one SCORE of a sorted set, one string or one list item changes, (c) ignore keys outside
the five prefixes, and (d) refuse a key type it cannot read instead of skipping it.
"""

import fnmatch
import json

import cache_digest
import pytest


class FakeClient:
    """Keys by name -> (type, value). Mirrors the calls cache_digest makes; raises on any write."""

    def __init__(self, data, shuffle=False):
        self.data = dict(data)
        self.reverse = shuffle

    def scan_iter(self, match="*", count=None):
        names = sorted(self.data, reverse=self.reverse)
        for name in names:
            if fnmatch.fnmatchcase(name, match):
                yield name.encode()  # real redis-py returns bytes without decode_responses

    def type(self, key):
        return self.data[key.decode()][0].encode()

    def get(self, key):
        return self.data[key.decode()][1]

    def hgetall(self, key):
        items = list(self.data[key.decode()][1].items())
        if self.reverse:
            items.reverse()
        return {f.encode(): v for f, v in items}

    def smembers(self, key):
        members = list(self.data[key.decode()][1])
        if self.reverse:
            members.reverse()
        return {m.encode() for m in members}

    def zrange(self, key, start, stop, withscores=False):
        assert (start, stop, withscores) == (0, -1, True)
        pairs = sorted(self.data[key.decode()][1].items(), key=lambda p: (p[1], p[0]))
        return [(m.encode(), s) for m, s in pairs]

    def lrange(self, key, start, stop):
        assert (start, stop) == (0, -1)
        return [x.encode() for x in self.data[key.decode()][1]]

    def __getattr__(self, name):
        if name in {"set", "hset", "delete", "unlink", "flushdb", "flushall", "zadd", "sadd", "rpush"}:
            raise AssertionError(f"the digest must never write: {name}")
        raise AttributeError(name)


def cache(**overrides):
    data = {
        "t1:aaa": ("hash", {"answer": "steel body", "entry_id": "e1", "hit_count": "0"}),
        "t1:bbb": ("hash", {"answer": "two year warranty", "entry_id": "e2", "hit_count": "3"}),
        "t2:e1": ("hash", {"namespace": "product-kettle-01", "hit_count": "0", "t1_key": "t1:aaa"}),
        "lru:entries": ("zset", {"e1": 100.0, "e2": 250.5}),
        "lru:t1keys:e1": ("set", ["t1:aaa", "t1:ccc"]),
        "dep:product-kettle-01#chunk-0": ("set", ["e1", "e2"]),
        "entry:e1": ("hash", {"t1_key": "t1:aaa", "sources": "product-kettle-01#chunk-0"}),
        "entry:version": ("string", b"7"),
        "lru:order": ("list", ["e1", "e2", "e3"]),
        "corpus::product-kettle-01#chunk-0": ("hash", {"text": "outside the five prefixes"}),
        "idx:cache": ("string", b"not a cache key"),
    }
    data.update(overrides)
    return data


def sha(data, **kw):
    return cache_digest.digest(FakeClient(data, **kw))["sha256"]


def test_equal_states_give_equal_hashes_in_any_order():
    assert sha(cache()) == sha(cache(), shuffle=True)
    # The same state built with the fields in another insertion order.
    reordered = cache(**{"t1:aaa": ("hash", {"hit_count": "0", "entry_id": "e1", "answer": "steel body"})})
    assert sha(reordered) == sha(cache())


def test_counts_per_prefix():
    counts = cache_digest.digest(FakeClient(cache()))["counts"]
    assert counts == {"t1:": 2, "t2:": 1, "lru:": 3, "dep:": 1, "entry:": 2}


@pytest.mark.parametrize(
    "what, change",
    [
        ("one field of a hash", {"t1:aaa": ("hash", {"answer": "steel body", "entry_id": "e1", "hit_count": "1"})}),
        ("one field name of a hash", {"t1:aaa": ("hash", {"answer": "steel body", "entry_id": "e1", "hits": "0"})}),
        ("one member of a set", {"dep:product-kettle-01#chunk-0": ("set", ["e1", "e9"])}),
        ("one score of a sorted set", {"lru:entries": ("zset", {"e1": 100.0, "e2": 250.6})}),
        ("one string", {"entry:version": ("string", b"8")}),
        ("one list item", {"lru:order": ("list", ["e1", "e2", "e4"])}),
        ("the order of a list", {"lru:order": ("list", ["e2", "e1", "e3"])}),
    ],
)
def test_one_change_changes_the_hash(what, change):
    assert sha(cache(**change)) != sha(cache()), f"changing {what} did not change the digest"


def test_a_new_and_a_missing_key_change_the_hash():
    base = sha(cache())
    assert sha(cache(**{"t1:new": ("string", b"x")})) != base
    without = cache()
    del without["t2:e1"]
    assert sha(without) != base


def test_the_same_value_under_another_key_or_type_is_not_equal():
    # key, type and value are all hashed: a rename or a type change is a change.
    a = cache(**{"entry:v": ("string", b"7")})
    b = cache(**{"entry:w": ("string", b"7")})
    c = cache(**{"entry:v": ("list", ["7"])})
    assert len({sha(a), sha(b), sha(c)}) == 3


def test_framing_keeps_neighbouring_values_apart():
    # Without length prefixes "ab"+"c" and "a"+"bc" would hash alike.
    x = cache(**{"entry:v": ("list", ["ab", "c"])})
    y = cache(**{"entry:v": ("list", ["a", "bc"])})
    assert sha(x) != sha(y)


def test_keys_outside_the_five_prefixes_are_ignored():
    base = sha(cache())
    assert sha(cache(**{"corpus::product-kettle-01#chunk-0": ("hash", {"text": "changed"})})) == base
    assert sha(cache(**{"idx:cache": ("string", b"changed"), "other:key": ("string", b"y")})) == base


def test_an_empty_cache_has_a_stable_digest_and_zero_counts():
    d = cache_digest.digest(FakeClient({}))
    assert d["counts"] == {p: 0 for p in cache_digest.PREFIXES}
    assert d["sha256"] == cache_digest.digest(FakeClient({}))["sha256"]


def test_an_unknown_key_type_is_an_error_not_a_skip():
    with pytest.raises(cache_digest.UnknownKeyType, match="t1:weird"):
        cache_digest.digest(FakeClient(cache(**{"t1:weird": ("stream", None)})))


def test_the_cli_refuses_an_existing_file(tmp_path, capsys):
    out = tmp_path / "digest.json"
    out.write_text("{}")
    assert cache_digest.main(["--out", str(out)]) == 2
    assert "already exists" in capsys.readouterr().err
    assert out.read_text() == "{}", "an existing digest file was touched"


def test_the_cli_writes_the_three_keys(tmp_path, monkeypatch, capsys):
    import redis

    monkeypatch.setattr(redis, "from_url", lambda url: FakeClient(cache()))
    out = tmp_path / "sub" / "digest.json"
    assert cache_digest.main(["--out", str(out)]) == 0
    written = json.loads(out.read_text())
    assert set(written) == {"sha256", "counts", "written_at"}
    assert written["sha256"] == sha(cache())
    # A second run under the same name is refused: the digest is a record.
    assert cache_digest.main(["--out", str(out)]) == 2
