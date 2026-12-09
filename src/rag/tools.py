import uuid

from deepagents.backends import StateBackend
from langchain.tools import tool

from rag.config import settings
from rag.vectorstore import get_vector_store

backend = StateBackend()


@tool(parse_docstring=True)
def search_documentation(query: str) -> str:
    """Search the indexed document corpus and save the best matching chunks as files under /retrieved/.

    Args:
        query: A focused, self-contained search query.
    """
    results = get_vector_store().similarity_search_with_relevance_scores(query, k=settings.top_k)
    results = [(doc, score) for doc, score in results if score >= settings.min_relevance]
    if not results:
        return f"No relevant chunks found for '{query}'. Try rephrasing the query or answer that the documents do not cover it."

    batch_id = uuid.uuid4().hex[:8]
    uploads: list[tuple[str, bytes]] = []
    lines = [f"Retrieved {len(results)} chunks for '{query}':"]
    for idx, (doc, score) in enumerate(results, start=1):
        source = doc.metadata.get("source", "unknown")
        page = doc.metadata.get("page", "?")
        path = f"/retrieved/{batch_id}/chunk_{idx}.md"
        content = f"Source: {source}, page {page}\nRelevance: {score:.2f}\n\n---\n\n{doc.page_content}"
        uploads.append((path, content.encode("utf-8")))
        lines.append(f"- {path} (source: {source}, page {page}, relevance {score:.2f})")

    backend.upload_files(uploads)
    return "\n".join(lines)
