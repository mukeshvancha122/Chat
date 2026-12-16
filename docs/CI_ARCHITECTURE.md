# Agentic CI/CD architecture

How this repo runs **deterministic CI gates**, showcases **specialized OpenAI agents as first-class GitHub Actions jobs**, and **self-heals failed runs** by opening a human-reviewed fix PR — with Slack/Gmail reports on success and failure.

Agents assist. Gates decide. Nothing merges itself.

---

## Goals

| Goal | How we enforce it |
|---|---|
| CI must be trustworthy | Ruff, pytest, pip-audit, evals are plain shell + Python — not LLM judgment |
| Agents must be visible | All 12 agents appear as named `Agent: …` jobs in CI and/or Self-heal |
| Failures become PRs | `Self-heal` workflow pushes `fix/<sha>-self-heal` and opens a PR |
| Bounded autonomy | Max 3 heal attempts, path allowlist, no auto-merge, no self-approve |
| Humans stay in the loop | Email/Slack on fail, heal, PR open, and success |

---

## System overview

```mermaid
flowchart TB
  subgraph trigger [Triggers]
    push[push to main]
    pr[pull_request]
    dispatch[workflow_dispatch]
  end

  subgraph ci [CI workflow]
    hygiene[Branch and PR hygiene]
    quality[Quality - ruff]
    test[Test - pytest]
    security[Security - pip-audit]
    evals[Evals - golden]
    roster[Agent: roster showcase]
    early[Agents early: issue_triage / branch_pr_hygiene / code_quality_critic]
    after[Agents after gates: security_dependency / llm_eval / release_merge_readiness]
    fail[Agents on failure: triage / patch preview / lint / tests / implementation]
    notify[Agent: notification_reporting]
  end

  subgraph heal [Self-heal workflow]
    advisory[Advisory agent matrix]
    resolve[Resolve target branch or create fix branch]
    agents[triage → specialist patch → critic → readiness]
    gates[Re-run deterministic gates]
    pushFix[Push heal commit]
    openPr[Open agent-authored PR]
    report[Detailed Gmail / Slack self-heal report]
  end

  push --> ci
  pr --> ci
  dispatch --> ci

  hygiene --> notify
  quality --> notify
  test --> notify
  security --> notify
  evals --> notify
  roster -.-> ci
  early -.-> ci

  ci -->|always| after
  ci -->|always| notify
  ci -->|on failure| fail
  ci -->|workflow_run conclusion=failure| heal

  heal --> advisory
  resolve --> agents --> gates --> pushFix --> openPr --> report
```

---

## Workflows

### 1. `CI` (`.github/workflows/ci.yml`)

Runs on every push to `main`, every PR, and manual dispatch.

```mermaid
flowchart LR
  subgraph parallel [Parallel gates]
    H[hygiene]
    Q[quality]
    T[test]
    S[security]
    E[evals]
    R[Agent: roster]
  end

  parallel --> N[Agent: notification_reporting]
  parallel -->|any gate failed| P[Agent: ci_failure_triage preview]
  N -->|Gmail + Slack| Out[Inbox]
```

**Deterministic jobs (pass/fail owners)**

| Job | What it runs |
|---|---|
| Branch & PR hygiene | Branch name regex + PR body contract (PR events only) |
| Quality | `ruff check` on `src`, `tests`, `automation` |
| Test | `pytest` + `uv build` |
| Security | `pip-audit` (currently soft-fail / warning for known transitive vulns) |
| Evals | `evals.runner` golden cases |

**Agent jobs (assist / report only)**

| Job | Role |
|---|---|
| `Agent: roster showcase` | Prints the 12-agent roster so Actions UI shows agents as jobs |
| `Agent: notification_reporting` | Always runs; emails success **or** failure |
| `Agent: ci_failure_triage (preview)` | On failure only; drafts triage JSON before Self-heal |

Artifacts (`reports/*.txt`, junit, pip-audit JSON) are uploaded so Self-heal can download evidence.

