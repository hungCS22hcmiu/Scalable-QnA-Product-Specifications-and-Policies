"""The v2 twin of test_scope_contract's real-corpus docmeta test (plan Phase 17 of
docs/work/2026-11-15-corpus-v2). The path is given, so the test never depends on DATASET_VERSION."""

from pathlib import Path

from rag import docmeta

V2 = Path(__file__).resolve().parents[2] / "data" / "v2"


def test_build_on_the_v2_corpus_gives_every_document_a_category():
    rows = docmeta.build(corpus_dir=V2)
    assert len(rows) == 302
    assert all(r["category"] for r in rows)
    products = [r for r in rows if r["kind"] == "product"]
    assert len(products) == 277
    assert all(isinstance(r["bound_words"], list) for r in products)
