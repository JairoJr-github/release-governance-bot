"""Slack and Microsoft Teams incoming webhooks. Both are free and need only a URL."""
import json
import urllib.request


def slack_payload(text):
    return {"text": text.splitlines()[0], "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": f"```{text}```"}}]}


def teams_payload(text):
    # Adaptive Card, accepted by Teams Workflows webhooks (the replacement for O365 connectors).
    return {"type": "message", "attachments": [{
        "contentType": "application/vnd.microsoft.card.adaptive",
        "content": {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard", "version": "1.4",
                    "body": [{"type": "TextBlock", "text": line or " ", "wrap": True,
                              "weight": "Bolder" if i == 0 else "Default", "fontType": "Monospace" if i else "Default"}
                             for i, line in enumerate(text.splitlines())]}}]}


def post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.status
