import uuid
from deepagents.backend import StateBackend
from langchain.tools import tool
from Indexing import vector_store, all_splits
from typing import List
backend = StateBackend()

@tool(parse_docstring=True)
def get_vector_store_info(query: str) -> str:
    """Search langchin documentation and share matching chunks to the agent filesystem"""
    retrieval_docs= vector_store.similarity_search(query, k=4)
    batch_id = str(uuid.uuid4())
    backend.save_state(batch_id, retrieval_docs)
    upload: List[tuple(str, bytes)] = []
    saved_paths: List[str] = []
    for idx, doc in enumerate(retrieval_docs):
        file_name = f"retrieved_doc_{idx+1}.txt"
        file_path = f"/agent_fs/{batch_id}/{file_name}"
        saved_paths.append(file_path)
        upload.append((file_path, doc.page_content.encode("utf-8")))
    return f"Retrieved {len(retrieval_docs)} documents for query '{query}'. Batch ID: {batch_id}. Use this batch ID to access the documents in the agent filesystem."