import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PACKAGE_DIR = Path(__file__).resolve().parent


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    pdf_dir: Path = Path(_env("RAG_PDF_DIR", str(PACKAGE_DIR / "pdfs")))
    persist_dir: Path = Path(_env("RAG_PERSIST_DIR", str(PACKAGE_DIR.parent.parent / ".chroma")))
    collection_name: str = _env("RAG_COLLECTION", "rag_documents")

    embedding_model: str = _env("RAG_EMBEDDING_MODEL", "text-embedding-3-large")
    embedding_dimensions: int = int(_env("RAG_EMBEDDING_DIMENSIONS", "1024"))
    chat_model: str = _env("RAG_CHAT_MODEL", "openai:gpt-5.5")

    chunk_size: int = int(_env("RAG_CHUNK_SIZE", "1000"))
    chunk_overlap: int = int(_env("RAG_CHUNK_OVERLAP", "200"))

    top_k: int = int(_env("RAG_TOP_K", "4"))
    min_relevance: float = float(_env("RAG_MIN_RELEVANCE", "0.3"))
    history_turns: int = int(_env("RAG_HISTORY_TURNS", "3"))
    max_concurrent_analysts: int = int(_env("RAG_MAX_CONCURRENT_ANALYSTS", "3"))
    recursion_limit: int = int(_env("RAG_RECURSION_LIMIT", "60"))


settings = Settings()
