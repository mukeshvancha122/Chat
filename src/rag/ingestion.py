import hashlib
import logging
from collections import Counter
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from rag.config import settings
from rag.vectorstore import get_vector_store

logger = logging.getLogger(__name__)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_pdf_pages(path: Path, file_hash: str) -> list[Document]:
    """One Document per page so every chunk keeps a citable page number."""
    reader = PdfReader(path)
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        pages.append(
            Document(
                page_content=text,
                metadata={"source": path.name, "page": page_number, "file_hash": file_hash},
            )
        )
    return pages


def ingest_file(path: Path) -> tuple[str, int]:
    """Index one PDF. Returns (status, chunks_added); status is indexed, unchanged, duplicate, empty or failed."""
    store = get_vector_store()
    file_hash = file_sha256(path)

    existing = store.get(where={"source": path.name}, include=["metadatas"])
    if existing["ids"]:
        if all(m.get("file_hash") == file_hash for m in existing["metadatas"]):
            logger.info("Skipping %s: already indexed", path.name)
            return "unchanged", 0
        logger.info("Re-indexing %s: content changed", path.name)
        store.delete(ids=existing["ids"])

    duplicate = store.get(where={"file_hash": file_hash}, limit=1, include=["metadatas"])
    if duplicate["ids"]:
        original = duplicate["metadatas"][0].get("source")
        logger.warning("Skipping %s: identical content already indexed as %s", path.name, original)
        return "duplicate", 0

    try:
        pages = load_pdf_pages(path, file_hash)
    except Exception:
        logger.exception("Failed to read %s", path.name)
        return "failed", 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    chunks = splitter.split_documents(pages)
    if not chunks:
        logger.warning("No extractable text in %s (scanned PDF? needs OCR)", path.name)
        return "empty", 0

    ids = []
    for idx, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = idx
        ids.append(f"{file_hash[:16]}-{idx}")
    store.add_documents(chunks, ids=ids)

    logger.info("Indexed %s: %d pages, %d chunks", path.name, len(pages), len(chunks))
    return "indexed", len(chunks)


def ingest_directory(pdf_dir: Path | None = None) -> dict[str, int]:
    """Index every PDF in `pdf_dir`, skipping files that are unchanged or duplicates."""
    pdf_dir = pdf_dir or settings.pdf_dir
    stats: Counter[str] = Counter()
    for path in sorted(pdf_dir.glob("*.pdf")):
        status, chunks = ingest_file(path)
        stats[status] += 1
        stats["chunks_added"] += chunks
    return dict(stats)


def list_sources() -> dict[str, int]:
    """Map of indexed file name to its chunk count."""
    metadatas = get_vector_store().get(include=["metadatas"])["metadatas"]
    return dict(sorted(Counter(m.get("source", "unknown") for m in metadatas).items()))


def delete_source(name: str) -> int:
    store = get_vector_store()
    ids = store.get(where={"source": name})["ids"]
    if ids:
        store.delete(ids=ids)
    return len(ids)
