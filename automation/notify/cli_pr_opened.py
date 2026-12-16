#!/usr/bin/env python3
"""Notify Slack (and optionally Gmail) that a PR was opened / agent-raised."""

from __future__ import annotations

import argparse
import json

from automation.notify.reports import NotificationService


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr-url", required=True)
    parser.add_argument("--pr-title", default="")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--author", default="")
    parser.add_argument("--agent", default="")
    parser.add_argument("--agent-authored", action="store_true")
    parser.add_argument("--risk", default="unknown")
    parser.add_argument("--checks-status", default="pending")
    args = parser.parse_args()

    event = "agent_pr_opened" if args.agent_authored or args.agent else "pr_opened"
    result = NotificationService(use_llm=False).dispatch(
        event,
        {
            "pr_url": args.pr_url,
            "pr_title": args.pr_title,
            "branch": args.branch,
            "author": args.author,
            "agent": args.agent,
            "agent_authored": args.agent_authored or bool(args.agent),
            "risk_level": args.risk,
            "checks_status": args.checks_status,
        },
    )
    print(json.dumps(result, indent=2))
    return 0 if result.get("slack", {}).get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
