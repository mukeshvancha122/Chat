from dataclasses import replace
from unittest.mock import MagicMock

import pytest
from langchain.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.documents import Document

from rag.config import settings
from rag.simple import (
    Source,
    _build_messages,
    _to_messages,
    answer,
    answer_stream,
    condense_question,
    retrieve,
)
from tests.helpers import FakeVectorStore


def test_to_messages_maps_roles_and_trims_history(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("rag.simple.settings", replace(settings, history_turns=1))
    history = [
        {"role": "user", "content": "old q"},
        {"role": "assistant", "content": "old a"},
        {"role": "user", "content": "new q"},
        {"role": "assistant", "content": "new a"},
    ]
    messages = _to_messages(history)
    assert len(messages) == 2
    assert isinstance(messages[0], HumanMessage)
    assert messages[0].content == "new q"
    assert isinstance(messages[1], AIMessage)
    assert messages[1].content == "new a"


def test_condense_question_without_history_returns_original():
    assert condense_question("What is MLOps?", []) == "What is MLOps?"


def test_condense_question_with_history_uses_llm(monkeypatch: pytest.MonkeyPatch):
    llm = MagicMock()
    llm.invoke.return_value = MagicMock(text="  standalone MLOps question  ")
    monkeypatch.setattr("rag.simple.get_llm", lambda: llm)

    result = condense_question(
        "tell me more",
        [{"role": "user", "content": "What is MLOps?"}, {"role": "assistant", "content": "…"}],
    )
    assert result == "standalone MLOps question"
    llm.invoke.assert_called_once()


def test_condense_question_falls_back_on_empty_llm(monkeypatch: pytest.MonkeyPatch):
    llm = MagicMock()
    llm.invoke.return_value = MagicMock(text="   ")
    monkeypatch.setattr("rag.simple.get_llm", lambda: llm)
    assert condense_question("original?", [{"role": "user", "content": "hi"}]) == "original?"


def test_retrieve_filters_by_min_relevance(fake_store: FakeVectorStore, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("rag.simple.settings", replace(settings, min_relevance=0.3, top_k=4))
    fake_store.add_documents(
        [
            Document(page_content="MLOps CI/CD pipelines", metadata={"source": "a.pdf", "page": 1}),
            Document(page_content="unrelated gardening tips", metadata={"source": "b.pdf", "page": 2}),
        ],
        ids=["1", "2"],
    )
    sources = retrieve("MLOps CI/CD pipelines")
    assert sources
    assert all(s.score >= 0.3 for s in sources)
    assert sources[0].source == "a.pdf"
    assert sources[0].page == 1


def test_retrieve_returns_empty_when_nothing_relevant(
    fake_store: FakeVectorStore, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr("rag.simple.settings", replace(settings, min_relevance=0.95))
    fake_store.add_documents(
        [Document(page_content="cats and dogs", metadata={"source": "a.pdf", "page": 1})],
        ids=["1"],
    )
    assert retrieve("quantum physics") == []


def test_build_messages_includes_context_and_citations():
    sources = [Source(source="guide.pdf", page=3, score=0.8, content="Use CI/CD.")]
    messages = _build_messages("How?", sources, [])
    assert isinstance(messages[0], SystemMessage)
    assert "(source: guide.pdf, page 3)" in messages[0].content
    assert "Use CI/CD." in messages[0].content
    assert isinstance(messages[-1], HumanMessage)
    assert messages[-1].content == "How?"


def test_build_messages_with_no_sources():
    messages = _build_messages("How?", [], [])
    assert "NO RELEVANT CONTEXT FOUND." in messages[0].content


def test_answer_stream_and_answer(fake_store: FakeVectorStore, monkeypatch: pytest.MonkeyPatch):
    fake_store.add_documents(
        [Document(page_content="Deploy with CI/CD", metadata={"source": "guide.pdf", "page": 1})],
        ids=["1"],
    )
    monkeypatch.setattr("rag.simple.settings", replace(settings, min_relevance=0.3))
    monkeypatch.setattr("rag.simple.condense_question", lambda q, h: q)

    llm = MagicMock()
    llm.stream.return_value = [MagicMock(text="Hello "), MagicMock(text="world")]
    monkeypatch.setattr("rag.simple.get_llm", lambda: llm)

    sources, tokens = answer_stream("Deploy with CI/CD")
    assert sources
    assert "".join(tokens) == "Hello world"

    text, sources2 = answer("Deploy with CI/CD")
    assert text == "Hello world"
    assert sources2
