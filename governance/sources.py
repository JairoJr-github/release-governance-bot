"""Where cards come from: a JSON file or GitHub Issues (issue form fields + labels + comments)."""
import json
import os
import re
import urllib.request

API = "https://api.github.com"
FIELD_MAP = {"release": "release", "owner": "owner", "team": "team", "risk": "risk",
             "rollback plan": "rollback_plan", "test evidence": "test_evidence",
             "exception reason": "exception_reason"}


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _get(url, token):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "release-governance-bot"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def parse_issue_body(body):
    """Issue forms render as '### Field\\n\\nvalue'. '_No response_' means empty."""
    fields = {}
    for name, value in re.findall(r"^### (.+?)\s*\n+(.*?)(?=\n### |\Z)", body or "", re.S | re.M):
        key = FIELD_MAP.get(name.strip().lower())
        value = value.strip()
        if key and value and value != "_No response_":
            fields[key] = value
    return fields


def issue_to_card(issue, comments):
    labels = [label["name"] for label in issue.get("labels", [])]
    card = {"id": f"#{issue['number']}", "title": issue["title"], "url": issue["html_url"],
            "updated_at": issue["updated_at"], "status": "done" if issue["state"] == "closed" else "open"}
    card.update(parse_issue_body(issue.get("body")))
    for label in labels:
        if label.startswith("status:") and issue["state"] == "open":
            card["status"] = label.split(":", 1)[1]
    if card.get("risk"):
        card["risk"] = card["risk"].lower()
    # Approvals are slash commands in comments; the approver is the comment author, never free text.
    approvals, exc = [], {}
    if "exception:requested" in labels:
        # shortcut: SLA counts from issue creation, not from when the label was added (needs the events API).
        exc = {"requested": True, "requested_at": issue["created_at"]}
    for c in comments:
        m = re.match(r"^/(approve-exception|reject-exception|approve)(?=\s|$)", c.get("body", "").strip())
        if not m:
            continue
        action, role = m.group(1), c["user"]["login"]
        if action == "approve":
            approvals.append(role)
        elif action == "approve-exception" and exc:
            exc["approved_by"] = role
        elif action == "reject-exception" and exc:
            exc["rejected_by"] = role
    card["approvals"] = approvals
    reason = card.pop("exception_reason", None)
    if exc:
        exc["reason"] = reason or "no reason given"
        card["exception"] = exc
    return card


def load_github(repo, token=None, label="release-card"):
    token = token or os.getenv("GITHUB_TOKEN")
    issues = _get(f"{API}/repos/{repo}/issues?state=all&labels={label}&per_page=100", token)
    cards = []
    for issue in issues:
        comments = _get(issue["comments_url"], token) if issue.get("comments") else []
        cards.append(issue_to_card(issue, comments))
    return cards
