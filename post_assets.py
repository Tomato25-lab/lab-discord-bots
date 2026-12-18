"""One-off: upload promo images into a private staff thread of #economic-calendar
via the news webhook, so they get Discord CDN links. Run with only=assets, thread=<id>."""
import json, os, uuid, urllib.request
from pathlib import Path
WEBHOOK = os.environ["NEWS_WEBHOOK_URL"].strip().strip('"\'').strip()
thread = os.environ["THREAD_ID"]
files = sorted((Path(__file__).parent / "assets" / "promos").glob("*.png"))
b = uuid.uuid4().hex
body = bytearray()
def part(h, data):
    body.extend(f"--{b}\r\n{h}\r\n\r\n".encode()); body.extend(data); body.extend(b"\r\n")
part('Content-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json',
     json.dumps({"content": "promo assets", "flags": 4096}).encode())
for i, f in enumerate(files):
    part(f'Content-Disposition: form-data; name="files[{i}]"; filename="{f.name}"\r\nContent-Type: image/png', f.read_bytes())
body.extend(f"--{b}--\r\n".encode())
req = urllib.request.Request(f"{WEBHOOK}?thread_id={thread}&wait=true", data=bytes(body), method="POST",
      headers={"Content-Type": f"multipart/form-data; boundary={b}", "User-Agent": "lab-bots"})
with urllib.request.urlopen(req) as r:
    d = json.load(r)
print("posted", d.get("id"), [a["filename"] for a in d.get("attachments", [])])
