# Agentic CI/CD layout

Full design + diagrams: [`AGENTIC_CI_ARCHITECTURE.md`](./AGENTIC_CI_ARCHITECTURE.md).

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
  AGENTIC_CI_ARCHITECTURE.md
```

## Agent roster (12)

1. `issue_triage`
2. `branch_pr_hygiene`
3. `test_reproduction`
4. `implementation`
5. `lint_type_fix`
6. `code_quality_critic`
7. `security_dependency`
8. `llm_eval`
9. `ci_failure_triage`
10. `self_healing_patch`
11. `release_merge_readiness`
12. `notification_reporting`

## Local commands

```bash
uv sync --all-groups
uv run python -m automation.ci.validate_branch --branch feat/demo
uv run python -m automation.ci.run_gates
uv run python -m evals.runner
NOTIFY_DRY_RUN=1 AGENT_DRY_RUN=1 uv run python -m automation.ci.heal --attempt 1 --dry-run
```
