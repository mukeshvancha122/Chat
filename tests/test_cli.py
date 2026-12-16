import pytest

from rag import _answer, main


def test_answer_fast_mode(monkeypatch: pytest.MonkeyPatch):
    called = {}

    def fake_answer(question, history):
        called["question"] = question
        called["history"] = history
        return "fast-answer", []

    monkeypatch.setattr("rag.simple.answer", fake_answer)

    result = _answer("What is DSA?", deep=False, thread_id="t1", history=[{"role": "user", "content": "hi"}])
    assert result == "fast-answer"
    assert called["question"] == "What is DSA?"


def test_answer_deep_mode(monkeypatch: pytest.MonkeyPatch):
    def fake_ask(question, thread_id):
        assert question == "Compare plans"
        assert thread_id == "tid"
        return "deep-answer"

    monkeypatch.setattr("rag.agent.ask", fake_ask)

    assert _answer("Compare plans", deep=True, thread_id="tid", history=[]) == "deep-answer"


def test_main_ingest(monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setattr("sys.argv", ["rag", "ingest"])
    monkeypatch.setattr("rag.ingestion.ingest_directory", lambda: {"indexed": 2, "chunks_added": 10})
    main()
    assert "{'indexed': 2, 'chunks_added': 10}" in capsys.readouterr().out


def test_main_ask_fast(monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setattr("sys.argv", ["rag", "ask", "Hello?"])
    monkeypatch.setattr("rag._answer", lambda question, deep, thread_id, history: f"A:{question}:{deep}")
    main()
    assert "A:Hello?:False" in capsys.readouterr().out


def test_main_ask_deep(monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setattr("sys.argv", ["rag", "ask", "Hello?", "--deep"])
    monkeypatch.setattr("rag._answer", lambda question, deep, thread_id, history: f"A:{question}:{deep}")
    main()
    assert "A:Hello?:True" in capsys.readouterr().out


def test_main_ui_launches_streamlit(monkeypatch: pytest.MonkeyPatch):
    calls = []

    def fake_call(cmd):
        calls.append(cmd)
        return 0

    monkeypatch.setattr("sys.argv", ["rag", "ui"])
    monkeypatch.setattr("subprocess.call", fake_call)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    assert calls and calls[0][1:3] == ["-m", "streamlit"]
