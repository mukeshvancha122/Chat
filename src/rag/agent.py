from functools import lru_cache

from deepagents import create_deep_agent
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from rag.config import settings
from rag.prompts import (
    CHUNK_ANALYST_INSTRUCTIONS,
    RAG_WORKFLOW_INSTRUCTIONS,
    SUBAGENT_DELEGATION_INSTRUCTIONS,
)
from rag.tools import backend, search_documentation

SYSTEM_PROMPT = (
    RAG_WORKFLOW_INSTRUCTIONS
    + "\n\n"
    + "=" * 80
    + "\n\n"
    + SUBAGENT_DELEGATION_INSTRUCTIONS.format(max_concurrent_analysts=settings.max_concurrent_analysts)
)

CHUNK_ANALYST_SUBAGENT = {
    "name": "chunk-analyst",
    "description": (
        "Analyse one retrieved document chunk file. "
        "Pass the user question and a single file path under /retrieved/."
    ),
    "system_prompt": CHUNK_ANALYST_INSTRUCTIONS,
}


@lru_cache(maxsize=1)
def build_agent():
    return create_deep_agent(
        model=init_chat_model(settings.chat_model),
        tools=[search_documentation],
        backend=backend,
        system_prompt=SYSTEM_PROMPT,
        subagents=[CHUNK_ANALYST_SUBAGENT],
        checkpointer=InMemorySaver(),
    )


def ask(question: str, thread_id: str = "default") -> str:
    result = build_agent().invoke(
        {"messages": [HumanMessage(content=question)]},
        config={
            "configurable": {"thread_id": thread_id},
            "recursion_limit": settings.recursion_limit,
        },
    )
    return result["messages"][-1].content
