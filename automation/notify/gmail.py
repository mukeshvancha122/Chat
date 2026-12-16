"""Gmail SMTP adapter (App Password)."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from automation.redact import redact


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
    if dry_run or not user or not app_password or not to_addrs:
        return {
            "ok": True,
            "dry_run": True,
            "to": to_addrs,
            "subject": subject,
        }

    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = to_addrs
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(user, app_password)
        smtp.send_message(msg)
    return {"ok": True, "to": to_addrs, "subject": subject}
