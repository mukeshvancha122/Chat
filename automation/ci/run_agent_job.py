#!/usr/bin/env python3
"""Run one specialized agent as a CI/heal advisory job and write JSON reports.

Agents never override deterministic gates. Missing OPENAI_API_KEY skips live calls.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

from automation.agent_runner import run_agent
from automation.config import ROOT


def _read_reports(reports_dir: Path, limit: int = 12_000) -> str:
    if not reports_dir.exists():
        return ""
    chunks: list[str] = []
    for path in sorted(reports_dir.rglob("*")):
        if path.is_file() and path.suffix in {".txt", ".json", ".xml", ".md"}:
            chunks.append(f"## {path.name}\n{path.read_text(encoding='utf-8', errors='replace')[:limit]}")
    return "\n\n".join(chunks)[:50_000]


def _git_diff(max_chars: int = 20_000) -> str:
    try:
        base = os.environ.get("GITHUB_BASE_REF") or "origin/main"
        # Prefer merge-base diff on PRs; fall back to HEAD~1 / unstaged.
        cmds = [
            ["git", "diff", f"{base}...HEAD"],
            ["git", "diff", "HEAD~1...HEAD"],
            ["git", "diff"],
        ]
        for cmd in cmds:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
            text = (proc.stdout or "").strip()
            if text:
                return text[:max_chars]
    except Exception:
        pass
    return ""


def _failed_checks_from_env() -> list[str]:
    mapping = {
        "hygiene": os.environ.get("HYGIENE", ""),
        "quality": os.environ.get("QUALITY", ""),
        "test": os.environ.get("TEST", ""),
        "security": os.environ.get("SECURITY", ""),
        "evals": os.environ.get("EVALS", ""),
    }
    return [k for k, v in mapping.items() if v == "failure"]


def build_payload(agent_id: str, reports_dir: Path) -> dict:
    evidence = _read_reports(reports_dir)
    failed = _failed_checks_from_env()
    branch = os.environ.get("GITHUB_HEAD_REF") or os.environ.get("GITHUB_REF_NAME") or ""
    pr_title = os.environ.get("PR_TITLE") or os.environ.get("GITHUB_EVENT_HEAD_COMMIT_MESSAGE") or ""
    pr_body = os.environ.get("PR_BODY") or ""
    pr_url = os.environ.get("PR_URL") or ""
    author = os.environ.get("GITHUB_ACTOR") or ""
    run_url = os.environ.get("RUN_URL") or ""
    jobs = {
        "hygiene": os.environ.get("HYGIENE", "unknown"),
        "quality": os.environ.get("QUALITY", "unknown"),
        "test": os.environ.get("TEST", "unknown"),
        "security": os.environ.get("SECURITY", "unknown"),
        "evals": os.environ.get("EVALS", "unknown"),
    }
    diff = _git_diff()

    if agent_id == "issue_triage":
        return {
            "issue_or_change": {
                "title": pr_title or f"Change on {branch}",
                "body": pr_body or evidence[:4000] or "CI/push change; triage for scope.",
                "author": author,
                "url": pr_url or run_url,
            },
            "repo_context": "Python RAG + agentic CI/CD repo",
            "instruction": "Scope this change as if opening an issue/PR. Suggest labels, priority, acceptance criteria.",
        }

    if agent_id == "branch_pr_hygiene":
        return {
            "branch_name": branch,
            "pr_title": pr_title,
            "pr_body": pr_body,
            "agent_authored": "self-heal" in branch or "ci-self-heal" in author,
            "instruction": "Validate naming/body against repo contract. List validation_errors; do not invent gates.",
        }

    if agent_id == "test_reproduction":
        return {
            "failed_checks": failed or ["test"],
            "evidence": evidence,
            "diff": diff,
            "instruction": (
                "Explain how to reproduce the failing tests. Propose minimal new/updated tests only if useful. "
                "Never weaken assertions. Advisory only — do not assume patches will be applied in this job."
            ),
        }

    if agent_id == "implementation":
        return {
            "failed_checks": failed,
            "evidence": evidence,
            "diff": diff,
            "instruction": (
                "Propose a minimal implementation fix for the CI failure. "
                "Prefer surgical edits under src/rag/. Advisory preview — Self-heal applies patches."
            ),
        }

    if agent_id == "lint_type_fix":
        return {
            "failed_checks": failed or ["quality"],
            "evidence": evidence,
            "instruction": (
                "Propose minimal ruff/format/type fixes for the quality failure. "
                "Advisory only in CI; Self-heal may apply later."
            ),
        }

    if agent_id == "code_quality_critic":
        return {
            "diff": diff or evidence[:8000],
            "failed_checks": failed,
            "instruction": "Review the diff for over-broad edits, risk, and quality. Verdict only — no patches.",
        }

    if agent_id == "security_dependency":
        return {
            "failed_checks": failed or ["security"],
            "evidence": evidence,
            "instruction": (
                "Interpret pip-audit / security evidence. List findings and optional allowlisted patches "
                "(pyproject.toml / uv.lock). Advisory in CI."
            ),
        }

    if agent_id == "llm_eval":
        return {
            "failed_checks": failed,
            "evidence": evidence,
            "instruction": (
                "Interpret golden eval results. Score vs threshold, list failed cases, recommend next steps. "
                "Deterministic evals already ran — you advise only."
            ),
        }

    if agent_id == "ci_failure_triage":
        return {
            "failed_checks": failed,
            "evidence": evidence,
            "attempt": int(os.environ.get("HEAL_ATTEMPT") or 0),
            "max_attempts": int(os.environ.get("MAX_HEAL_ATTEMPTS") or 3),
        }

    if agent_id == "self_healing_patch":
        return {
            "failed_checks": failed,
            "evidence": evidence,
            "attempt": int(os.environ.get("HEAL_ATTEMPT") or 0),
            "instruction": (
                "Preview a surgical patch for the failure. Prefer src/rag/simple.py for the demo break. "
                "Return FULL file contents on replace. This CI job does NOT apply patches — Self-heal does."
            ),
        }

    if agent_id == "release_merge_readiness":
        return {
            "jobs": jobs,
            "failed_checks": failed,
            "branch": branch,
            "pr_title": pr_title,
            "pr_url": pr_url,
            "checks_status": "failure" if failed else "success",
            "instruction": (
                "Decide merge readiness. Always require human approval. "
                "Agents must never auto-merge."
            ),
        }

    if agent_id == "notification_reporting":
        return {
            "event_type": "failed_jobs" if failed else "ci_success_report",
            "branch": branch,
            "pr_url": pr_url,
            "pr_title": pr_title,
            "author": author,
            "failures": failed,
            "run_url": run_url,
            "jobs": jobs,
            "checks_status": "failure" if failed else "success",
        }

    return {
        "agent_id": agent_id,
        "evidence": evidence,
        "failed_checks": failed,
        "diff": diff,
        "branch": branch,
        "pr_title": pr_title,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, help="Agent id from roster.json")
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--artifacts-dir", type=Path, default=Path("artifacts"))
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit non-zero if the agent call fails (default: advisory skip)",
    )
    args = parser.parse_args()

    reports = args.reports_dir
    reports.mkdir(parents=True, exist_ok=True)
    if args.artifacts_dir.exists():
        for path in args.artifacts_dir.rglob("*"):
            if path.is_file() and path.suffix in {".txt", ".json", ".xml", ".md"}:
                dest = reports / path.name
                if not dest.exists():
                    dest.write_text(path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")

    out_path = args.json_out or (reports / f"agent-{args.agent}.json")

    dry = os.environ.get("AGENT_DRY_RUN", "").lower() in {"1", "true", "yes"}
    if not dry and not os.environ.get("OPENAI_API_KEY", "").strip():
        payload = {"status": "skipped", "reason": "OPENAI_API_KEY missing", "agent": args.agent}
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps(payload, indent=2))
        return 0

    try:
        user_payload = build_payload(args.agent, reports)
        result = run_agent(args.agent, user_payload, dry_run=dry)
        payload = {
            "status": "ok",
            "agent": args.agent,
            "model": result.model,
            "usage_tokens": result.usage_tokens,
            "output": result.output,
        }
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps(payload, indent=2))
        return 0
    except Exception as exc:
        payload = {"status": "error", "agent": args.agent, "error": str(exc)}
        out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps(payload, indent=2))
        return 1 if args.fail_on_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
