"""The demo admin service (rag/src/rag/admin.py): digests, save-before-edit, byte-exact restore.

No Redis, no Ollama, no gateway: a dict stands in for Redis and the edit ops are fakes.
"""

import base64
import hashlib
import json
import threading
import urllib.error
import urllib.request

import pytest

from rag import admin, edit

V1 = b"\x01\x02\x03\x04"
V2 = b"\x05\x06\x07\x08"
NEW_VECTOR = b"\xaa\xbb\xcc\xdd"


class FakeRedis:
    def __init__(self, hashes):
        self.hashes = hashes

    def scan_iter(self, match):
        prefix = match.rstrip("*")
        return [k for k in self.hashes if k.startswith(prefix)]

    def hmget(self, key, fields):
        h = self.hashes.get(key)
        return [None if h is None else h.get(f) for f in fields]

    def hset(self, key, mapping):
        self.hashes[key].update(mapping)


def corpus():
    return FakeRedis(
        {
            "corpus::policy-a#chunk-0": {
                "chunk_id": b"policy-a#chunk-0",
                "text": b"Returns in 30 days.",
                "vector": V1,
            },
            "corpus::policy-a#chunk-1": {
                "chunk_id": b"policy-a#chunk-1",
                "text": b"Warranty is 1 year.",
                "vector": V2,
            },
        }
    )


def freeze_for(client, tmp_path, version="v2"):
    chunk, vector, _ = admin.corpus_digests(client)
    path = tmp_path / "freeze.json"
    path.write_text(
        json.dumps(
            {"dataset_version": version, "chunk_digest": chunk, "stored_vector_digest": vector}
        )
    )
    return path


class Ops:
    def __init__(self, client, calls):
        self.client, self.calls, self.posted = client, calls, []

    def __call__(self):
        writer = edit.redis_writer(self.client)

        def write(*a):
            self.calls.append("write")
            return writer(*a)

        def embed(text):
            self.calls.append("embed")
            return NEW_VECTOR

        def advance():
            self.calls.append("advance")
            return 7

        def post(event):
            self.calls.append("post")
            self.posted.append(event)
            return {"purged": ["e1", "e2"]}

        return write, advance, post, embed


@pytest.fixture
def setup(tmp_path):
    client = corpus()
    freeze = freeze_for(client, tmp_path)
    calls: list[str] = []
    ops = Ops(client, calls)
    a = admin.Admin(
        client=client,
        edits_file=tmp_path / "demo-edits" / "originals.json",
        freeze_file=freeze,
        ops=ops,
        dataset_version="v2",
    )
    return a, client, calls, ops, tmp_path


def test_digest_construction_on_a_tiny_corpus():
    client = corpus()
    rows = {
        "policy-a#chunk-0": (b"Returns in 30 days.", V1),
        "policy-a#chunk-1": (b"Warranty is 1 year.", V2),
    }

    def digest(i):
        lines = [f"{c}  {hashlib.sha256(x[i]).hexdigest()}" for c, x in sorted(rows.items())]
        return hashlib.sha256("\n".join(lines).encode()).hexdigest()

    chunk, vector, n = admin.corpus_digests(client)
    assert (chunk, vector, n) == (digest(0), digest(1), 2)


def test_status_pristine_then_edited_then_restored(setup):
    a, client, _, _, _ = setup
    assert a.status()["pristine"] is True
    a.edit("policy-a#chunk-0", "Returns in 14 days.", "substantive")
    s = a.status()
    assert s["pristine"] is False and s["edited"] == ["policy-a#chunk-0"]
    a.restore_all()
    s = a.status()
    assert s["pristine"] is True and s["edited"] == []


def test_original_is_saved_before_apply_is_called(setup, monkeypatch):
    a, client, _, _, _ = setup
    seen = {}

    def spy(ev, **kw):
        saved = json.loads(a.edits.path.read_text())
        seen["saved"] = saved
        seen["stored_text"] = client.hmget("corpus::policy-a#chunk-0", ["text"])[0]
        raise edit.EditError("stop here")

    monkeypatch.setattr(edit, "apply", spy)
    with pytest.raises(edit.EditError):
        a.edit("policy-a#chunk-0", "Returns in 14 days.", "cosmetic")
    entry = seen["saved"]["policy-a#chunk-0"]
    assert entry["text"] == "Returns in 30 days."
    assert base64.b64decode(entry["vector_b64"]) == V1
    assert seen["stored_text"] == b"Returns in 30 days."
    # Nothing was written, so the phantom entry is dropped again.
    assert json.loads(a.edits.path.read_text()) == {}


