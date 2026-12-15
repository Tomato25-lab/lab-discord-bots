"""One-off: set the #economic-calendar webhook's own name and picture.

Run from GitHub Actions (only=profile) so the webhook secret never leaves GitHub.
"""
import base64
import json
import os
import urllib.request
from pathlib import Path

WEBHOOK = os.environ.get("NEWS_WEBHOOK_URL", "").strip().strip('"\'').strip()
img = base64.b64encode((Path(__file__).parent / "assets" / "economic-news.png").read_bytes()).decode()
body = json.dumps({"name": "Economic News", "avatar": f"data:image/png;base64,{img}"}).encode()
req = urllib.request.Request(WEBHOOK, data=body, method="PATCH",
                             headers={"Content-Type": "application/json", "User-Agent": "lab-bots"})
with urllib.request.urlopen(req) as r:
    d = json.load(r)
print("webhook updated:", d.get("name"), "avatar set:", bool(d.get("avatar")))
