import json
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from governance import notify, report, sources
from governance.__main__ import main
from governance.rules import check_card, exception_state

ROOT = Path(__file__).resolve().parent.parent
POLICY = tomllib.loads((ROOT / "policy.toml").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
GOOD = {"id": "PAY-1", "title": "[PAY-1] Retry capture on timeout", "release": "2027.01.1", "owner": "ana", "team": "payments",
        "risk": "low", "rollback_plan": "revert", "test_evidence": "https://ci/1", "status": "in_progress", "updated_at": "2026-12-21"}


def rules(card):
    return [r for r, _ in check_card(card, POLICY, NOW)]


def test_compliant_card_has_no_issues():
    assert rules(GOOD) == []


def test_missing_fields_and_bad_title():
    assert rules({**GOOD, "title": "fix stuff", "owner": ""}) == ["title", "missing-field"]


def test_high_risk_needs_listed_approver():
    assert "approval" in rules({**GOOD, "risk": "high"})
    assert "approval" in rules({**GOOD, "risk": "high", "approvals": ["random-dev"]})
    assert "approval" not in rules({**GOOD, "risk": "high", "approvals": ["cab-lead"]})


def test_stale_card():
    assert "stale" in rules({**GOOD, "updated_at": "2026-12-10"})


def test_freeze_needs_approved_exception():
    late = {**GOOD, "release": "2026.12.3"}
    assert "freeze" in rules(late)
    pending = {**late, "exception": {"requested": True, "requested_at": "2026-12-22T08:00:00Z"}}
    assert exception_state(pending, POLICY, NOW) == "pending"
    old = {**late, "exception": {"requested": True, "requested_at": "2026-12-20T08:00:00Z"}}
    assert exception_state(old, POLICY, NOW) == "escalated"
    approved = {**late, "exception": {"requested": True, "approved_by": "release-manager"}}
    assert "freeze" not in rules(approved)
    forged = {**late, "exception": {"requested": True, "approved_by": "intern"}}
    assert exception_state(forged, POLICY, NOW) == "invalid-approver" and "freeze" in rules(forged)


def test_done_cards_skip_process_checks():
    assert rules({**GOOD, "release": "2026.12.3", "status": "done", "updated_at": "2026-11-01"}) == []


def test_github_issue_parsing_uses_comment_author_as_approver():
    issue = {"number": 7, "title": "[PLT-9] Upgrade ingress", "html_url": "u", "state": "open", "created_at": "2026-12-19T09:00:00Z",
             "updated_at": "2026-12-21T09:00:00Z", "labels": [{"name": "release-card"}, {"name": "exception:requested"}, {"name": "status:ready"}],
             "body": "### Release\n\n2026.12.3\n\n### Owner\n\ncarla\n\n### Team\n\nplatform\n\n### Risk\n\nHigh\n\n"
                     "### Rollback plan\n\nhelm rollback\n\n### Test evidence\n\n_No response_\n\n### Exception reason\n\nCVE"}
    comments = [{"body": "/approve", "user": {"login": "cab-lead"}},
                {"body": "/approve-exception please", "user": {"login": "release-manager"}},
                {"body": "looks good", "user": {"login": "someone"}}]
    card = sources.issue_to_card(issue, comments)
    assert card["risk"] == "high" and card["status"] == "ready" and "test_evidence" not in card
    assert card["approvals"] == ["cab-lead"] and card["exception"]["approved_by"] == "release-manager"
    assert card["exception"]["reason"] == "CVE"


def test_summary_and_dashboard(tmp_path):
    cards = json.loads((ROOT / "examples" / "cards.json").read_text(encoding="utf-8"))
    rows = report.evaluate(cards, POLICY, NOW)
    text = report.summary(rows, POLICY, NOW)
    assert text.startswith("Release governance · 2026-12-22") and "ESCALATED" in text
    html = report.dashboard(rows + [{**rows[0], "title": "</script><script>alert(1)</script>"}], POLICY, NOW)
    assert "</script><script>alert(1)" not in html


def test_cli_gate(tmp_path):
    rc = main(["--source", str(ROOT / "examples" / "cards.json"), "--policy", str(ROOT / "policy.toml"),
               "--out", str(tmp_path), "--now", "2026-12-22T12:00:00", "--fail-on-violations"])
    assert rc == 1 and (tmp_path / "index.html").exists() and (tmp_path / "summary.txt").exists()


def test_webhook_payloads():
    assert notify.slack_payload("a\nb")["text"] == "a"
    body = notify.teams_payload("a\nb")["attachments"][0]["content"]["body"]
    assert [b["text"] for b in body] == ["a", "b"]
