"""release-governance-bot CLI.

  python -m governance --source examples/cards.json --out site
  python -m governance --github owner/repo --out site --notify
"""
import argparse
import json
import os
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

from . import notify, report, sources


def main(argv=None):
    ap = argparse.ArgumentParser(prog="governance")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", help="JSON file with cards")
    src.add_argument("--github", metavar="OWNER/REPO", help="read issues labelled release-card")
    ap.add_argument("--policy", default="policy.toml")
    ap.add_argument("--out", default="site", help="folder for index.html and report.json")
    ap.add_argument("--now", help="ISO time to evaluate at (for reproducible runs)")
    ap.add_argument("--notify", action="store_true", help="post the summary to SLACK_WEBHOOK_URL / TEAMS_WEBHOOK_URL")
    ap.add_argument("--fail-on-violations", action="store_true", help="exit 1 if any card breaks the standard (CI gate)")
    args = ap.parse_args(argv)

    policy = tomllib.loads(Path(args.policy).read_text(encoding="utf-8"))
    now = datetime.fromisoformat(args.now).replace(tzinfo=timezone.utc) if args.now else datetime.now(timezone.utc)
    cards = sources.load_json(args.source) if args.source else sources.load_github(args.github)

    rows = report.evaluate(cards, policy, now)
    text = report.summary(rows, policy, now)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(report.dashboard(rows, policy, now), encoding="utf-8")
    (out / "report.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")
    (out / "summary.txt").write_text(text, encoding="utf-8")
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))

    if args.notify:
        targets = [(os.getenv("SLACK_WEBHOOK_URL"), notify.slack_payload), (os.getenv("TEAMS_WEBHOOK_URL"), notify.teams_payload)]
        sent = [notify.post(url, build(text)) for url, build in targets if url]
        print(f"notified {len(sent)} channel(s)" if sent else "no webhook configured, summary only printed")
    if args.fail_on_violations and any(r["issues"] for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
