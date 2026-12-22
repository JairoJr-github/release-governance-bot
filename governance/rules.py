"""Card checks. A card is a plain dict, the same shape for JSON files and GitHub issues."""
import re
from datetime import date, datetime, timezone

DONE = {"done", "released", "closed"}


def parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()


def release_of(card, policy):
    return next((r for r in policy["releases"] if r["name"] == card.get("release")), None)


def exception_state(card, policy, now):
    """none | pending | escalated | approved | rejected | invalid-approver"""
    exc = card.get("exception") or {}
    if not exc.get("requested"):
        return "none"
    if exc.get("rejected_by"):
        return "rejected"
    approver = exc.get("approved_by")
    if approver:
        return "approved" if approver in policy["approvers"] else "invalid-approver"
    requested_at = exc.get("requested_at")
    if requested_at:
        age_h = (now - datetime.fromisoformat(requested_at.replace("Z", "+00:00"))).total_seconds() / 3600
        if age_h > policy["exception_sla_hours"]:
            return "escalated"
    return "pending"


def check_card(card, policy, now=None):
    """Return a list of (rule, message). Empty list = card follows the standard."""
    now = now or datetime.now(timezone.utc)
    today = now.date()
    issues = []
    if not re.match(policy["title_pattern"], card.get("title", "")):
        issues.append(("title", "title must look like '[KEY-123] short description'"))
    for field in policy["required_fields"]:
        if not str(card.get(field) or "").strip():
            issues.append(("missing-field", f"missing {field}"))
    risk = card.get("risk")
    if risk and risk not in policy["risk_levels"]:
        issues.append(("risk", f"risk '{risk}' is not one of {policy['risk_levels']}"))
    rel = release_of(card, policy)
    if card.get("release") and not rel:
        issues.append(("release", f"release '{card['release']}' is not in the calendar"))
    if card.get("status") in DONE:
        return issues

    if risk == "high" and not set(card.get("approvals") or []) & set(policy["approvers"]):
        issues.append(("approval", "high-risk change needs an approver from the CAB list"))
    updated = parse_date(card.get("updated_at"))
    if updated and (today - updated).days > policy["stale_after_days"]:
        issues.append(("stale", f"no update for {(today - updated).days} days"))
    if rel:
        exc = exception_state(card, policy, now)
        if today > parse_date(rel["freeze"]) and exc != "approved":
            label = {"none": "after code freeze without an exception",
                     "pending": "after code freeze, exception waiting for approval",
                     "escalated": "after code freeze, exception past SLA (escalated)",
                     "rejected": "after code freeze, exception rejected: move to next release",
                     "invalid-approver": "after code freeze, exception approved by someone outside the approver list"}[exc]
            issues.append(("freeze", label))
    return issues
