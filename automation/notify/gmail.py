"""Gmail SMTP adapter (App Password required — not your normal Gmail password)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from automation.redact import redact


def _normalize_app_password(password: str) -> str:
    # Google shows App Passwords as "abcd efgh ijkl mnop" — SMTP wants no spaces.
    return "".join((password or "").split())


def _looks_like_app_password(password: str) -> bool:
    # App passwords are 16 alphanumeric chars (after removing spaces).
    cleaned = _normalize_app_password(password)
    return len(cleaned) == 16 and cleaned.isalnum()


def send_gmail(
    *,
    user: str,
    app_password: str,
    to_addrs: str,
    subject: str,
    body: str,
    dry_run: bool = False,
) -> dict:
    subject = redact(subject, max_chars=200)
    body = redact(body, max_chars=20_000)
    user = (user or "").strip()
    to_addrs = (to_addrs or "").strip()
    app_password = _normalize_app_password(app_password)

    if dry_run or not user or not app_password or not to_addrs:
        return {
            "ok": True,
            "dry_run": True,
            "to": to_addrs,
            "subject": subject,
        }

    if not _looks_like_app_password(app_password):
        return {
            "ok": False,
            "error": (
                "GMAIL_APP_PASSWORD must be a 16-character Google App Password "
                "(letters/numbers only), not your normal Gmail password. "
                "Create one at https://myaccount.google.com/apppasswords "
                "after enabling 2-Step Verification."
            ),
        }

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to_addrs
    msg["Subject"] = subject
    msg.set_content(body)

    last_error: Exception | None = None

    # Prefer STARTTLS on 587; fall back to SSL on 465.
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(user, app_password)
            smtp.send_message(msg)
        return {"ok": True, "to": to_addrs, "subject": subject, "via": "587/starttls"}
    except Exception as exc:  # noqa: BLE001 — try alternate transport
        last_error = exc

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
            smtp.login(user, app_password)
            smtp.send_message(msg)
        return {"ok": True, "to": to_addrs, "subject": subject, "via": "465/ssl"}
    except Exception as exc:  # noqa: BLE001 — return structured failure
        last_error = exc

    return {
        "ok": False,
        "error": (
            f"Gmail SMTP failed: {last_error}. "
            "Confirm 2-Step Verification is on and GMAIL_APP_PASSWORD is a fresh App Password "
            "from https://myaccount.google.com/apppasswords"
        ),
    }
