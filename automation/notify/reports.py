"""High-level notification/report dispatch for required CI events."""

from __future__ import annotations

from typing import Any

from automation.agent_runner import run_agent
from automation.config import NotifyConfig
from automation.notify.gmail import send_gmail
from automation.notify.slack import send_slack
from automation.redact import redact


class NotificationService:
    def __init__(self, config: NotifyConfig | None = None, *, use_llm: bool = True):
        self.config = config or NotifyConfig.from_env()
        self.use_llm = use_llm

    def dispatch(self, event_type: str, context: dict[str, Any]) -> dict[str, Any]:
        context = {**context, "event_type": event_type}
        if self.use_llm:
            try:
                drafted = run_agent("notification_reporting", context).output
            except Exception:
                drafted = self._template(event_type, context)
        else:
            drafted = self._template(event_type, context)

        slack_text = drafted.get("slack_message") or self._template(event_type, context)["slack_message"]
        email_subject = drafted.get("email_subject") or f"[{event_type}] CI report"
        email_body = drafted.get("email_body") or slack_text
        include_gmail = bool(drafted.get("include_gmail")) or event_type in {
            "failed_pr_report",
            "self_heal_report",
            "ci_success_report",
            "failed_jobs",
            "pr_opened",
            "agent_pr_opened",
            "self_heal_attempt",
        }

        slack_result = send_slack(
            self.config.slack_webhook_url,
            slack_text,
            dry_run=self.config.dry_run,
        )
        gmail_result = None
        if include_gmail:
            try:
                gmail_result = send_gmail(
                    user=self.config.gmail_user,
                    app_password=self.config.gmail_app_password,
                    to_addrs=self.config.gmail_to,
                    subject=email_subject,
                    body=email_body,
                    dry_run=self.config.dry_run,
                )
            except Exception as exc:
                gmail_result = {"ok": False, "error": str(exc)}
        return {
            "event_type": event_type,
            "slack": slack_result,
            "gmail": gmail_result,
            "draft": drafted,
        }

    def _template(self, event_type: str, ctx: dict[str, Any]) -> dict[str, Any]:
        pr_url = ctx.get("pr_url") or ""
        branch = ctx.get("branch") or ""
        author = ctx.get("author") or "unknown"
        agent = ctx.get("agent") or ""
        attempt = ctx.get("attempt")
        max_attempts = ctx.get("max_attempts") or 3
        failures = ctx.get("failures") or []
        risk = ctx.get("risk_level") or "unknown"

        if event_type in {"pr_opened", "agent_pr_opened"}:
            tag = "🤖 *Agent-raised PR*" if event_type == "agent_pr_opened" or ctx.get("agent_authored") else "PR opened"
            text = (
                f"{tag}\n"
                f"• PR: {pr_url}\n"
                f"• Branch: `{branch}`\n"
                f"• Author: {author}" + (f" / agent `{agent}`" if agent else "") + "\n"
                f"• Risk: {risk}\n"
                f"• Checks: {ctx.get('checks_status', 'pending')}"
            )
            return {
                "event_type": event_type,
                "severity": "info",
                "slack_message": text,
                "email_subject": f"PR opened: {ctx.get('pr_title') or branch}",
                "email_body": text,
                "include_gmail": True,
            }

        if event_type == "ci_success_report":
            jobs = ctx.get("jobs") or {}
            job_lines = "\n".join(f"  - {name}: `{status}`" for name, status in jobs.items()) or "  - (n/a)"
            text = (
                f"✅ *CI Success Report*\n"
                f"• Branch: `{branch}`\n"
                f"• Author: {author}\n"
                f"• PR: {pr_url or '_n/a_'}\n"
                f"• Run: {ctx.get('run_url', '')}\n"
                f"• Title/commit: {ctx.get('pr_title') or '_n/a_'}\n"
                f"• Jobs:\n{job_lines}\n"
                f"• Agents: roster showcase ran; heal idle (no failures)"
            )
            return {
                "event_type": event_type,
                "severity": "info",
                "slack_message": text,
                "email_subject": f"[CI Success] {branch or 'repo'}",
                "email_body": text,
                "include_gmail": True,
            }

        if event_type == "failed_jobs":
            jobs = ctx.get("jobs") or {}
            job_lines = "\n".join(f"  - {name}: `{status}`" for name, status in jobs.items()) or "  - (n/a)"
            text = (
                f"❌ *CI Failure Report*\n"
                f"• Branch: `{branch}`\n"
                f"• Author: {author}\n"
                f"• PR: {pr_url or '_n/a_'}\n"
                f"• Failures: {', '.join(failures) or 'unknown'}\n"
                f"• Jobs:\n{job_lines}\n"
                f"• Run: {ctx.get('run_url', '')}\n"
                f"• Next: Self-heal workflow will triage + open/update a fix PR"
            )
            return {
                "event_type": event_type,
                "severity": "error",
                "slack_message": text,
                "email_subject": f"[CI Failed] {branch or 'repo'}",
                "email_body": text,
                "include_gmail": True,
            }

        if event_type == "self_heal_attempt":
            text = (
                f"🩹 Self-heal attempt {attempt}/{max_attempts}\n"
                f"• Agent: `{agent or 'self_healing_patch'}`\n"
                f"• Branch: `{branch}`\n"
                f"• Status: {ctx.get('heal_status', 'running')}\n"
                f"• PR: {pr_url}"
            )
            return {
                "event_type": event_type,
                "severity": "warning",
                "slack_message": text,
                "email_subject": f"Self-heal {attempt}/{max_attempts} on {branch}",
                "email_body": text,
                "include_gmail": False,
            }

        if event_type == "self_heal_report":
            status = ctx.get("heal_status") or "unknown"
            triage = ctx.get("triage") or {}
            actions = ctx.get("actions") or []
            files = ctx.get("files_changed") or []
            before = ctx.get("failed_before") or []
            after = ctx.get("failures") or []
            rationale = redact(str(ctx.get("fixed_summary") or ctx.get("rationale") or ""))
            commit_message = ctx.get("commit_message") or ""
            lines = [
                f"{'✅' if status == 'success' else '⚠️'} *Self-Heal Report* ({attempt}/{max_attempts})",
                "",
                "*What happened*",
                f"• Initial failed checks: {', '.join(before) or 'unknown'}",
                f"• Triage classification: `{triage.get('classification', 'n/a')}`",
                f"• Root cause: {redact(str(triage.get('root_cause') or 'n/a'))}",
                f"• Transient?: {triage.get('transient', False)}",
                "",
                "*What the agent did*",
                f"• Agent: `{agent or 'self_healing_patch'}`",
                f"• Rationale: {rationale or 'n/a'}",
                f"• Commit: `{commit_message}`" if commit_message else "• Commit: _none_",
                f"• Files touched: {', '.join(f'`{f}`' for f in files) or '_none_'}",
            ]
            if actions:
                lines.append("• Actions:")
                for a in actions:
                    lines.append(f"  - {redact(str(a))}")
            lines += [
                "",
                "*Verification*",
                f"• Heal status: `{status}`",
                f"• Gates after heal: {'PASS' if status == 'success' else 'FAIL'}",
                f"• Remaining failures: {', '.join(after) or 'none'}",
                f"• Risk: {risk}",
                "",
                f"• Branch: `{branch}`",
                f"• PR: {pr_url or '_n/a_'}",
                f"• CI run: {ctx.get('run_url') or '_n/a_'}",
                f"• Next action: {'human review of agent PR (do not auto-merge)' if status == 'success' else 'retry/heal or human intervention'}",
            ]
            text = "\n".join(lines)
            return {
                "event_type": event_type,
                "severity": "info" if status == "success" else "warning",
                "slack_message": text,
                "email_subject": f"[Self-Heal {status}] {branch or ctx.get('pr_title') or 'CI'} ({attempt}/{max_attempts})",
                "email_body": text,
                "include_gmail": True,
            }

        if event_type == "security_auto_healed":
            text = (
                f"🛡️ Security finding auto-healed\n"
                f"• Branch: `{branch}`\n"
                f"• Fixed: {redact(str(ctx.get('fixed_summary', '')))}\n"
                f"• Remaining risk: {risk}\n"
                f"• Verification: {ctx.get('verification', 'pending')}\n"
                f"• PR: {pr_url}"
            )
            return {
                "event_type": event_type,
                "severity": "warning",
                "slack_message": text,
                "email_subject": f"Security auto-healed on {branch}",
                "email_body": text,
                "include_gmail": False,
            }

        # failed_pr_report
        text = (
            f"🚨 *Failed PR Report*\n"
            f"• Title: {ctx.get('pr_title', '')}\n"
            f"• URL: {pr_url}\n"
            f"• Branch: `{branch}`\n"
            f"• Owner: {ctx.get('owner', author)}\n"
            f"• Failing jobs: {', '.join(failures) or 'unknown'}\n"
            f"• Self-heal attempts: {attempt}/{max_attempts}\n"
            f"• Last error: {redact(str(ctx.get('last_error', '')))}\n"
            f"• Files changed: {', '.join(ctx.get('files_changed') or [])}\n"
            f"• Next action: human review required (do not merge)"
        )
        return {
            "event_type": "failed_pr_report",
            "severity": "critical",
            "slack_message": text,
            "email_subject": f"[Failed PR] {ctx.get('pr_title') or branch}",
            "email_body": text,
            "include_gmail": True,
        }
