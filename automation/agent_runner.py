"""Structured OpenAI agent runner with schema validation, timeout, and retries."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from automation.config import (
    AGENT_MAX_OUTPUT_TOKENS,
    AGENT_MAX_RETRIES,
    AGENT_TIMEOUT_S,
    DEFAULT_MODEL,
    TOKEN_BUDGET_PER_RUN,
)
from automation.redact import redact

SCHEMAS_DIR = Path(__file__).resolve().parent / "agents" / "schemas"
PROMPTS_DIR = Path(__file__).resolve().parent / "agents" / "prompts"
ROSTER_PATH = Path(__file__).resolve().parent / "agents" / "roster.json"


@dataclass
class RunBudget:
    tokens_used: int = 0
    calls: int = 0
    limit: int = TOKEN_BUDGET_PER_RUN

    def charge(self, usage: int) -> None:
        self.tokens_used += usage
        self.calls += 1
        if self.tokens_used > self.limit:
            raise RuntimeError(f"Token budget exceeded: {self.tokens_used}/{self.limit}")


@dataclass
class AgentResult:
    agent_id: str
    output: dict[str, Any]
    raw_text: str
    model: str
    attempts: int
    usage_tokens: int = 0
    meta: dict[str, Any] = field(default_factory=dict)


def load_roster() -> dict[str, Any]:
    return json.loads(ROSTER_PATH.read_text(encoding="utf-8"))


def load_schema(agent_id: str) -> dict[str, Any]:
    path = SCHEMAS_DIR / f"{agent_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Missing schema for agent '{agent_id}': {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_prompt(agent_id: str) -> str:
    path = PROMPTS_DIR / f"{agent_id}.md"
    if not path.exists():
        raise FileNotFoundError(f"Missing prompt for agent '{agent_id}': {path}")
    return path.read_text(encoding="utf-8")


def _validate(instance: dict[str, Any], schema: dict[str, Any]) -> None:
    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("jsonschema is required: uv sync --group devops") from exc
    jsonschema.validate(instance=instance, schema=schema)


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def run_agent(
    agent_id: str,
    user_payload: dict[str, Any] | str,
    *,
    model: str | None = None,
    budget: RunBudget | None = None,
    dry_run: bool = False,
) -> AgentResult:
    """Invoke one specialized agent and return schema-validated JSON."""
    roster = load_roster()
    if agent_id not in roster["agents"]:
        raise KeyError(f"Unknown agent_id: {agent_id}")

    schema = load_schema(agent_id)
    system = load_prompt(agent_id)
    model_name = model or roster["agents"][agent_id].get("model") or DEFAULT_MODEL
    budget = budget or RunBudget()

    if isinstance(user_payload, dict):
        user_text = json.dumps(user_payload, indent=2)
    else:
        user_text = user_payload
    user_text = redact(user_text, max_chars=60_000)
    system = redact(system)

    if dry_run or os.environ.get("AGENT_DRY_RUN", "").lower() in {"1", "true", "yes"}:
        stub = _dry_run_stub(agent_id, schema)
        return AgentResult(
            agent_id=agent_id,
            output=stub,
            raw_text=json.dumps(stub),
            model=model_name,
            attempts=0,
            usage_tokens=0,
            meta={"dry_run": True},
        )

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is required to run agents")

    from openai import OpenAI

    client = OpenAI(api_key=api_key, timeout=AGENT_TIMEOUT_S)
    last_error: Exception | None = None
    raw = ""
    usage = 0

    for attempt in range(1, AGENT_MAX_RETRIES + 2):
        try:
            response = client.chat.completions.create(
                model=model_name,
                temperature=0,
                max_tokens=AGENT_MAX_OUTPUT_TOKENS,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": agent_id,
                        "strict": True,
                        "schema": _ensure_strict(schema),
                    },
                },
                messages=[
                    {
                        "role": "system",
                        "content": (
                            system
                            + "\n\nYou MUST respond with a single JSON object matching the schema. "
                            "No markdown fences, no commentary."
                        ),
                    },
                    {"role": "user", "content": user_text},
                ],
            )
            raw = response.choices[0].message.content or "{}"
            usage = int(getattr(response.usage, "total_tokens", 0) or 0)
            budget.charge(usage)
            parsed = _extract_json(raw)
            _validate(parsed, schema)
            return AgentResult(
                agent_id=agent_id,
                output=parsed,
                raw_text=raw,
                model=model_name,
                attempts=attempt,
                usage_tokens=usage,
            )
        except Exception as exc:
            last_error = exc
            time.sleep(min(2 ** attempt, 8))

    raise RuntimeError(f"Agent {agent_id} failed after retries: {last_error}")


def _ensure_strict(schema: dict[str, Any]) -> dict[str, Any]:
    """OpenAI strict mode requires additionalProperties:false on objects."""
    schema = json.loads(json.dumps(schema))

    def walk(node: Any) -> None:
        if not isinstance(node, dict):
            return
        if node.get("type") == "object":
            node.setdefault("additionalProperties", False)
            props = node.get("properties") or {}
            if "required" not in node:
                node["required"] = list(props.keys())
            for child in props.values():
                walk(child)
        if node.get("type") == "array" and "items" in node:
            walk(node["items"])
        for key in ("anyOf", "oneOf", "allOf"):
            if key in node:
                for child in node[key]:
                    walk(child)

    walk(schema)
    return schema


def _dry_run_stub(agent_id: str, schema: dict[str, Any]) -> dict[str, Any]:
    """Minimal valid-ish stub for local dry-runs without API calls."""
    props = schema.get("properties") or {}
    out: dict[str, Any] = {}
    for key, prop in props.items():
        t = prop.get("type")
        if t == "string":
            out[key] = prop.get("default") or f"dry-run-{key}"
        elif t == "integer" or t == "number":
            out[key] = 0
        elif t == "boolean":
            out[key] = False
        elif t == "array":
            out[key] = []
        elif t == "object":
            out[key] = {}
        else:
            out[key] = None
    if agent_id == "self_healing_patch":
        out.update(
            {
                "should_patch": False,
                "rationale": "dry-run",
                "patches": [],
                "commit_message": "chore: dry-run heal",
                "risk_level": "low",
                "security_finding_fixed": False,
            }
        )
    if agent_id == "ci_failure_triage":
        out.update(
            {
                "classification": "real_failure",
                "root_cause": "dry-run",
                "failed_checks": [],
                "recommended_agent": "self_healing_patch",
                "transient": False,
                "summary": "dry-run triage",
            }
        )
    if agent_id == "notification_reporting":
        out.update(
            {
                "event_type": "failed_jobs",
                "severity": "info",
                "slack_message": "dry-run",
                "email_subject": "dry-run",
                "email_body": "dry-run",
                "include_gmail": False,
            }
        )
    return out
