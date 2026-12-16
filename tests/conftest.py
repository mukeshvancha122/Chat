"""Shared fixtures: fake vector store and small text PDFs (no OpenAI calls)."""

from __future__ import annotations

from pathlib import Path

import pytest

from rag.vectorstore import get_vector_store
from tests.helpers import FakeVectorStore, pdf_with_text
from tests.helpers import blank_pdf as write_blank_pdf


@pytest.fixture
def fake_store(monkeypatch: pytest.MonkeyPatch) -> FakeVectorStore:
    store = FakeVectorStore()
    get_vector_store.cache_clear()
    monkeypatch.setattr("rag.vectorstore.get_vector_store", lambda: store)
    monkeypatch.setattr("rag.ingestion.get_vector_store", lambda: store)
    monkeypatch.setattr("rag.simple.get_vector_store", lambda: store)
    monkeypatch.setattr("rag.tools.get_vector_store", lambda: store)
    yield store
    get_vector_store.cache_clear()


@pytest.fixture
def pdf_dir(tmp_path: Path) -> Path:
    d = tmp_path / "pdfs"
    d.mkdir(parents=True, exist_ok=True)
    return d


@pytest.fixture
def text_pdf(pdf_dir: Path) -> Path:
    return pdf_with_text(
        pdf_dir / "guide.pdf",
        ["MLOps engineers use CI/CD pipelines.", "Monitor models in production."],
    )


@pytest.fixture
def other_text_pdf(pdf_dir: Path) -> Path:
    return pdf_with_text(
        pdf_dir / "other.pdf",
        ["MLOps engineers use CI/CD pipelines.", "Monitor models in production."],
    )


@pytest.fixture
def blank_pdf(pdf_dir: Path) -> Path:
    return write_blank_pdf(pdf_dir / "blank.pdf")
