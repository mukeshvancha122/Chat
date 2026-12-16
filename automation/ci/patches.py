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


def apply_patches(patches: list[dict[str, Any]], *, root: Path | None = None) -> list[str]:
    base = root if root is not None else ROOT
    touched: list[str] = []
    for patch in patches:
        rel = str(patch.get("path") or "").replace("\\", "/").lstrip("./")
        if not path_allowed(rel):
            raise PermissionError(f"Patch path not allowed: {rel}")
        action = patch.get("action") or "replace"
        content = patch.get("content")
        if content is None:
            raise ValueError(f"Patch missing content for {rel}")
        dest = base / rel
        if action == "create":
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                raise FileExistsError(f"Refusing to create over existing file: {rel}")
            dest.write_text(content, encoding="utf-8")
        elif action == "replace":
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")
        else:
            raise ValueError(f"Unknown patch action: {action}")
        touched.append(rel)
    return touched
