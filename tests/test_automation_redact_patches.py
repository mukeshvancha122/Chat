import pytest
from automation.ci.patches import apply_patches, path_allowed
from automation.redact import redact


def test_redact_strips_keys_and_tokens():
    text = "OPENAI_API_KEY=sk-abcdefghijklmnop Bearer tokenghp_abcdefghijklmnopqrstuv"
    out = redact(text)
    assert "sk-abcdefghijklmnop" not in out
    assert "[REDACTED]" in out or "sk-[REDACTED]" in out


def test_path_allowlist():
    assert path_allowed("src/rag/simple.py")
    assert path_allowed("pyproject.toml")
    assert not path_allowed("../etc/passwd")
    assert not path_allowed(".env")


def test_apply_patches(tmp_path, monkeypatch):
    monkeypatch.setattr("automation.ci.patches.ROOT", tmp_path)
    (tmp_path / "src").mkdir()
    apply_patches(
        [{"path": "src/hello.py", "action": "create", "content": "print('hi')\n"}]
    )
    assert (tmp_path / "src/hello.py").read_text() == "print('hi')\n"
    with pytest.raises(PermissionError):
        apply_patches([{"path": "secrets/key.txt", "action": "create", "content": "x"}])
