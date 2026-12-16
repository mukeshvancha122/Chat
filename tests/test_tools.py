from dataclasses import replace

from langchain_core.documents import Document

from rag.config import settings
from rag.tools import backend, search_documentation
from tests.helpers import FakeVectorStore


def test_search_documentation_no_hits(fake_store: FakeVectorStore, monkeypatch):
    monkeypatch.setattr("rag.tools.settings", replace(settings, min_relevance=0.9))
    result = search_documentation.invoke({"query": "nothing here"})
    assert "No relevant chunks found" in result


def test_search_documentation_writes_files_and_summarizes(
    fake_store: FakeVectorStore, monkeypatch
):
    monkeypatch.setattr("rag.tools.settings", replace(settings, min_relevance=0.3, top_k=4))
    fake_store.add_documents(
        [
            Document(
                page_content="Use feature stores in MLOps",
                metadata={"source": "guide.pdf", "page": 4},
            )
        ],
        ids=["chunk-0"],
    )

    # Isolate uploads from any prior tool calls in this process.
    uploaded: list[tuple[str, bytes]] = []
    monkeypatch.setattr(backend, "upload_files", lambda files: uploaded.extend(files) or [])

    result = search_documentation.invoke({"query": "feature stores MLOps"})
    assert "Retrieved 1 chunks" in result
    assert "guide.pdf" in result
    assert "page 4" in result
    assert len(uploaded) == 1
    path, content = uploaded[0]
    assert path.startswith("/retrieved/")
    assert path.endswith(".md")
    assert b"Source: guide.pdf, page 4" in content
    assert b"Use feature stores in MLOps" in content
