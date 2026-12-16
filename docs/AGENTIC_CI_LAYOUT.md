# Agentic CI/CD layout

Full design + diagrams: [`CI_ARCHITECTURE.md`](./CI_ARCHITECTURE.md).

```text
.github/
  workflows/
    ci.yml              # Deterministic gates + failure notify
    heal.yml            # Bounded OpenAI self-heal on PR CI failure
  PULL_REQUEST_TEMPLATE.md
automation/
  config.py             # Caps, branch regex, path allowlist
  redact.py             # Secret/PII redaction
  agent_runner.py       # OpenAI JSON-schema agent runner
  agents/
    roster.json         # 12 specialized agents
    prompts/*.md
    schemas/*.json
  notify/
    slack.py / gmail.py / reports.py
  ci/
    validate_branch.py
    validate_pr.py
    update_pr_body.py
    run_gates.py
    patches.py
    heal.py             # Triage → patch → re-gate → notify
evals/
  golden/cases.json
  runner.py             # Deterministic eval gate
docs/
  BRANCH_PROTECTION.md
  AGENTIC_CI_LAYOUT.md
  CI_ARCHITECTURE.md
```

## Agent roster (12) — all hooked

| Agent | CI | Self-heal |
|---|---|---|
| `issue_triage` | early advisory job | advisory job |
| `branch_pr_hygiene` | PR advisory job | advisory job |
| `test_reproduction` | on test failure | advisory + may be selected to patch |
| `implementation` | on quality/test failure | advisory + may be selected to patch |
| `lint_type_fix` | on quality failure | advisory + may be selected to patch |
| `code_quality_critic` | early advisory job | after patch in heal loop |
| `security_dependency` | after security gate | advisory + may be selected to patch |
| `llm_eval` | after evals gate | advisory job |
| `ci_failure_triage` | on any gate failure | heal loop (required) |
| `self_healing_patch` | failure preview | heal loop default patcher |
| `release_merge_readiness` | after gates | after patch in heal loop |
| `notification_reporting` | every CI run (email) | heal + PR-opened emails |

CLI helper: `uv run python -m automation.ci.run_agent_job --agent <id>`

## Local commands

```bash
uv sync --all-groups
uv run python -m automation.ci.validate_branch --branch feat/demo
uv run python -m automation.ci.run_gates
uv run python -m evals.runner
AGENT_DRY_RUN=1 uv run python -m automation.ci.run_agent_job --agent ci_failure_triage
NOTIFY_DRY_RUN=1 AGENT_DRY_RUN=1 uv run python -m automation.ci.heal --attempt 1 --dry-run
```
