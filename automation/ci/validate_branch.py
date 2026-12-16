#!/usr/bin/env python3
"""Validate branch naming against repository policy."""

from __future__ import annotations

import argparse
import os
import re
import sys

from automation.config import BRANCH_NAME_RE, PROTECTED_BRANCHES


def validate_branch(name: str) -> tuple[bool, str]:
    name = name.strip().removeprefix("refs/heads/")
    if name in PROTECTED_BRANCHES:
        return True, f"protected branch '{name}' exempt from feature naming"
    if re.fullmatch(BRANCH_NAME_RE, name):
        return True, "ok"
    return (
        False,
        (
            f"Branch '{name}' must match {BRANCH_NAME_RE} "
            f"(examples: feat/42-add-evals, fix/ci-pip-audit, sec/bump-deps)"
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--branch",
        default=os.environ.get("GITHUB_HEAD_REF")
        or os.environ.get("GITHUB_REF_NAME")
        or "",
    )
    args = parser.parse_args()
    if not args.branch:
        print("No branch name provided", file=sys.stderr)
        return 2
    ok, msg = validate_branch(args.branch)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
