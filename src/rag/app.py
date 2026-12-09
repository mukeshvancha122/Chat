import uuid
from pathlib import Path

import streamlit as st

from rag.config import settings
from rag.ingestion import delete_source, ingest_file, list_sources
from rag.simple import answer_stream

STATUS_MESSAGES = {
    "indexed": "indexed ({chunks} chunks)",
    "unchanged": "already indexed, skipped",
    "duplicate": "identical to an already indexed file, skipped",
    "empty": "no extractable text (scanned PDF?), skipped",
    "failed": "could not be read, see logs",
}

st.set_page_config(page_title="Document Q&A", layout="wide")

state = st.session_state
state.setdefault("messages", [])
state.setdefault("thread_id", uuid.uuid4().hex)
state.setdefault("uploader_key", 0)


def render_sources(sources) -> None:
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for s in sources:
            st.markdown(f"**{s.source}, page {s.page}** · relevance {s.score:.2f}")
            st.caption(s.content[:600] + ("…" if len(s.content) > 600 else ""))


with st.sidebar:
    st.header("Documents")
    uploads = st.file_uploader(
        "Upload PDFs",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"uploader_{state.uploader_key}",
    )
    if uploads and st.button("Index uploaded files", type="primary", use_container_width=True):
        settings.pdf_dir.mkdir(parents=True, exist_ok=True)
        with st.status("Indexing…", expanded=True) as status:
            for upload in uploads:
                path = settings.pdf_dir / Path(upload.name).name
                path.write_bytes(upload.getbuffer())
                result, chunks = ingest_file(path)
                if result in {"duplicate", "empty", "failed"}:
                    path.unlink(missing_ok=True)
                st.write(f"{path.name}: " + STATUS_MESSAGES[result].format(chunks=chunks))
            status.update(label="Indexing complete", state="complete")
        state.uploader_key += 1

    sources = list_sources()
    st.subheader(f"Indexed ({len(sources)})")
    if not sources:
        st.caption("Nothing indexed yet.")
    for name, count in sources.items():
        col_name, col_btn = st.columns([4, 1])
        col_name.markdown(f"{name}  \n<small>{count} chunks</small>", unsafe_allow_html=True)
        if col_btn.button("✕", key=f"del_{name}", help=f"Remove {name}"):
            delete_source(name)
            (settings.pdf_dir / name).unlink(missing_ok=True)
            st.rerun()

    st.divider()
    mode = st.radio(
        "Answer mode",
        ["Fast", "Deep"],
        help="Fast: one search + one LLM call (a few seconds). "
        "Deep: an agent plans, searches repeatedly and analyses each chunk (slower, more thorough).",
    )
    if st.button("Clear chat", use_container_width=True):
        state.messages = []
        state.thread_id = uuid.uuid4().hex
        st.rerun()

st.title("Document Q&A")

for message in state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        render_sources(message.get("sources"))

question = st.chat_input("Ask about your documents", disabled=not sources)
if not sources:
    st.info("Upload and index at least one PDF in the sidebar to start asking questions.")

if question:
    history = [{"role": m["role"], "content": m["content"]} for m in state.messages]
    state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            if mode == "Fast":
                with st.spinner("Searching…"):
                    retrieved, tokens = answer_stream(question, history)
                text = st.write_stream(tokens)
            else:
                from rag.agent import ask

                retrieved = []
                with st.spinner("Agent is researching (this can take 30+ seconds)…"):
                    text = ask(question, state.thread_id)
                st.markdown(text)
            render_sources(retrieved)
            state.messages.append({"role": "assistant", "content": text, "sources": retrieved})
        except Exception as exc:
            st.error(f"Something went wrong: {exc}")
