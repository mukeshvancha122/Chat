# Branch protection / ruleset checklist

Configure these on `main` (Settings → Rules → Rulesets, or Branch protection).

## Required rules

1. **Restrict updates** to `main` (no direct force-push).
2. **Require a pull request before merging**
   - Require at least **1** approving review (code owners recommended).
   - Dismiss stale approvals on new commits.
   - Do **not** allow bypass for admins in production.
3. **Require status checks to pass**
   - `Branch & PR hygiene`
   - `Quality`
   - `Test`
   - `Security`
   - `Evals`
4. **Require conversation resolution** before merge.
5. **Block merge on failing required checks.**
6. **Do not allow agents (or bots) to approve their own PRs.**
   - Keep `GITHUB_TOKEN` from self-heal workflow without bypass of required reviews.
7. **Optional but recommended:** require linear history; block force pushes.

## Branch naming

CI enforces:

```text
^(feat|fix|chore|hotfix|sec|docs|refactor|test)/[a-z0-9._-]+$
```

`main` / `master` are exempt. Non-conforming PR branches fail the hygiene job.

## PR description contract

Required headings (see `.github/PULL_REQUEST_TEMPLATE.md`):

- `## Summary`
- `## Linked Issue / Trigger`
- `## Changes & Self-Healing Log`
- `## Verification (Tests, Security, Evals)`
- `## Rollback & Risk Notes`

## Secrets to configure (Actions)

| Secret | Purpose |
|---|---|
| `OPENAI_API_KEY` | Structured agents (heal + optional notify drafting) |
| `SLACK_WEBHOOK_URL` | Slack alerts |
| `GMAIL_USER` | Gmail SMTP username |
| `GMAIL_APP_PASSWORD` | Gmail app password |
| `GMAIL_TO` | Recipient (defaults to `GMAIL_USER`) |

## Actions permissions (required for self-heal PRs)

Repo → **Settings** → **Actions** → **General** → **Workflow permissions**:

1. Select **Read and write permissions**.
2. Enable **Allow GitHub Actions to create and approve pull requests**.

Without this, Self-heal can push `fix/<sha>-self-heal` branches but `gh pr create` fails with:
`GitHub Actions is not permitted to create or approve pull requests`.

## Step-by-step (GitHub UI)

1. Repo → **Settings** → **Rules** → **Rulesets** → **New branch ruleset**.
2. Target branches: `main`.
3. Enable: restrict updates, require PR, require reviews = 1, require status checks listed above.
4. Save ruleset.
5. Apply **Actions permissions** above.
6. Repo → **Settings** → **Secrets and variables** → **Actions** → add secrets above.
7. Open a test PR from `fix/ci-hygiene-check` with the PR template filled and confirm hygiene + gates run.
