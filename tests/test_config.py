import importlib

import pytest


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch):
    for key in list(__import__("os").environ):
        if key.startswith("RAG_"):
            monkeypatch.delenv(key, raising=False)

    import rag.config as config

    importlib.reload(config)
    s = config.Settings()
    assert s.collection_name == "rag_documents"
    assert s.embedding_model == "text-embedding-3-large"
    assert s.embedding_dimensions == 1024
    assert s.chat_model == "openai:gpt-5.5"
    assert s.chunk_size == 1000
    assert s.chunk_overlap == 200
    assert s.top_k == 4
    assert s.min_relevance == 0.3
    assert s.history_turns == 3
    assert s.max_concurrent_analysts == 3
    assert s.recursion_limit == 60


def test_settings_env_overrides(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setenv("RAG_COLLECTION", "test_collection")
    monkeypatch.setenv("RAG_TOP_K", "7")
    monkeypatch.setenv("RAG_MIN_RELEVANCE", "0.55")
    monkeypatch.setenv("RAG_PDF_DIR", str(tmp_path / "docs"))
    monkeypatch.setenv("RAG_CHAT_MODEL", "openai:gpt-4o-mini")

    import rag.config as config

    importlib.reload(config)
    s = config.Settings()
    assert s.collection_name == "test_collection"
    assert s.top_k == 7
    assert s.min_relevance == 0.55
    assert s.pdf_dir == tmp_path / "docs"
    assert s.chat_model == "openai:gpt-4o-mini"