def test_edit_runs_the_fixed_order_and_reports_the_purge(setup):
    a, _, calls, ops, _ = setup
    out = a.edit("policy-a#chunk-0", "Returns in 14 days.", "substantive")
    assert calls == ["embed", "write", "advance", "post"]
    assert out == {
        "purged": 2,
        "purged_ids": ["e1", "e2"],
        "epoch": 7,
        "chunk_id": "policy-a#chunk-0",
    }
    assert ops.posted[0]["new_text"] == "Returns in 14 days."


def test_restore_passes_the_saved_vector_bytes_and_does_not_embed(setup):
    a, client, calls, ops, _ = setup
    a.edit("policy-a#chunk-0", "Returns in 14 days.", "substantive")
    assert client.hmget("corpus::policy-a#chunk-0", ["vector"])[0] == NEW_VECTOR
    calls.clear()
    a.restore("policy-a#chunk-0")
    assert "embed" not in calls and calls == ["write", "advance", "post"]
    text, vector = client.hmget("corpus::policy-a#chunk-0", ["text", "vector"])
    assert edit._text(text) == "Returns in 30 days." and vector == V1
    assert json.loads(a.edits.path.read_text()) == {}


def test_second_edit_keeps_the_first_original(setup):
    a, _, _, _, _ = setup
    a.edit("policy-a#chunk-0", "one", "substantive")
    a.edit("policy-a#chunk-0", "two", "cosmetic")
    assert json.loads(a.edits.path.read_text())["policy-a#chunk-0"]["text"] == "Returns in 30 days."


def test_bad_requests_are_4xx_errors(setup):
    a, _, _, _, _ = setup
    for args in [
        ("", "x", "substantive"),
        ("policy-a#chunk-0", "  ", "substantive"),
        ("policy-a#chunk-0", "x", "huge"),
    ]:
        with pytest.raises(admin.AdminError) as e:
            a.edit(*args)
        assert e.value.status == 400
    with pytest.raises(admin.AdminError) as e:
        a.edit("nope#chunk-9", "x", "substantive")
    assert e.value.status == 404
    with pytest.raises(admin.AdminError) as e:
        a.restore("policy-a#chunk-0")
    assert e.value.status == 404


def test_refuses_to_start_when_run_id_is_set(setup, monkeypatch):
    a, _, _, _, _ = setup
    monkeypatch.setenv("RUN_ID", "r1")
    with pytest.raises(admin.AdminError):
        admin.make_server(a, "127.0.0.1:0")
    assert admin.main([]) == 1


def test_check_strict(setup, capsys):
    a, _, _, _, _ = setup
    assert admin.check(True, a) == 0
    a.edit("policy-a#chunk-0", "x", "cosmetic")
    assert admin.check(False, a) == 0
    assert admin.check(True, a) == 1
    assert "policy-a#chunk-0" in capsys.readouterr().out


def test_http_json_shapes(setup):
    a, _, _, _, _ = setup
    server = admin.make_server(a, "127.0.0.1:0")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/admin/api"

    def call(path, body=None):
        req = urllib.request.Request(
            base + path,
            data=None if body is None else json.dumps(body).encode(),
            method="GET" if body is None else "POST",
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    try:
        code, s = call("/status")
        assert (
            code == 200
            and s["pristine"] is True
            and s["edited"] == []
            and s["dataset_version"] == "v2"
        )
        code, e = call(
            "/edit",
            {
                "chunk_id": "policy-a#chunk-0",
                "text": "Returns in 14 days.",
                "change_type": "substantive",
            },
        )
        assert code == 200 and e["purged"] == 2 and e["epoch"] == 7
        code, e = call(
            "/edit", {"chunk_id": "policy-a#chunk-0", "text": "", "change_type": "substantive"}
        )
        assert code == 400 and "error" in e
        code, r = call("/restore-all", {})
        assert code == 200 and r["purged"] == 2 and len(r["restored"]) == 1
        code, s = call("/status")
        assert s["pristine"] is True
        assert call("/nothing")[0] == 404
    finally:
        server.shutdown()
        server.server_close()
