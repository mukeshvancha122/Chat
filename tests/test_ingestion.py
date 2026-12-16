from pathlib import Path

from langchain_core.documents import Document

from rag.ingestion import (
    delete_source,
    file_sha256,
    ingest_directory,
    ingest_file,
    list_sources,
    load_pdf_pages,
)
from tests.helpers import FakeVectorStore, pdf_with_text


def test_file_sha256_stable(tmp_path: Path):
    path = tmp_path / "a.bin"
    path.write_bytes(b"hello-rag")
    assert file_sha256(path) == file_sha256(path)
    assert len(file_sha256(path)) == 64


def test_file_sha256_changes_with_content(tmp_path: Path):
    a = tmp_path / "a.bin"
    b = tmp_path / "b.bin"
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    assert file_sha256(a) != file_sha256(b)


def test_load_pdf_pages_extracts_text_and_metadata(text_pdf: Path):
    pages = load_pdf_pages(text_pdf, file_hash="abc123")
    assert len(pages) >= 1
    assert all(isinstance(p, Document) for p in pages)
    assert pages[0].metadata == {"source": "guide.pdf", "page": 1, "file_hash": "abc123"}
    joined = " ".join(p.page_content for p in pages)
    assert "MLOps" in joined


def test_load_pdf_pages_skips_blank(blank_pdf: Path):
    assert load_pdf_pages(blank_pdf, file_hash="x") == []


def test_ingest_indexes_new_file(fake_store: FakeVectorStore, text_pdf: Path):
    status, chunks = ingest_file(text_pdf)
    assert status == "indexed"
    assert chunks > 0
    assert len(fake_store.get()["ids"]) == chunks
    meta = fake_store.get(include=["metadatas"])["metadatas"][0]
    assert meta["source"] == "guide.pdf"
    assert "file_hash" in meta
    assert "chunk_index" in meta


def test_ingest_unchanged_on_second_run(fake_store: FakeVectorStore, text_pdf: Path):
    assert ingest_file(text_pdf)[0] == "indexed"
    status, chunks = ingest_file(text_pdf)
    assert status == "unchanged"
    assert chunks == 0


def test_ingest_duplicate_content_different_name(
    fake_store: FakeVectorStore, text_pdf: Path, other_text_pdf: Path
):
    assert ingest_file(text_pdf)[0] == "indexed"
    status, chunks = ingest_file(other_text_pdf)
    assert status == "duplicate"
    assert chunks == 0
    sources = {m["source"] for m in fake_store.get(include=["metadatas"])["metadatas"]}
    assert sources == {"guide.pdf"}


def test_ingest_reindexes_when_content_changes(fake_store: FakeVectorStore, pdf_dir: Path):
    path = pdf_with_text(pdf_dir / "mutable.pdf", ["version one content about cats"])
    status, first_chunks = ingest_file(path)
    assert status == "indexed"
    first_ids = set(fake_store.get()["ids"])

    pdf_with_text(path, ["version two content about dogs and much longer text to force new chunks"])
    status, second_chunks = ingest_file(path)
    assert status == "indexed"
    assert second_chunks > 0
    assert first_ids.isdisjoint(set(fake_store.get()["ids"])) or second_chunks != first_chunks
    assert all(m["source"] == "mutable.pdf" for m in fake_store.get(include=["metadatas"])["metadatas"])


def test_ingest_empty_pdf(fake_store: FakeVectorStore, blank_pdf: Path):
    status, chunks = ingest_file(blank_pdf)
    assert status == "empty"
    assert chunks == 0
    assert fake_store.get()["ids"] == []


def test_ingest_failed_unreadable(fake_store: FakeVectorStore, tmp_path: Path, monkeypatch):
    bad = tmp_path / "broken.pdf"
    bad.write_bytes(b"not-a-pdf")

    def boom(*_args, **_kwargs):
        raise OSError("corrupt")

    monkeypatch.setattr("rag.ingestion.load_pdf_pages", boom)
    status, chunks = ingest_file(bad)
    assert status == "failed"
    assert chunks == 0


def test_ingest_directory_counts(fake_store: FakeVectorStore, text_pdf: Path, blank_pdf: Path):
    stats = ingest_directory(text_pdf.parent)
    assert stats.get("indexed") == 1
    assert stats.get("empty") == 1
    assert stats.get("chunks_added", 0) > 0


def test_list_and_delete_sources(fake_store: FakeVectorStore, text_pdf: Path):
    ingest_file(text_pdf)
    listed = list_sources()
    assert listed == {"guide.pdf": listed["guide.pdf"]}
    assert listed["guide.pdf"] > 0

    deleted = delete_source("guide.pdf")
    assert deleted == listed["guide.pdf"]
    assert list_sources() == {}
    assert delete_source("missing.pdf") == 0