### 2. `Self-heal` (`.github/workflows/heal.yml`)

Triggered when a **CI** run completes with `failure` (or manual dispatch).

```mermaid
sequenceDiagram
  participant CI as CI workflow
  participant SH as Self-heal
  participant OA as OpenAI agents
  participant GH as GitHub
  participant Mail as Gmail

  CI->>SH: workflow_run (failure)
  SH->>SH: Resolve mode (PR branch vs push/main)
  alt push failure on main
    SH->>GH: checkout SHA, create fix/shortsha-self-heal
  else PR failure
    SH->>GH: checkout PR head, count prior heal commits
  end
  SH->>SH: Download CI artifacts + live gates
  SH->>OA: ci_failure_triage
  OA-->>SH: classification, root cause, recommended agent
  SH->>OA: self_healing_patch
  OA-->>SH: patches JSON (allowlisted paths)
  SH->>SH: apply_patches + size guard + optional deterministic fallback
  SH->>SH: git commit
  SH->>SH: run_gates again
  SH->>Mail: self_heal_report
  SH->>GH: push branch (only if commits ahead)
  alt create_pr mode
    SH->>GH: gh pr create
    SH->>Mail: agent_pr_opened email
  else existing PR
    SH->>GH: gh pr edit body (heal log)
  end
```

**Modes**

| CI event | Self-heal behavior |
|---|---|
| Failed push (e.g. `main`) | Create `fix/<7-char-sha>-self-heal`, push fix, **open a new PR** |
| Failed pull_request | Push heal commits onto the PR branch (max 3), update PR body |
| Exhausted attempts | Escalate + `failed_pr_report` email; stop |

**Hard limits**

- Max **3** heal attempts per PR (counted via commit messages).
- Path allowlist: `src/`, `tests/`, `automation/`, `evals/`, `pyproject.toml`, `uv.lock`.
- Destructive full-file stubs rejected (new content ≪ existing file size).
- Known demo regression falls back to a **1-line deterministic fix** if the LLM stubs the file twice.
- **Never merges.** Humans review the PR.

---

## Agent runtime

```mermaid
flowchart TB
  caller[Caller: CI job or heal.py] --> runner[automation/agent_runner.py]
  runner --> roster[agents/roster.json]
  runner --> prompt[agents/prompts/agent_id.md]
  runner --> schema[agents/schemas/agent_id.json]
  runner --> openai[OpenAI Responses API<br/>JSON schema enforced]
  openai --> validate[Validate against schema]
  validate --> out[Structured output]
```

Every agent call:

1. Loads prompt + JSON schema for `agent_id`
2. Sends a structured request (budget / timeout / retries)
3. Returns **schema-validated JSON only** — no free-form “vibes”

Dry-run stubs exist when `AGENT_DRY_RUN=1` / missing key for local testing.

### Roster (12) — all hooked

| # | Agent id | Where it runs |
|---|---|---|
| 1 | `issue_triage` | CI early job + Self-heal advisory |
| 2 | `branch_pr_hygiene` | CI on PRs + Self-heal advisory (gates still deterministic) |
| 3 | `test_reproduction` | CI on test failure + Self-heal advisory / optional patcher |
| 4 | `implementation` | CI on quality/test failure + Self-heal advisory / optional patcher |
| 5 | `lint_type_fix` | CI on quality failure + Self-heal advisory / optional patcher |
| 6 | `code_quality_critic` | CI early job + after heal patch |
| 7 | `security_dependency` | CI after security gate + Self-heal advisory / optional patcher |
| 8 | `llm_eval` | CI after evals gate + Self-heal advisory |
| 9 | `ci_failure_triage` | CI on failure + Self-heal loop (required) |
| 10 | `self_healing_patch` | CI failure preview + Self-heal default patcher |
| 11 | `release_merge_readiness` | CI after gates + after heal patch |
| 12 | `notification_reporting` | Every CI run + heal / PR-opened emails |

