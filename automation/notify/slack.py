"""Slack incoming webhook adapter."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from automation.redact import redact


def send_slack(webhook_url: str, text: str, *, dry_run: bool = False) -> dict:
    payload = {"text": redact(text, max_chars=3500)}
    if dry_run or not webhook_url:
        return {"ok": True, "dry_run": True, "payload": payload}
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return {"ok": True, "status": resp.status}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code, "error": str(exc)}
    except urllib.error.URLError as exc:
        return {"ok": False, "error": str(exc.reason)}
