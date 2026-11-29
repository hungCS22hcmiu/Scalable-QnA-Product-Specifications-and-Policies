"""Item 7.0: a Tier-1 miss embeds the query once, not once per search.

Silent failure: results stay correct and nothing errors, but every extra search re-embeds the query
(llama-index builds a new QueryBundle with no embedding for each `retrieve(str)`). So this counts
the embedding calls of the REAL retrieve.retrieve on an in-memory index, with a counting fake model:

- given a vector: zero calls; given none: exactly one;
- on two cases that fire the extra searches (A: natural + refill, B: natural + splice + swap),
  each case first asserts those searches really ran.

The server tests show server.py passes the request's vector on (Retrieve and Answer's fallback),
passes nothing for an empty one, and refuses a vector that is not EMBEDDING_DIM long.
Offline: no Redis, no Ollama. (docs/work/2026-11-29-embed-once/design.md section 3)
"""

import math

import grpc
import pytest
from llama_index.core import VectorStoreIndex
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.bridge.pydantic import PrivateAttr
from llama_index.core.schema import NodeRelationship, RelatedNodeInfo, TextNode

from rag import config, epoch, generate, retrieve, server, store
from rag.pb.rag.v1 import rag_pb2

DIM = 768
Q = [1.0] + [0.0] * (DIM - 1)
OWN = "product-own"


def _vec(score: float) -> list[float]:
    """A unit vector whose cosine with Q is `score`."""
    return [score, math.sqrt(1.0 - score * score)] + [0.0] * (DIM - 2)


class CountingEmbedding(BaseEmbedding):
    """Returns Q for every query and counts every embedding call of any kind."""

    _calls: int = PrivateAttr(default=0)

    @property
    def calls(self) -> int:
        return self._calls

    def _get_query_embedding(self, query: str) -> list[float]:
        self._calls += 1
        return list(Q)

    async def _aget_query_embedding(self, query: str) -> list[float]:
        self._calls += 1
        return list(Q)

    def _get_text_embedding(self, text: str) -> list[float]:
        self._calls += 1
        return list(Q)


def _node(doc_id: str, ordinal: int, score: float, kind: str, category: str) -> TextNode:
    return TextNode(
        id_=f"{doc_id}#chunk-{ordinal}",
        text=f"text of {doc_id} {ordinal}",
        embedding=_vec(score),
        metadata={
            "chunk_id": f"{doc_id}#chunk-{ordinal}",
            "doc_id": doc_id,
            "ordinal": ordinal,
            "kind": kind,
            "category": category,
        },
        # Without a SOURCE relationship LlamaIndex overwrites the doc_id metadata with None and
        # every doc_id filter returns nothing.
        relationships={NodeRelationship.SOURCE: RelatedNodeInfo(node_id=doc_id)},
    )


def _case_a_nodes() -> list[TextNode]:
    """Natural top 3 = three other products' chunks, no policy chunk; own chunks rank below."""
    return [
        _node("product-x1", 0, 0.9, "product", "c1"),
        _node("product-x2", 0, 0.8, "product", "c1"),
        _node("product-x3", 0, 0.7, "product", "c1"),
        _node(OWN, 0, 0.5, "product", "c1"),
        _node(OWN, 1, 0.4, "product", "c1"),
        _node("policy-c1-return", 0, 0.1, "policy", "c1"),
    ]


def _case_b_nodes() -> list[TextNode]:
    """Natural top 3 = a c2 policy, two other products, no own chunk; own and a c1 policy below."""
    return [
        _node("policy-c2-return", 0, 0.9, "policy", "c2"),
        _node("product-x1", 0, 0.8, "product", "c2"),
        _node("product-x2", 0, 0.7, "product", "c2"),
        _node(OWN, 0, 0.3, "product", "c1"),
        _node("policy-c1-return", 0, 0.2, "policy", "c1"),
    ]


class _Rig:
    def __init__(self, nodes: list[TextNode]):
        self.model = CountingEmbedding()
        self.index = VectorStoreIndex(nodes=nodes, embed_model=self.model)
        assert self.model.calls == 0, "building the index must not embed"
        self.searches = 0
        real = self.index.as_retriever

        def counting_as_retriever(*args, **kwargs):
            self.searches += 1
            return real(*args, **kwargs)

        self.index.as_retriever = counting_as_retriever


@pytest.fixture
def rig(monkeypatch):
    def make(nodes: list[TextNode]) -> _Rig:
        r = _Rig(nodes)

        class FakeIndexClass:
            @staticmethod
            def from_vector_store(vector_store, embed_model):
                return r.index

        monkeypatch.setattr(retrieve, "OllamaEmbedding", lambda: r.model)
        monkeypatch.setattr(retrieve, "VectorStoreIndex", FakeIndexClass)
        monkeypatch.setattr(store, "get_vector_store", lambda overwrite: object())
        monkeypatch.setattr(epoch, "read", lambda: 7)
        return r

    return make


