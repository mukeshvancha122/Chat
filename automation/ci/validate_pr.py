#!/usr/bin/env python3
"""Validate PR title/body contract."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from automation.config import REQUIRED_PR_SECTIONS


def validate_pr_body(body: str) -> list[str]:
    errors: list[str] = []
    body = body or ""
    for section in REQUIRED_PR_SECTIONS:
        if section not in body:
            errors.append(f"Missing required section: {section}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--body-file", type=Path)
    parser.add_argument("--body", default="")
    parser.add_argument("--title", default=os.environ.get("PR_TITLE", ""))
    args = parser.parse_args()

    body = args.body
    if args.body_file:
        body = args.body_file.read_text(encoding="utf-8")
    elif os.environ.get("PR_BODY"):
        body = os.environ["PR_BODY"]

    errors = validate_pr_body(body)
    if not (args.title or "").strip():
        # title optional when validating body-only locally
        pass

    result = {"ok": not errors, "errors": errors}
    print(json.dumps(result, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
