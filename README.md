# release-governance-bot

[![ci](https://github.com/JairoJr-github/release-governance-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/JairoJr-github/release-governance-bot/actions/workflows/ci.yml)
[![daily-governance](https://github.com/JairoJr-github/release-governance-bot/actions/workflows/governance.yml/badge.svg)](https://github.com/JairoJr-github/release-governance-bot/actions/workflows/governance.yml)
![license](https://img.shields.io/badge/license-MIT-black)

Release governance that runs itself: it checks every change card against your standard, posts a daily summary of what is pending per release, runs the exception flow for changes that miss the code freeze, and publishes an adherence dashboard.

**Live dashboard (built from this repository's own issues):** https://jairojr-github.github.io/release-governance-bot/

![demo](docs/img/demo.gif)

## The problem

Release managers lose hours every week chasing the same things by hand: cards without a rollback plan, high-risk changes nobody approved, work that slipped past the code freeze, and exceptions approved in a chat thread nobody can find later. The release meeting turns into a checklist read-out, and the real risk hides in the noise.

This bot does the chasing. People get one message a day with exactly what to fix, and the release manager gets a dashboard instead of a spreadsheet.

## What it checks

All rules live in [`policy.toml`](policy.toml), so the standard is versioned and reviewed like code.

| Rule | Example message |
|---|---|
| Title convention | `title must look like '[KEY-123] short description'` |
| Required fields (release, owner, team, risk, rollback plan, test evidence) | `missing rollback_plan` |
| Risk level is valid | `risk 'critical' is not one of ['low', 'medium', 'high']` |
| Release exists in the calendar | `release '2027.02.1' is not in the calendar` |
| High risk needs a CAB approver | `high-risk change needs an approver from the CAB list` |
| Stale card | `no update for 10 days` |
| Code freeze | `after code freeze without an exception` |

**Exception flow.** A card that must ship after the freeze gets the label `exception:requested` and a reason. An approver comments `/approve-exception` or `/reject-exception`. The approver is the **comment author**, checked against the `approvers` list, so nobody can approve by typing someone else's name. Requests older than `exception_sla_hours` are escalated in the daily summary. Approvals for high-risk cards work the same way with `/approve`.

## Architecture

```mermaid
flowchart LR
  A[GitHub Issues<br/>issue form + labels + comments] --> C
  B[JSON export<br/>Jira, Azure Boards, any tool] --> C
  P[policy.toml] --> C
  C[governance<br/>rules + exception flow] --> D[Daily summary]
  C --> E[Adherence dashboard<br/>static HTML]
  C --> F[report.json]
  D --> S[Slack webhook]
  D --> T[Teams webhook]
  E --> G[GitHub Pages]
```

Pure Python standard library: no database, no server, no paid API. It runs as a scheduled GitHub Action, a cron job or a CI gate.

## Run it

```bash
git clone https://github.com/JairoJr-github/release-governance-bot && cd release-governance-bot

# 1. sample data (fictional cards in examples/cards.json)
python -m governance --source examples/cards.json --out site --now 2026-12-22T12:00:00
open site/index.html

# 2. your GitHub repository (issues labelled release-card)
GITHUB_TOKEN=... python -m governance --github your-org/your-repo --out site

# 3. post the summary
SLACK_WEBHOOK_URL=https://hooks.slack.com/... TEAMS_WEBHOOK_URL=https://... \
  python -m governance --github your-org/your-repo --notify

# 4. block a pipeline while cards are out of standard
python -m governance --source cards.json --fail-on-violations
```

Any tool that can export JSON works as a source. Each card needs: `id`, `title`, `release`, `owner`, `team`, `risk`, `rollback_plan`, `test_evidence`, `status`, `updated_at`, `approvals` and optionally `exception`.

To use it in your own repository: copy `.github/ISSUE_TEMPLATE/release-card.yml` and `.github/workflows/governance.yml`, edit `policy.toml`, enable GitHub Pages (source: GitHub Actions) and add `SLACK_WEBHOOK_URL` or `TEAMS_WEBHOOK_URL` as secrets.

## Daily summary (real output on the sample data)

```text
Release governance · 2026-12-22
Adherence: 44% (7/16 cards follow the standard)

▸ 2026.12.3 (freeze 2026-12-18, ship 2026-12-23): 5 pending of 8
  • [PAY-150] New installment plan for premium tier · ana.ribeiro: after code freeze without an exception
  • [CHK-88] One-page checkout A/B flag · bruno.alves: after code freeze, exception waiting for approval
  • [CHK-91] Fix coupon rounding on mixed carts · bruno.alves: missing test_evidence; no update for 10 days; after code freeze without an exception
  • [PLT-310] Upgrade ingress controller to 1.11 · carla.souza: high-risk change needs an approver from the CAB list; after code freeze, exception past SLA (escalated)
  ...
Exceptions waiting for approval (release-manager, cab-lead, eng-director):
  • [CHK-88] One-page checkout A/B flag: Marketing campaign starts Dec 26
  • [PLT-310] Upgrade ingress controller to 1.11: CVE fix required by security team ⚠ ESCALATED
```

## Screenshots

Adherence dashboard:

![dashboard](docs/img/dashboard.png)

Exception flow, filtered by release:

![exceptions](docs/img/exceptions.png)

## Tests

```bash
pip install pytest && pytest -q
```

All names, teams and cards in this repository are fictional.

## License

MIT
