"""Item 6.0b, plan step 7.0: `judge_references` builds v2's two sets and reuses v1's references.

The failure this guards raises no error: a v1 reference reused for a v2 query whose question or gold
documents changed would be judged against the wrong answer (design 3.8, mode 5). So a reference is
reused only on an equal qa_id, question, product_id and gold documents, and then it is copied byte
for byte, and the writer is not called for it. Everything else is written as before.

No Ollama, no Redis, no network: the corpus is the small one of test_judge_references and the writer
is a fake function.
"""

import hashlib
import json

import judge_references as jr
import pytest
from test_judge_references import (
    CHUNKS,
    build_inputs,
    fake_answer,
    query,
    sha,
    three_queries,
)


def pinned():
    """The reference writer block a set made by the pinned writer holds in its `version.json`."""
    return jr.pinned_writer_block()


def inputs_with_writer(queries, writer=None):
    """`build_inputs`, whose versions block also names the reference writer, as the real one does."""
    inputs = build_inputs(queries)
    inputs["versions"] = lambda: {
        "generator": {"model": "m"},
        "retrieval": {"top_k": 5},
        "reference_writer": writer or pinned(),
    }
    return inputs


def v1_set(tmp_path, queries=None, text="The v1 answer.", name="v1", writer=None):
    """A finished reference set, as `judge-references` leaves it."""
    out = tmp_path / name
    jr.build(
        "validation",
        out,
        answer=fake_answer(text),
        **inputs_with_writer(queries or three_queries(), writer),
    )
    return out


def rows_of(folder):
    return [json.loads(x) for x in (folder / "index.jsonl").read_text().splitlines()]


def v2_build(tmp_path, queries, reuse_from, calls=None, text="A new answer.", **kw):
    out = tmp_path / "v2"
    result = jr.build(
        "validation",
        out,
        answer=fake_answer(text, calls=calls),
        reuse_from=reuse_from,
        **{**inputs_with_writer(queries), **kw},
    )
    return out, result


# =================================================================================================
# A matching pair is copied, and the writer is not called for it
# =================================================================================================
def test_a_matching_pair_is_copied_byte_for_byte_and_the_writer_is_not_called(tmp_path):
    old = v1_set(tmp_path)
    calls = []

    out, result = v2_build(tmp_path, three_queries(), old, calls)

    assert calls == []  # not one call to the writer
    assert (out / "index.jsonl").read_bytes() == (old / "index.jsonl").read_bytes()
    for row in rows_of(out):
        name = f"{row['reference_sha256']}.txt"
        assert (out / "answers" / name).read_bytes() == (
            old / "answers" / name
        ).read_bytes()
    assert result["reused"] == 3 and result["references"] == 3


def test_the_copied_row_is_the_other_sets_own_line_not_a_new_serialisation(tmp_path):
    """Byte for byte means the line as it sits in v1's index.jsonl, spacing and key order included."""
    old = tmp_path / "v1"
    (old / "answers").mkdir(parents=True)
    q = query("q-1", "A", ("product-mug",))
    row = {
        "reference_sha256": sha("The v1 answer."),
        "qa_id": "q-1",
        "question": q["question"],
        "product_id": "product-mug",
        "stratum": "A",
        "answerable": True,
        "gold_doc_ids": ["product-mug"],
        "chunk_ids": CHUNKS["product-mug"],
    }
    line = json.dumps(row) + "\n"  # default spacing and key order, unlike the builder's
    assert line != json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
    (old / "index.jsonl").write_text(line)
    (old / "version.json").write_text(json.dumps({"reference_writer": pinned()}))
    (old / "answers" / f"{sha('The v1 answer.')}.txt").write_bytes(b"The v1 answer.")

    out, _ = v2_build(tmp_path, [q], old)

    assert (out / "index.jsonl").read_bytes() == line.encode()


def test_version_json_records_the_reused_count_and_the_other_sets_index_hash(tmp_path):
    old = v1_set(tmp_path)

    out, _ = v2_build(tmp_path, three_queries(), old)

    version = json.loads((out / "version.json").read_text())
    assert version["reused"] == 3
    assert (
        version["reuse_from_index_sha256"]
        == hashlib.sha256((old / "index.jsonl").read_bytes()).hexdigest()
    )
    assert version["references"] == 3 and version["split"] == "validation"


# =================================================================================================
# A pair that changed is written new
# =================================================================================================
def changed_queries():
    same, question, gold, product = (
        query("q-1", "A", ("product-mug",)),
        query("q-2", "B-within", ("policy-return-new",), answerable=False),
        query("q-3", "A", ("product-mug",)),
        query("q-4", "A", ("product-lamp",), product_id="product-lamp"),
    )
    return same, question, gold, product