Shared runner: `automation/ci/run_agent_job.py`. Agents advise or heal under allowlists — they never override green/red gates and never auto-merge.

---

## Patch pipeline (safety)

```mermaid
flowchart LR
  patch[Agent patches JSON] --> remap[Remap common wrong paths<br/>src/simple.py to src/rag/simple.py]
  remap --> allow[Allowlist check]
  allow --> size[Reject destructive stubs]
  size --> apply[Write files]
  apply --> commit[git commit]
  commit --> regate[run_gates]
  size -->|rejected twice| demo[Deterministic demo fix<br/>BROKEN_FOR_SELF_HEAL_DEMO]
  demo --> commit
```

Implementation: `automation/ci/patches.py`, `automation/ci/heal.py`, `automation/ci/run_gates.py`.

---

## Notifications

```mermaid
flowchart TB
  event[Event] --> svc[NotificationService]
  svc --> llm{OPENAI_API_KEY?}
  llm -->|yes| draft[notification_reporting agent draft]
  llm -->|no / error| tmpl[Deterministic templates]
  draft --> send
  tmpl --> send[send_slack + send_gmail]
  send --> slack[Slack webhook<br/>dry-run if unset]
  send --> gmail[Gmail SMTP<br/>App Password on 587 STARTTLS]
```

**Always emailed (forced `include_gmail`)**

- `failed_jobs` — CI failure
- `ci_success_report` — CI success
- `self_heal_report` / `self_heal_attempt` — heal details
- `failed_pr_report` — heal exhausted
- `pr_opened` / `agent_pr_opened` — agent raised a PR

Secrets: `OPENAI_API_KEY`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`, `GMAIL_TO`, optional `SLACK_WEBHOOK_URL`.

---

## Repo layout (automation)

```text
.github/workflows/
  ci.yml                 # Gates + visible agent jobs + always-on email
  heal.yml               # Bounded self-heal → push → open PR
automation/
  agent_runner.py        # Schema-validated OpenAI runner
  agents/
    roster.json
    prompts/*.md
    schemas/*.json
  notify/                # Slack, Gmail, report dispatch
  ci/
    heal.py              # Triage → patch → re-gate → notify
    patches.py           # Allowlist + remap + size guard
    run_gates.py         # Deterministic gate runner
    validate_*.py        # Branch / PR contract
evals/                   # Golden eval gate
docs/
  AGENTIC_CI_ARCHITECTURE.md   # this file
  AGENTIC_CI_LAYOUT.md
  BRANCH_PROTECTION.md
```

---

## End-to-end demo path (what we proved)

1. Intentionally break `condense_question` on `main` (`[BROKEN_FOR_SELF_HEAL_DEMO]`).
2. **CI** fails Test; Security soft-warns; agent jobs still run; **failure email** sends.
3. **Self-heal** starts, triage + patch agents run, destructive stubs rejected, deterministic 1-line fix applied, gates go green.
4. Branch `fix/<sha>-self-heal` pushed; **PR opened** by Actions; **PR-opened email** sends.
5. CI on the fix branch goes green; **success email** sends.
6. Human reviews/merges — agents never approve or merge.

---

## GitHub settings required

See [`BRANCH_PROTECTION.md`](./BRANCH_PROTECTION.md).

Minimum for agent-opened PRs:

1. Actions → Workflow permissions → **Read and write**
2. Enable **Allow GitHub Actions to create and approve pull requests**
3. Do **not** let bots bypass required reviews on `main`

---

## Design principles (short)

1. **Deterministic gates own the truth.** LLMs do not decide green/red.
2. **Agents are jobs, not magic.** If you can’t see them in Actions, they don’t count.
3. **Heal opens PRs; humans merge.** Autonomy with a seatbelt.
4. **Email on success too.** Silence is not a signal.
5. **Fail closed on scope.** Wrong paths and stub rewrites never land.
