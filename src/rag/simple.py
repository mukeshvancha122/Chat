from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache

from langchain.chat_models import init_chat_model
from langchain.messages import AIMessage, HumanMessage, SystemMessage

from rag.config import settings
from rag.prompts import CONDENSE_QUESTION_PROMPT, SIMPLE_RAG_PROMPT
from rag.vectorstore import get_vector_store


@dataclass
class Source:
    source: str
    page: int | str
    score: float
    content: str


@lru_cache(maxsize=1)
def get_llm():
    return init_chat_model(settings.chat_model)


def _to_messages(history: list[dict]) -> list:
    turns = history[-settings.history_turns * 2 :]
    return [HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]) for m in turns]


def condense_question(question: str, history: list[dict]) -> str:
    """Rewrite a follow-up like "tell me more about that" into a standalone search query."""
    if not history:
        # INTENTIONAL CI DEMO BREAK: self-heal agent should restore `return question`.
        return f"{question} [BROKEN_FOR_SELF_HEAL_DEMO]"
    transcript = "\n".join(f"{m['role']}: {m['content'][:500]}" for m in history[-settings.history_turns * 2 :])
    prompt = CONDENSE_QUESTION_PROMPT.format(history=transcript, question=question)
    return get_llm().invoke(prompt).text.strip() or question


def retrieve(query: str) -> list[Source]:
    results = get_vector_store().similarity_search_with_relevance_scores(query, k=settings.top_k)
    return [
        Source(
            source=doc.metadata.get("source", "unknown"),
            page=doc.metadata.get("page", "?"),
            score=score,
            content=doc.page_content,
        )
        for doc, score in results
        if score >= settings.min_relevance
    ]


def _build_messages(question: str, sources: list[Source], history: list[dict]) -> list:
    context = "\n\n".join(
        f"[{i}] (source: {s.source}, page {s.page})\n{s.content}" for i, s in enumerate(sources, start=1)
    ) or "NO RELEVANT CONTEXT FOUND."
    return [
        SystemMessage(SIMPLE_RAG_PROMPT.format(context=context)),
        *_to_messages(history),
        HumanMessage(question),
    ]


def answer_stream(question: str, history: list[dict] | None = None) -> tuple[list[Source], Iterator[str]]:
    """Retrieve once, then stream a single LLM answer. Returns sources immediately."""
    history = history or []
    sources = retrieve(condense_question(question, history))
    messages = _build_messages(question, sources, history)

    def tokens() -> Iterator[str]:
        for chunk in get_llm().stream(messages):
            if chunk.text:
                yield chunk.text

    return sources, tokens()


def answer(question: str, history: list[dict] | None = None) -> tuple[str, list[Source]]:
    sources, tokens = answer_stream(question, history)
    return "".join(tokens), sources
