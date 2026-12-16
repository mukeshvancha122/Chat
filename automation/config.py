"""Shared configuration for automation agents and CI helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTOMATION_DIR = Path(__file__).resolve().parent

BRANCH_NAME_RE = r"^(feat|fix|chore|hotfix|sec|docs|refactor|test)/[a-z0-9._-]+$"
PROTECTED_BRANCHES = frozenset({"main", "master"})

REQUIRED_PR_SECTIONS = (
    "## Summary",
    "## Linked Issue / Trigger",
    "## Changes & Self-Healing Log",
    "## Verification (Tests, Security, Evals)",
    "## Rollback & Risk Notes",
)

ALLOWED_EDIT_PREFIXES = (
    "src/",
    "tests/",
    "evals/",
    "automation/",
    "pyproject.toml",
    "uv.lock",
    "README.md",
    ".github/",
)

DEFAULT_MODEL = os.environ.get("OPENAI_AGENT_MODEL", "gpt-4.1-mini")
MAX_HEAL_ATTEMPTS = int(os.environ.get("MAX_HEAL_ATTEMPTS", "3"))
AGENT_TIMEOUT_S = int(os.environ.get("AGENT_TIMEOUT_S", "120"))
AGENT_MAX_RETRIES = int(os.environ.get("AGENT_MAX_RETRIES", "2"))
AGENT_MAX_OUTPUT_TOKENS = int(os.environ.get("AGENT_MAX_OUTPUT_TOKENS", "4096"))
TOKEN_BUDGET_PER_RUN = int(os.environ.get("TOKEN_BUDGET_PER_RUN", "80000"))


@dataclass(frozen=True)
class NotifyConfig:
    slack_webhook_url: str = ""
    gmail_user: str = ""
    gmail_app_password: str = ""
    gmail_to: str = ""
    dry_run: bool = False

    @classmethod
    def from_env(cls) -> NotifyConfig:
        return cls(
            slack_webhook_url=os.environ.get("SLACK_WEBHOOK_URL", "").strip(),
            gmail_user=os.environ.get("GMAIL_USER", "").strip(),
            gmail_app_password=os.environ.get("GMAIL_APP_PASSWORD", "").strip(),
            gmail_to=os.environ.get("GMAIL_TO", os.environ.get("GMAIL_USER", "")).strip(),
            dry_run=os.environ.get("NOTIFY_DRY_RUN", "").lower() in {"1", "true", "yes"},
        )
