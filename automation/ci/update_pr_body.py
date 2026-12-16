#!/usr/bin/env python3
"""Build or update a standards-compliant PR description with self-heal log."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

TEMPLATE = """## Summary
{summary}

## Linked Issue / Trigger
{trigger}

## Changes & Self-Healing Log
{heal_log}

## Verification (Tests, Security, Evals)
{verification}

## Rollback & Risk Notes
{risk}
"""


def render_pr_body(
    *,
    summary: str,
    trigger: str,
    heal_entries: list[str] | None = None,
    verification: str = "_Pending CI_",
    risk: str = "_TBD_",
) -> str:
    heal_log = "\n".join(f"- {e}" for e in (heal_entries or [])) or "- _No self-healing yet_"
    return TEMPLATE.format(
        summary=summary.strip() or "_TBD_",
        trigger=trigger.strip() or "_N/A_",
        heal_log=heal_log,
        verification=verification.strip() or "_Pending CI_",
        risk=risk.strip() or "_TBD_",
    )


def append_heal_entry(body: str, entry: str) -> str:
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    line = f"- `{stamp}` {entry}"
    marker = "## Changes & Self-Healing Log"
    if marker not in body:
        return render_pr_body(summary="_see prior_", trigger="_see prior_", heal_entries=[entry])
    before, rest = body.split(marker, 1)
    # rest starts with newline then content until next ##
    parts = rest.split("\n## ", 1)
    section = parts[0]
    after = ("\n## " + parts[1]) if len(parts) == 2 else ""
    if "_No self-healing yet_" in section:
        section = section.replace("- _No self-healing yet_", line)
    else:
        section = section.rstrip() + "\n" + line + "\n"
    return before + marker + section + after


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", default="")
    parser.add_argument("--trigger", default="")
    parser.add_argument("--verification", default="_Pending CI_")
    parser.add_argument("--risk", default="_TBD_")
    parser.add_argument("--append-heal", default="")
    parser.add_argument("--body-file", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    if args.body_file and args.body_file.exists() and args.append_heal:
        body = append_heal_entry(args.body_file.read_text(encoding="utf-8"), args.append_heal)
    else:
        body = render_pr_body(
            summary=args.summary,
            trigger=args.trigger,
            heal_entries=[args.append_heal] if args.append_heal else None,
            verification=args.verification,
            risk=args.risk,
        )

    if args.out:
        args.out.write_text(body, encoding="utf-8")
    print(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