def _ids(chunks) -> list[str]:
    return [c.chunk_id for c in chunks]


def _run_a(rig_, **kw):
    chunks, ep = retrieve.retrieve("q", top_k=3, product_id=OWN, **kw)
    # natural + refill, and an own chunk replaced another product's
    assert rig_.searches == 2
    assert _ids(chunks) == [f"{OWN}#chunk-0", f"{OWN}#chunk-1"]
    assert ep == 7
    return chunks


def _run_b(rig_, **kw):
    chunks, ep = retrieve.retrieve("q", top_k=3, product_id=OWN, **kw)
    # natural + splice + swap; own chunk first, the c1 policy replaced the c2 one
    assert rig_.searches == 3
    assert _ids(chunks) == [f"{OWN}#chunk-0", "policy-c1-return#chunk-0"]
    assert ep == 7
    return chunks


def test_case_a_without_a_vector_embeds_exactly_once(rig):
    r = rig(_case_a_nodes())
    _run_a(r)
    assert r.model.calls == 1


def test_case_a_with_a_vector_embeds_zero_times(rig):
    r = rig(_case_a_nodes())
    _run_a(r, query_embedding=Q)
    assert r.model.calls == 0


def test_case_b_without_a_vector_embeds_exactly_once(rig):
    r = rig(_case_b_nodes())
    _run_b(r)
    assert r.model.calls == 1


def test_case_b_with_a_vector_embeds_zero_times(rig):
    r = rig(_case_b_nodes())
    _run_b(r, query_embedding=Q)
    assert r.model.calls == 0


def test_the_vector_and_the_text_path_return_the_same_chunks(rig):
    r1 = rig(_case_b_nodes())
    with_vec = _run_b(r1, query_embedding=Q)
    r2 = rig(_case_b_nodes())
    without = _run_b(r2)
    assert _ids(with_vec) == _ids(without)


# ---- server.py -----------------------------------------------------------------------------


class Aborted(Exception):
    def __init__(self, code, details):
        super().__init__(details)
        self.code = code


class FakeContext:
    def add_callback(self, cb) -> bool:
        return True

    def abort(self, code, details):
        raise Aborted(code, details)


@pytest.fixture
def seen(monkeypatch):
    """Records the keyword arguments of every retrieve.retrieve call the server makes."""
    calls: list[dict] = []

    def fake_retrieve(query, **kwargs):
        calls.append(kwargs)
        return [], 0

    monkeypatch.setattr(epoch, "read", lambda: 5)
    monkeypatch.setattr(retrieve, "retrieve", fake_retrieve)
    monkeypatch.setattr(generate, "generate", lambda query, chunks: "an answer")
    return calls


def _answer(request):
    return list(server.RagServicer().Answer(request, FakeContext()))


def test_retrieve_passes_the_vector(seen):
    server.RagServicer().Retrieve(
        rag_pb2.RetrieveRequest(query="q", product_id=OWN, query_embedding=Q), FakeContext()
    )
    [kwargs] = seen
    assert set(kwargs) == {"top_k", "product_id", "query_embedding"}
    assert list(kwargs["query_embedding"]) == Q


def test_retrieve_without_a_vector_is_the_text_path(seen):
    server.RagServicer().Retrieve(rag_pb2.RetrieveRequest(query="q", product_id=OWN), FakeContext())
    [kwargs] = seen
    assert set(kwargs) == {"top_k", "product_id"}
    assert kwargs["top_k"] == config.TOP_K


def test_answer_fallback_passes_the_vector(seen):
    _answer(rag_pb2.AnswerRequest(query="q", product_id=OWN, query_embedding=Q))
    [kwargs] = seen
    assert set(kwargs) == {"top_k", "product_id", "query_embedding"}
    assert list(kwargs["query_embedding"]) == Q


def test_answer_fallback_without_a_vector_is_the_text_path(seen):
    _answer(rag_pb2.AnswerRequest(query="q", product_id=OWN))
    [kwargs] = seen
    assert set(kwargs) == {"top_k", "product_id"}


def test_retrieve_refuses_a_vector_of_the_wrong_length(seen):
    with pytest.raises(Aborted) as exc:
        server.RagServicer().Retrieve(
            rag_pb2.RetrieveRequest(query="q", query_embedding=[0.1, 0.2, 0.3]), FakeContext()
        )
    assert exc.value.code == grpc.StatusCode.INVALID_ARGUMENT
    assert seen == []


def test_answer_refuses_a_vector_of_the_wrong_length(seen):
    with pytest.raises(Aborted) as exc:
        _answer(rag_pb2.AnswerRequest(query="q", query_embedding=[0.1, 0.2, 0.3]))
    assert exc.value.code == grpc.StatusCode.INVALID_ARGUMENT
    assert seen == []
