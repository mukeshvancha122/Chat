"""Apply agent-produced file patches within allowed path boundaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from automation.config import ALLOWED_EDIT_PREFIXES, ROOT


def path_allowed(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm.startswith(("../", "/")) or ".." in Path(norm).parts:
        return False
    return any(norm == p or norm.startswith(p) for p in ALLOWED_EDIT_PREFIXES)


def _remap_common_mistakes(rel: str, root: Path) -> str:
    """Map common wrong paths onto this repo’s real layout."""
    if rel == "src/simple.py" and (root / "src/rag/simple.py").exists():
        return "src/rag/simple.py"
    if rel.startswith("src/") and not (root / rel).exists():
        candidate = rel.replace("src/", "src/rag/", 1)
        if (root / candidate).exists():
            return candidate
    return rel


def apply_patches(patches: list[dict[str, Any]], *, root: Path | None = None) -> list[str]:
    base = root if root is not None else ROOT
    touched: list[str] = []
    for patch in patches:
        rel = str(patch.get("path") or "").replace("\\", "/").lstrip("./")
        rel = _remap_common_mistakes(rel, base)
        if not path_allowed(rel):
            raise PermissionError(f"Patch path not allowed: {rel}")
        action = patch.get("action") or "replace"
        content = patch.get("content")
        if content is None:
            raise ValueError(f"Patch missing content for {rel}")
        dest = base / rel
        # If model says create but file exists, replace instead.
        if action == "create" and dest.exists():
            action = "replace"
        if action not in {"create", "replace"}:
            raise ValueError(f"Unknown patch action: {action}")
        # Reject destructive stub rewrites of existing files.
        if action == "replace" and dest.exists():
            old = dest.read_text(encoding="utf-8")
            if len(old) > 200 and len(content) < max(80, int(len(old) * 0.5)):
                raise ValueError(
                    f"Refusing destructive patch for {rel}: "
                    f"new content ({len(content)} chars) is much smaller than existing ({len(old)} chars)"
                )
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        touched.append(rel)
    return touched
