"""The demo's admin service: edit one source chunk, see the purge, restore it exactly.

    python -m rag.admin                 serve on 127.0.0.1:8091 (ADMIN_ADDR); `make dev` starts it
    python -m rag.admin check [--strict]  print the corpus status; --strict exits 1 if not pristine

Demo runs only. It refuses to start when RUN_ID is set, because a measured run must never share
its corpus with a tool that can change it. The gateway forwards /admin/api/* to this process when
ADMIN_URL is set (gateway/cmd/gateway/admin_route.go).

Every edit goes through rag.edit.apply, the project's one safe edit path (embed, write, advance
the epoch, POST /invalidate, in that order). Two rules keep the frozen corpus recoverable:

    1. The ORIGINAL text and vector bytes of a chunk are saved to DEMO_EDITS_FILE before the first
       edit of that chunk, and the file is written (temp file, fsync, rename) before anything else.
    2. Restore writes the SAVED vector bytes back. Embedding the old text again is not
       byte-identical and would break the freeze's stored_vector_digest.

"Pristine" means the digests computed from Redis equal the freeze's chunk_digest and
stored_vector_digest. The construction is the corpus gate's (experiments/scripts/corpus_gate.py):
sha256 over the sorted lines "{chunk_id}  {sha256hex(x)}", x being the chunk text (UTF-8) or its
raw vector bytes, over every corpus:* hash.
"""

import argparse
import base64
import hashlib
import json
import os
import sys
import tempfile
import threading
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import redis

from rag import config, edit, epoch, store

DEFAULT_ADDR = "127.0.0.1:8091"
DEFAULT_GATEWAY = "http://127.0.0.1:8080"
MAX_BODY = 256 * 1024
MAX_TEXT = 20_000

Ops = tuple[edit.Write, edit.Advance, edit.Post, edit.Embed]


class AdminError(Exception):
    """A request or set-up problem. `status` is the HTTP status the service answers with."""

    def __init__(self, message: str, status: int = HTTPStatus.BAD_REQUEST):
        super().__init__(message)
        self.status = int(status)