def test_a_pair_whose_question_gold_or_product_changed_is_written_new(tmp_path):
    old = v1_set(tmp_path, list(changed_queries()))
    same, question, gold, product = changed_queries()
    question["question"] = "A reworded question?"  # the question changed
    gold["doc_ids"] = ["product-mug", "policy-return-new"]  # the gold documents changed
    gold["stratum"] = "D"  # and with two documents it is a D query
    product["product_id"] = "product-mug"  # the product changed
    calls = []

    out, result = v2_build(
        tmp_path, [same, question, gold, product], old, calls, text="A new answer."
    )

    assert [c[0] for c in calls] == [
        "A reworded question?",
        gold["question"],
        product["question"],
    ]  # q-1 alone is copied
    assert result["reused"] == 1 and result["references"] == 4
    rows = {r["qa_id"]: r for r in rows_of(out)}
    assert rows["q-1"]["reference_sha256"] == sha("The v1 answer.")
    for qa_id in ("q-2", "q-3", "q-4"):
        assert rows[qa_id]["reference_sha256"] == sha("A new answer.")
    assert rows["q-3"]["gold_doc_ids"] == ["product-mug", "policy-return-new"]
    assert rows["q-3"]["chunk_ids"] == jr.gold_chunk_ids(
        ["product-mug", "policy-return-new"], CHUNKS
    )
    # q-1's line is v1's own, and the changed rows are not.
    old_lines = {
        json.loads(x)["qa_id"]: x
        for x in (old / "index.jsonl").read_text().splitlines(keepends=True)
    }
    new_lines = (out / "index.jsonl").read_text().splitlines(keepends=True)
    assert new_lines[0] == old_lines["q-1"]
    assert all(new_lines[i] != old_lines[f"q-{i + 1}"] for i in (1, 2, 3))
    assert {p.name for p in (out / "answers").iterdir()} == {
        f"{sha('The v1 answer.')}.txt",
        f"{sha('A new answer.')}.txt",
    }


def test_the_same_question_under_another_qa_id_is_not_reused(tmp_path):
    old = v1_set(tmp_path)
    moved = three_queries()
    moved[0]["qa_id"] = "q-renamed"
    calls = []

    _, result = v2_build(tmp_path, moved, old, calls)

    assert len(calls) == 1 and result["reused"] == 2


def test_a_set_without_reuse_from_is_what_it_always_was(tmp_path):
    out = v1_set(tmp_path)
    version = json.loads((out / "version.json").read_text())
    assert "reused" not in version and "reuse_from_index_sha256" not in version
    result = jr.build(
        "validation",
        tmp_path / "again",
        answer=fake_answer(),
        **build_inputs(three_queries()),
    )
    assert "reused" not in result


# =================================================================================================
# The set to reuse from is checked, and the new set is still written whole
# =================================================================================================
def test_a_missing_set_to_reuse_from_refuses_and_leaves_nothing(tmp_path):
    with pytest.raises(jr.ReferenceRefused, match="no reference set to reuse from"):
        v2_build(tmp_path, three_queries(), tmp_path / "nowhere")
    assert not (tmp_path / "v2").exists()
    assert not (tmp_path / "v2.partial").exists()


def test_an_answer_file_that_does_not_hash_to_its_row_refuses(tmp_path):
    old = v1_set(tmp_path)
    (old / "answers" / f"{sha('The v1 answer.')}.txt").write_bytes(b"Edited.")

    with pytest.raises(jr.ReferenceRefused, match="does not hash to"):
        v2_build(tmp_path, three_queries(), old)
    assert not (tmp_path / "v2").exists()  # `out` exists only for a finished set


def test_a_qa_id_twice_in_the_set_to_reuse_from_refuses(tmp_path):
    old = v1_set(tmp_path)
    index = old / "index.jsonl"
    first = index.read_text().splitlines(keepends=True)[0]
    index.write_text(index.read_text() + first)

    with pytest.raises(jr.ReferenceRefused, match="appears twice"):
        v2_build(tmp_path, three_queries(), old)


def test_the_new_set_is_written_through_partial_and_never_over_an_old_one(tmp_path):
    old = v1_set(tmp_path)
    out, _ = v2_build(tmp_path, three_queries(), old)
    assert out.exists() and not (tmp_path / "v2.partial").exists()
    with pytest.raises(jr.ReferenceRefused, match="never overwritten"):
        v2_build(tmp_path, three_queries(), old)


def test_a_pressure_stop_while_reusing_leaves_no_finished_set(tmp_path):
    old = v1_set(tmp_path)
    with pytest.raises(jr.ReferenceRefused, match="memory pressure is critical"):
        v2_build(tmp_path, three_queries(), old, pressure=lambda: 4)
    assert not (tmp_path / "v2").exists()


# =================================================================================================
# The writer of the set to reuse from must be the pinned one (plan 13.3)
# =================================================================================================
def other_writer(**change):
    return {**pinned(), **change}


