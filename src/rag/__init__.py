import argparse
import logging
import subprocess
import sys
import uuid
from pathlib import Path


def _answer(question: str, deep: bool, thread_id: str, history: list[dict]) -> str:
    if deep:
        from rag.agent import ask

        return ask(question, thread_id)

    from rag.simple import answer

    text, _ = answer(question, history)
    return text


def main() -> None:
    parser = argparse.ArgumentParser(prog="rag", description="RAG over local PDFs")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest", help="Index PDFs into the persistent vector store")
    ask_parser = sub.add_parser("ask", help="Ask a single question")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--deep", action="store_true", help="Use the multi-agent workflow")
    chat_parser = sub.add_parser("chat", help="Interactive multi-turn chat")
    chat_parser.add_argument("--deep", action="store_true", help="Use the multi-agent workflow")
    sub.add_parser("ui", help="Launch the Streamlit web UI")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpx2"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    if args.command == "ingest":
        from rag.ingestion import ingest_directory

        print(ingest_directory())
    elif args.command == "ask":
        print(_answer(args.question, args.deep, "default", []))
    elif args.command == "chat":
        thread_id = uuid.uuid4().hex
        history: list[dict] = []
        while True:
            try:
                question = input("\nYou: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if question.lower() in {"exit", "quit"}:
                break
            if not question:
                continue
            text = _answer(question, args.deep, thread_id, history)
            history += [{"role": "user", "content": question}, {"role": "assistant", "content": text}]
            print(f"\nAssistant: {text}")
    elif args.command == "ui":
        app = Path(__file__).resolve().parent / "app.py"
        sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)]))
