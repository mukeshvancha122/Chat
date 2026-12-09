# Document Q&A — RAG over your PDFs

Ask questions about your own PDF documents and get answers grounded in them, with page-level citations like `(4.pdf, page 27)`.

The project ships **two answering modes** behind one Streamlit UI and CLI:

| Mode | How it works | Typical latency | LLM calls per question | Use it for |
|---|---|---|---|---|
| **Fast** (default) | Classic RAG: one vector search, one streamed LLM answer | first token ~3 s, full answer 4–13 s | 1 (2 for follow-ups) | Most questions |
| **Deep** | Agentic RAG: an agent plans, searches repeatedly and delegates each chunk to analyst sub-agents | ~35 s | 6–15+ | Broad, multi-part research questions |

Latencies were measured on the included 4 sample PDFs with `gpt-5.5`; your numbers will vary with model and answer length.

---

## How it works

### 1. Ingestion (once per document)

```mermaid
flowchart LR
    A[PDF upload or pdfs/ folder] --> B[Read page by page<br/>pypdf]
    B --> C[Split into ~1000-char chunks<br/>200-char overlap]
    C --> D[Embed<br/>text-embedding-3-large]
    D --> E[(Chroma<br/>persisted in .chroma/)]
```

- Each chunk keeps `source` (file name), `page` and `file_hash` metadata, which is what makes citations possible.
- Ingestion is **idempotent**: unchanged files are skipped, changed files (same name, new content) are re-indexed, and byte-identical duplicates under a different name are rejected. Re-running costs nothing.

### 2. Fast mode (plain RAG)

```mermaid
flowchart LR
    Q[Question] --> R{Follow-up?}
    R -- yes --> C[Rewrite as standalone query<br/>1 small LLM call]
    R -- no --> S
    C --> S[Vector search<br/>top 4, relevance ≥ 0.3]
    S --> P[Prompt = rules + numbered chunks + recent chat]
    P --> L[One LLM call, streamed]
    L --> A[Answer with citations + sources panel]
```

In plain words: find the 4 most relevant pieces of text, give them to the model with strict "only use this, cite pages" rules, and stream the answer back.

### 3. Deep mode (agentic RAG)

```mermaid
flowchart TD
    Q[Question] --> O[Orchestrator agent<br/>plans with write_todos]
    O --> S[search_documentation tool<br/>saves chunks as /retrieved/*.md]
    S --> A1[chunk-analyst]
    S --> A2[chunk-analyst]
    S --> A3[chunk-analyst]
    A1 & A2 & A3 --> O
    O -- not enough evidence --> S
    O --> F[Final synthesized answer]
```

