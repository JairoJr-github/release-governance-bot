"""Turns checked cards into the daily summary (chat) and the adherence dashboard (HTML)."""
import html
import json
from collections import defaultdict

from .rules import check_card, exception_state


def evaluate(cards, policy, now):
    rows = []
    for card in cards:
        issues = check_card(card, policy, now)
        rows.append({**card, "issues": [{"rule": r, "message": m} for r, m in issues],
                     "exception_state": exception_state(card, policy, now)})
    return rows


def adherence(rows, key):
    groups = defaultdict(lambda: [0, 0])
    for row in rows:
        g = groups[row.get(key) or "unassigned"]
        g[0] += 1
        g[1] += not row["issues"]
    return {k: {"cards": t, "compliant": ok, "pct": round(100 * ok / t)} for k, (t, ok) in sorted(groups.items())}


def label(r):
    return r["title"] if r["id"].lstrip("#") in r["title"] else f"{r['id']} {r['title']}"


def summary(rows, policy, now):
    """Plain-text daily summary, one block per release. Used for Slack and Teams."""
    total = len(rows)
    ok = sum(not r["issues"] for r in rows)
    lines = [f"Release governance · {now:%Y-%m-%d}",
             f"Adherence: {round(100 * ok / total) if total else 100}% ({ok}/{total} cards follow the standard)"]
    by_release = defaultdict(list)
    for r in rows:
        by_release[r.get("release") or "no release"].append(r)
    calendar = {rel["name"]: rel for rel in policy["releases"]}
    for name in sorted(by_release):
        bad = [r for r in by_release[name] if r["issues"]]
        rel = calendar.get(name)
        when = f" (freeze {rel['freeze']}, ship {rel['release']})" if rel else ""
        lines.append("")
        lines.append(f"▸ {name}{when}: {len(bad)} pending of {len(by_release[name])}")
        for r in bad:
            lines.append(f"  • {label(r)[:70]} · {r.get('owner') or 'no owner'}: "
                         + "; ".join(i["message"] for i in r["issues"]))
    waiting = [r for r in rows if r["exception_state"] in ("pending", "escalated")]
    if waiting:
        lines.append("")
        lines.append(f"Exceptions waiting for approval ({', '.join(policy['approvers'][:3])}):")
        for r in waiting:
            flag = " ⚠ ESCALATED" if r["exception_state"] == "escalated" else ""
            lines.append(f"  • {label(r)[:70]}: {r['exception'].get('reason', 'no reason given')}{flag}")
    return "\n".join(lines)


def dashboard(rows, policy, now):
    data = {"generated": f"{now:%Y-%m-%d %H:%M} UTC", "rows": rows, "releases": policy["releases"],
            "by_release": adherence(rows, "release"), "by_team": adherence(rows, "team")}
    with open(__file__.replace("report.py", "dashboard.html"), encoding="utf-8") as f:
        template = f.read()
    # </script> inside card text must not close the script tag.
    payload = json.dumps(data).replace("</", "<\\/")
    return template.replace("__DATA__", payload).replace("__TITLE__", html.escape("Release governance"))