@pytest.mark.parametrize(
    "change",
    [
        {"digest": "0" * 64},
        {"model": "another:4b"},
        {"prompt_sha256": "1" * 64},
        {"options": {"num_ctx": 8192, "temperature": 0.7, "seed": 1}},
    ],
)
def test_a_set_made_by_another_writer_is_refused_and_leaves_nothing(tmp_path, change):
    old = v1_set(tmp_path, writer=other_writer(**change))
    calls = []
    with pytest.raises(jr.ReferenceRefused, match="not the pinned writer"):
        v2_build(tmp_path, three_queries(), old, calls)
    assert calls == []
    assert not (tmp_path / "v2").exists() and not (tmp_path / "v2.partial").exists()


def test_a_set_with_no_writer_block_or_no_version_json_is_refused(tmp_path):
    old = v1_set(tmp_path)
    version = json.loads((old / "version.json").read_text())
    del version["reference_writer"]
    (old / "version.json").write_text(json.dumps(version))
    with pytest.raises(jr.ReferenceRefused, match="not the pinned writer"):
        v2_build(tmp_path, three_queries(), old)
    (old / "version.json").unlink()
    with pytest.raises(jr.ReferenceRefused, match="writer of the set to reuse from is unknown"):
        v2_build(tmp_path, three_queries(), old)
    assert not (tmp_path / "v2.partial").exists()


def test_the_pinned_block_is_what_the_writer_file_holds(tmp_path):
    block = pinned()
    assert set(block) == set(jr.WRITER_FIELDS)
    assert block == {k: jr.load_writer()[k] for k in jr.WRITER_FIELDS}
    path = tmp_path / "writer.json"
    path.write_text(json.dumps({**jr.load_writer(), "digest": "2" * 64, "extra": 1}))
    assert jr.pinned_writer_block(path) == {**block, "digest": "2" * 64}


def test_v1s_real_reference_set_is_made_by_the_pinned_writer():
    folder = jr.REFERENCES_DIR / "validation"
    if not (folder / "version.json").is_file():
        pytest.skip("experiments/references is gitignored and not on this machine")
    rows, digest = jr.load_reuse_set(folder)  # raises if its writer is not the pinned one
    assert rows and len(digest) == 64


# =================================================================================================
# --split test is v2's
# =================================================================================================
@pytest.fixture
def built(monkeypatch):
    calls = []

    def fake_build(split, out, **kw):
        calls.append((split, out, kw))
        return {}

    monkeypatch.setattr(jr, "build", fake_build)
    return calls


def test_split_test_is_refused_for_v1(built, capsys):
    with pytest.raises(SystemExit) as stop:
        jr.main(["--dataset", "v1", "build", "--split", "test"])
    assert stop.value.code == 2 and built == []
    assert "v1 builds the validation split only" in capsys.readouterr().err
    # The default dataset is v1 too.
    with pytest.raises(SystemExit):
        jr.main(["build", "--split", "test"])
    assert built == []


def test_split_validation_is_still_accepted_for_v1(built):
    assert jr.main(["--dataset", "v1", "build", "--split", "validation"]) == 0
    split, out, kw = built[0]
    assert (split, out) == ("validation", jr.REFERENCES_DIR / "validation")
    assert kw == {"dataset": "v1"}  # the call is the one v1 always made


def test_split_test_is_accepted_for_v2_into_v2s_own_folder(built):
    assert jr.main(["--dataset", "v2", "build", "--split", "test"]) == 0
    split, out, kw = built[0]
    assert (split, out) == ("test", jr.REFERENCES_DIR / "v2" / "test")
    assert kw == {"dataset": "v2"}


def test_reuse_from_reaches_build_and_the_makefile_passes_it(built, tmp_path):
    folder = tmp_path / "validation"
    assert (
        jr.main(
            [
                "--dataset",
                "v2",
                "build",
                "--split",
                "validation",
                "--reuse-from",
                str(folder),
            ]
        )
        == 0
    )
    assert built[0][2] == {"dataset": "v2", "reuse_from": folder}
    import subprocess

    out = subprocess.run(
        ["make", "-n", "judge-references", "DATASET_VERSION=v2", "SPLIT=validation"]
        + ["REUSE_FROM=experiments/references/validation"],
        capture_output=True,
        text=True,
        check=True,
        cwd=jr.ROOT,
    ).stdout
    assert (
        '--dataset v2 build --split "validation" '
        '--reuse-from "experiments/references/validation"' in out
    )
    plain = subprocess.run(
        ["make", "-n", "judge-references", "SPLIT=validation"],
        capture_output=True,
        text=True,
        check=True,
        cwd=jr.ROOT,
    ).stdout
    assert "--reuse-from" not in plain