In plain words: a "lead" agent breaks the question into searches, hands every retrieved piece to a helper agent to summarise, merges the summaries, and searches again if something is missing (max 3 rounds). Built on [deepagents](https://github.com/langchain-ai/deepagents).

### Why Fast mode is the default

Deep mode spends an LLM call on every retrieved chunk plus planning and synthesis calls, and it can't stream the answer until the very end. For questions where the answer lives in a few passages (most questions) that buys little quality for ~3–10× the latency and cost. Switch to Deep when a question spans many topics or documents.

---

## How this differs from a basic RAG tutorial

| Typical tutorial | This project |
|---|---|
| In-memory vector store, re-embeds every PDF on every run | Persistent Chroma; incremental, idempotent ingestion |
| Whole PDF as one document, no metadata | Page-level loading; every answer cites file and page |
| Returns top-k even when nothing matches | Relevance threshold; says "the documents do not cover it" |
| Follow-ups like "tell me more about that" search for "that" | Follow-ups are rewritten into standalone queries before search |
| Duplicates pollute results | Content-hash dedupe |
| Hard-coded settings | Every setting overridable via environment variables |
| Single strategy | Fast plain RAG + optional agentic Deep mode |
| Prompt-injection naive | Prompts treat retrieved text as data and ignore embedded instructions |

---

## Setup

### Prerequisites

- Python 3.13
- [uv](https://docs.astral.sh/uv/) (`brew install uv` or `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- An OpenAI API key

### 1. Clone and install

```bash
git clone https://github.com/mukeshvancha122/RAG.git
cd RAG
uv sync
```

`uv sync` creates `.venv/` and installs everything from `uv.lock`. Use `uv run …` (or activate `.venv`) for all commands. Don't `pip install` into a conda base environment, since the app won't see those packages.

### 2. Configure

Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=sk-...
```

### 3. Index documents

Either drop PDFs into `src/rag/pdfs/` and run:

```bash
uv run rag ingest
```

or upload them from the UI (next step).

### 4. Run the UI

```bash
uv run rag ui
```

Open http://localhost:8501. From the sidebar you can upload PDFs, index them, remove them, pick Fast or Deep mode and clear the chat.

### CLI usage

```bash
uv run rag ask "How can I become a better MLOps engineer?"          # fast mode
uv run rag ask "Compare the DSA and MLOps study plans" --deep        # agentic mode
uv run rag chat                                                      # multi-turn, fast
uv run rag chat --deep                                               # multi-turn, agentic
```

---

## Configuration

All settings live in `src/rag/config.py` and can be overridden with environment variables (or `.env`):

| Variable | Default | Meaning |
|---|---|---|
| `RAG_CHAT_MODEL` | `openai:gpt-5.5` | Any `init_chat_model` string, e.g. `anthropic:claude-…` |
| `RAG_EMBEDDING_MODEL` | `text-embedding-3-large` | OpenAI embedding model |
| `RAG_EMBEDDING_DIMENSIONS` | `1024` | Embedding size (changing it requires deleting `.chroma/` and re-ingesting) |
| `RAG_PDF_DIR` | `src/rag/pdfs` | Where PDFs (including uploads) are stored |
| `RAG_PERSIST_DIR` | `.chroma` | Vector store location |
| `RAG_COLLECTION` | `rag_documents` | Chroma collection name |
| `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP` | `1000` / `200` | Chunking (re-ingest after changing) |
| `RAG_TOP_K` | `4` | Chunks retrieved per search |
| `RAG_MIN_RELEVANCE` | `0.3` | Cosine relevance cut-off (0–1) |
| `RAG_HISTORY_TURNS` | `3` | Past Q&A turns sent with each question |
| `RAG_MAX_CONCURRENT_ANALYSTS` | `3` | Parallel sub-agents in Deep mode |
| `RAG_RECURSION_LIMIT` | `60` | Max agent steps in Deep mode |

---

## Project structure

```
src/rag/
├── __init__.py     # CLI: rag ingest | ask | chat | ui
├── app.py          # Streamlit UI
├── config.py       # Settings from env
├── ingestion.py    # PDF → pages → chunks → Chroma (dedupe, re-index, delete)
├── vectorstore.py  # Persistent Chroma + OpenAI embeddings
├── simple.py       # Fast mode: condense → retrieve → stream answer
├── agent.py        # Deep mode: deepagents orchestrator + chunk-analyst sub-agent
├── tools.py        # search_documentation tool used by Deep mode
├── prompts.py      # All prompts
└── pdfs/           # Source PDFs
```

---

## Limitations and next steps

- **Text PDFs only.** Scanned PDFs have no extractable text and are skipped; add OCR (e.g. `unstructured`, `docling`) to support them.
- **Dense search only.** Adding keyword (BM25) hybrid search and a reranker would improve recall on exact terms and acronyms.
- **No evaluation set.** Add a small set of question/expected-answer pairs (e.g. with RAGAS) before tuning chunk size, `top_k` or prompts.
- **Single user, local.** Chat memory is in-process and the UI has no auth. For multi-user deployment, put the core modules behind an API (FastAPI), use a hosted vector DB, and add authentication and rate limits.
- **Observability.** Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` to trace every retrieval and LLM call.
- Uploading a file with the same name as an indexed one replaces that document.
