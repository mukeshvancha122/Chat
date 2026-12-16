"""Test helpers shared by fixtures and test modules."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfWriter


class FakeVectorStore:
    """In-memory stand-in for the Chroma API used by ingestion / retrieve / tools."""

    def __init__(self) -> None:
        self._by_id: dict[str, Document] = {}

    def get(
        self,
        where: dict | None = None,
        include: list[str] | None = None,
        limit: int | None = None,
    ) -> dict:
        docs = list(self._by_id.items())
        if where:
            docs = [(i, d) for i, d in docs if all(d.metadata.get(k) == v for k, v in where.items())]
        if limit is not None:
            docs = docs[:limit]
        ids = [i for i, _ in docs]
        metadatas = [d.metadata for _, d in docs]
        documents = [d.page_content for _, d in docs]
        result: dict = {"ids": ids}
        if include is None or "metadatas" in include:
            result["metadatas"] = metadatas
        if include is not None and "documents" in include:
            result["documents"] = documents
        return result

    def delete(self, ids: list[str]) -> None:
        for doc_id in ids:
            self._by_id.pop(doc_id, None)

    def add_documents(self, documents: list[Document], ids: list[str] | None = None) -> list[str]:
        if ids is None:
            ids = [f"auto-{len(self._by_id) + i}" for i in range(len(documents))]
        for doc_id, doc in zip(ids, documents, strict=True):
            self._by_id[doc_id] = Document(page_content=doc.page_content, metadata=dict(doc.metadata))
        return ids

    def similarity_search_with_relevance_scores(
        self, query: str, k: int = 4
    ) -> list[tuple[Document, float]]:
        query_l = query.lower()
        scored: list[tuple[Document, float]] = []
        for doc in self._by_id.values():
            text = doc.page_content.lower()
            if not query_l:
                score = 0.0
            elif query_l in text:
                score = 0.9
            elif any(tok in text for tok in query_l.split()):
                score = 0.5
            else:
                score = 0.1
            scored.append((Document(page_content=doc.page_content, metadata=dict(doc.metadata)), score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]


def pdf_with_text(path: Path, lines: list[str]) -> Path:
    """Write a one-page PDF whose text pypdf can extract (Helvetica Tj operators)."""
    content_lines = ["BT", "/F1 12 Tf", "50 750 Td"]
    for i, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if i == 0:
            content_lines.append(f"({safe}) Tj")
        else:
            content_lines.append("0 -18 Td")
            content_lines.append(f"({safe}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    path.write_bytes(bytes(out))
    return path


def blank_pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with path.open("wb") as f:
        writer.write(f)
    return path