def _line_digest(rows: list[tuple[str, bytes]]) -> str:
    lines = [f"{cid}  {hashlib.sha256(x).hexdigest()}" for cid, x in sorted(rows)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def corpus_digests(client: Any, key_prefix: str | None = None) -> tuple[str, str, int]:
    """(chunk_digest, stored_vector_digest, chunk count) over every corpus hash in Redis."""
    prefix = key_prefix if key_prefix is not None else config.CORPUS_KEY_PREFIX
    texts: list[tuple[str, bytes]] = []
    vectors: list[tuple[str, bytes]] = []
    for key in client.scan_iter(match=f"{prefix}*"):
        chunk_id, text, vector = client.hmget(key, ["chunk_id", "text", "vector"])
        cid = chunk_id.decode() if isinstance(chunk_id, bytes) else (chunk_id or "")
        raw_text = text if isinstance(text, bytes) else (text or "").encode()
        texts.append((cid, raw_text))
        vectors.append((cid, vector or b""))
    return _line_digest(texts), _line_digest(vectors), len(texts)


def _required_path(name: str) -> Path:
    value = os.environ.get(name, "")
    if not value.strip():
        raise AdminError(
            f"{name} is not set (the Makefile exports it)", HTTPStatus.INTERNAL_SERVER_ERROR
        )
    return Path(value)


class EditsFile:
    """The saved originals: {chunk_id: {text, vector_b64, change_type}}, written atomically."""

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> dict[str, dict]:
        try:
            data = json.loads(self.path.read_text())
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            raise AdminError(
                f"{self.path}: cannot be read ({e})", HTTPStatus.INTERNAL_SERVER_ERROR
            ) from e
        if not isinstance(data, dict):
            raise AdminError(
                f"{self.path}: expected a JSON object", HTTPStatus.INTERNAL_SERVER_ERROR
            )
        return data

    def save(self, data: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            raise


class Admin:
    """The logic. Every outside thing is injected: tests need no Redis, Ollama or gateway."""

    def __init__(
        self,
        *,
        client: Any,
        edits_file: Path,
        freeze_file: Path,
        gateway_url: str = DEFAULT_GATEWAY,
        ops: Callable[[], Ops] | None = None,
        dataset_version: str | None = None,
    ):
        self.client = client
        self.edits = EditsFile(edits_file)
        self.freeze_file = freeze_file
        self.gateway_url = gateway_url
        self._ops = ops or (lambda: edit._real_ops(gateway_url))
        self.dataset_version = dataset_version or config.DATASET_VERSION
        self.lock = threading.Lock()  # one edit or restore at a time, process-wide

    # -- status -------------------------------------------------------------------------------

    def _freeze(self) -> dict:
        try:
            freeze = json.loads(self.freeze_file.read_text())
            return {
                "dataset_version": freeze["dataset_version"],
                "chunk_digest": freeze["chunk_digest"],
                "stored_vector_digest": freeze["stored_vector_digest"],
            }
        except (OSError, ValueError, KeyError) as e:
            raise AdminError(
                f"{self.freeze_file}: no usable freeze ({e!r})", HTTPStatus.INTERNAL_SERVER_ERROR
            ) from e

    def status(self) -> dict:
        freeze = self._freeze()
        if freeze["dataset_version"] != self.dataset_version:
            raise AdminError(
                f"the freeze is for {freeze['dataset_version']}, "
                f"this process serves {self.dataset_version}",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            )
        chunk_digest, vector_digest, count = corpus_digests(self.client)
        return {
            "pristine": chunk_digest == freeze["chunk_digest"]
            and vector_digest == freeze["stored_vector_digest"],
            "edited": sorted(self.edits.load()),
            "epoch": epoch.read(),
            "dataset_version": self.dataset_version,
            "chunk_count": count,
        }

    # -- edit and restore ---------------------------------------------------------------------

    def _current(self, chunk_id: str) -> tuple[str, bytes]:
        raw_text, vector = self.client.hmget(edit.corpus_key(chunk_id), ["text", "vector"])
        if raw_text is None or vector is None:
            raise AdminError(f"chunk {chunk_id} is not in the corpus", HTTPStatus.NOT_FOUND)
        return edit._text(raw_text), vector

    def edit(self, chunk_id: str, text: str, change_type: str) -> dict:
        if not isinstance(chunk_id, str) or not chunk_id:
            raise AdminError("chunk_id is required")
        if not isinstance(text, str) or not text.strip():
            raise AdminError("text must be a non-empty string")
        if len(text) > MAX_TEXT:
            raise AdminError(f"text is longer than {MAX_TEXT} characters")
        if change_type not in edit.CHANGE_TYPES:
            raise AdminError(f"change_type must be one of {list(edit.CHANGE_TYPES)}")
        with self.lock:
            before, vector = self._current(chunk_id)
            saved = self.edits.load()
            newly_saved = chunk_id not in saved
            if newly_saved:
                # The original goes to disk BEFORE anything can change it.
                saved[chunk_id] = {
                    "text": before,
                    "vector_b64": base64.b64encode(vector).decode(),
                    "change_type": change_type,
                }
                self.edits.save(saved)
            else:
                saved[chunk_id]["change_type"] = change_type
                self.edits.save(saved)
            write, advance, post, embed = self._ops()
            ev = edit.Edit(
                edit_id=f"demo-{chunk_id}",
                doc_id=chunk_id.split("#", 1)[0],
                chunk_id=chunk_id,
                change_type=change_type,
                before=before,
                after=text,
            )
            try:
                applied = edit.apply(ev, write=write, advance=advance, post=post, embed=embed)
            except BaseException:
                # Nothing was written (the embed failed, say): do not leave a phantom entry that
                # would make the corpus look edited.
                if newly_saved:
                    try:
                        now_text, now_vector = self._current(chunk_id)
                        if now_text == before and now_vector == vector:
                            saved.pop(chunk_id, None)
                            self.edits.save(saved)
                    except Exception:  # noqa: BLE001 - keep the original error
                        pass
                raise
            purged = applied.reply.get("purged", [])
            return {
                "purged": len(purged),
                "purged_ids": list(purged),
                "epoch": applied.epoch,
                "chunk_id": chunk_id,
            }

    def _restore_one(self, saved: dict[str, dict], chunk_id: str, ops: Ops) -> dict:
        entry = saved[chunk_id]
        try:
            text = entry["text"]
            vector = base64.b64decode(entry["vector_b64"], validate=True)
        except (KeyError, ValueError) as e:
            raise AdminError(
                f"saved original of {chunk_id} is unreadable ({e!r})",
                HTTPStatus.INTERNAL_SERVER_ERROR,
            ) from e
        write, advance, post, _embed = ops
        reply = edit.restore(
            chunk_id,
            text,
            vector,
            entry.get("change_type", "substantive"),
            write=write,
            advance=advance,
            post=post,
        )
        return {"chunk_id": chunk_id, "purged": len(reply.get("purged", [])), "epoch": epoch.read()}

    def restore(self, chunk_id: str) -> dict:
        with self.lock:
            saved = self.edits.load()
            if chunk_id not in saved:
                raise AdminError(
                    f"chunk {chunk_id} has no saved original (it is not edited)",
                    HTTPStatus.NOT_FOUND,
                )
            result = self._restore_one(saved, chunk_id, self._ops())
            del saved[chunk_id]
            self.edits.save(saved)
            return result

    def restore_all(self) -> dict:
        with self.lock:
            saved = self.edits.load()
            ops = self._ops()
            restored, errors = [], []
            for chunk_id in sorted(saved):
                try:
                    restored.append(self._restore_one(saved, chunk_id, ops))
                except (
                    edit.EditError,
                    AdminError,
                    epoch.EpochError,
                    redis.RedisError,
                    httpx.HTTPError,
                ) as e:
                    errors.append({"chunk_id": chunk_id, "error": str(e)})
                    continue
                del saved[chunk_id]
                self.edits.save(saved)
            if errors:
                raise AdminError(
                    json.dumps({"restored": restored, "errors": errors}), HTTPStatus.BAD_GATEWAY
                )
            return {
                "restored": restored,
                "purged": sum(r["purged"] for r in restored),
                "epoch": epoch.read(),
            }


# -- HTTP ---------------------------------------------------------------------------------------

ERRORS = (edit.EditError, epoch.EpochError, redis.RedisError, httpx.HTTPError)


def make_handler(admin: Admin) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "rag-admin"

        def log_message(self, fmt: str, *args: Any) -> None:  # one quiet line per request
            sys.stderr.write(f"admin: {self.address_string()} {fmt % args}\n")

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise AdminError("bad Content-Length") from None
            if length > MAX_BODY:
                raise AdminError("body too large", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except ValueError:
                raise AdminError("body is not JSON") from None
            if not isinstance(body, dict):
                raise AdminError("body must be a JSON object")
            return body

        def _route(self, method: str) -> None:
            path = urlparse(self.path).path.rstrip("/")
            try:
                if method == "GET" and path == "/admin/api/status":
                    self._send(200, admin.status())
                elif method == "POST" and path == "/admin/api/edit":
                    b = self._body()
                    self._send(
                        200, admin.edit(b.get("chunk_id"), b.get("text"), b.get("change_type"))
                    )
                elif method == "POST" and path == "/admin/api/restore":
                    self._send(200, admin.restore(self._body().get("chunk_id") or ""))
                elif method == "POST" and path == "/admin/api/restore-all":
                    self._send(200, admin.restore_all())
                else:
                    known = path in (
                        "/admin/api/status",
                        "/admin/api/edit",
                        "/admin/api/restore",
                        "/admin/api/restore-all",
                    )
                    self._send(
                        405 if known else 404,
                        {"error": "method_not_allowed" if known else "not_found"},
                    )
            except AdminError as e:
                try:
                    detail = json.loads(str(e))
                    body = detail if isinstance(detail, dict) else {"error": str(e)}
                except ValueError:
                    body = {"error": str(e)}
                self._send(e.status, body)
            except ERRORS as e:
                self._send(502, {"error": str(e) or type(e).__name__})
            except Exception as e:  # noqa: BLE001 - a request must never crash the service
                self._send(500, {"error": f"{type(e).__name__}: {e}"})

        def do_GET(self) -> None:  # noqa: N802
            self._route("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._route("POST")

    return Handler


def refuse_if_measured() -> None:
    if os.environ.get("RUN_ID"):
        raise AdminError(
            "RUN_ID is set: a measured run never starts the admin service", HTTPStatus.CONFLICT
        )


def build_admin() -> Admin:
    return Admin(
        client=store.get_redis_client(),
        edits_file=_required_path("DEMO_EDITS_FILE"),
        freeze_file=_required_path("FREEZE_FILE"),
        gateway_url=os.environ.get("ADMIN_GATEWAY_URL", DEFAULT_GATEWAY),
    )


def make_server(admin: Admin, addr: str = DEFAULT_ADDR) -> ThreadingHTTPServer:
    refuse_if_measured()
    host, _, port = addr.rpartition(":")
    return ThreadingHTTPServer((host or "127.0.0.1", int(port)), make_handler(admin))


def check(strict: bool, admin: Admin | None = None) -> int:
    try:
        admin = admin or build_admin()
        status = admin.status()
    except (AdminError, redis.RedisError, OSError) as e:
        print(f"demo-edits: cannot read the corpus status: {e}", file=sys.stderr)
        return 1
    print(
        f"demo-edits: pristine={str(status['pristine']).lower()} edited={len(status['edited'])} "
        f"epoch={status['epoch']} dataset={status['dataset_version']}"
    )
    if status["edited"]:
        print("demo-edits: saved demo edits: " + ", ".join(status["edited"]))
    if strict and (not status["pristine"] or status["edited"]):
        print(_check_advice(status["pristine"], len(status["edited"])), file=sys.stderr)
        return 1
    return 0


def _check_advice(pristine: bool, saved: int) -> str:
    """What to do, for the three ways the strict check fails. They need different actions, and the
    one message they used to share ("the corpus is modified") was wrong for the third."""
    if not pristine and saved:
        return (
            f"demo-edits: the corpus is modified by {saved} demo edit(s). Restore them "
            '(admin page, "Restore all", with make dev running) before a measured run.'
        )
    if not pristine:
        return (
            "demo-edits: the corpus differs from the frozen corpus, but no demo edit is saved, so "
            '"Restore all" cannot fix it. With make dev stopped, rebuild it: make ingest, then '
            "make cache-reset and make corpus-index-check."
        )
    return (
        f"demo-edits: the corpus matches the frozen corpus, but {saved} saved demo edit(s) remain "
        f"in {os.environ.get('DEMO_EDITS_FILE', 'the demo edits file')} (for example after make "
        "ingest rebuilt the corpus). They are stale: the corpus is already pristine, so delete "
        "that file and run this check again."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m rag.admin", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print the corpus status")
    c.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 unless the corpus is pristine and no edit is saved",
    )
    args = parser.parse_args(argv)
    if args.cmd == "check":
        return check(args.strict)
    try:
        refuse_if_measured()
        server = make_server(build_admin(), os.environ.get("ADMIN_ADDR", DEFAULT_ADDR))
    except AdminError as e:
        print(f"admin: {e}", file=sys.stderr)
        return 1
    print(f"admin: listening on {server.server_address[0]}:{server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
