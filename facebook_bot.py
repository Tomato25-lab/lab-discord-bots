"""Facebook Page -> Discord #the-lab.

Every new post on The Lab Trading Facebook Page is shared to #the-lab as a link.
Runs every 30 minutes from GitHub Actions; state/fb_posted.json prevents duplicates.
On the very first run it only records existing posts (no flood of old posts).
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

LOGO = "https://cdn.discordapp.com/icons/1259229956559343688/81ac7fc6bd642a2114cbe1ab6abaf8a7.png?size=256"  # The Lab logo, used as the bot avatar

TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip().strip('"\'').strip()
WEBHOOK = os.environ.get("THELAB_WEBHOOK_URL", "").strip().strip('"\'').strip()  # tolerate stray spaces/quotes from pasting
STATE = Path(__file__).parent / "state" / "fb_posted.json"
GRAPH = "https://graph.facebook.com/v25.0"
PAGE_ID = os.environ.get("FB_PAGE_ID", "308650649009167")  # The Lab Trading (Graph API Page ID)
TEST = os.environ.get("TEST_MODE") == "1"  # manual test run: share the latest post now, exactly as a real share


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return None


def save_state(ids):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(ids[-200:], indent=0))


def graph(path, **params):
    q = urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(f"{GRAPH}/{path}?{q}", timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # print Facebook's error message (never the token) so problems show in the Actions log
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        print(f"Graph API error on {path}: HTTP {e.code} {msg}")
        raise


def page_token():
    """FB_PAGE_TOKEN may hold either a Page token or the long-lived *user* token
    from Meta's Access Token Tool. With a user token, look up the Page's own token."""
    try:
        pages = graph("me/accounts", fields="id,name,access_token", access_token=TOKEN).get("data", [])
    except urllib.error.HTTPError:
        return TOKEN  # already a Page token (me/accounts is not available for Pages)
    print(f"token can see {len(pages)} Page(s)")
    if not pages:
        return TOKEN
    match = [p for p in pages if p["id"] == PAGE_ID] or pages
    print(f"using Page token for: {match[0]['name']}")
    return match[0]["access_token"]


def fetch_posts():
    token = page_token()
    try:
        info = graph("me", fields="id,name", access_token=token)
        print(f"reading posts as: {info.get('name')} ({info.get('id')})")
    except urllib.error.HTTPError:
        pass
    return graph("me/posts", fields="id,message,permalink_url,created_time,full_picture",
                 limit=10, access_token=token).get("data", [])


def post(p, test=False):
    text = (p.get("message") or "").strip()
    if len(text) > 300:
        text = text[:300].rsplit(" ", 1)[0] + "…"
    content = f"📣 **โพสต์ใหม่จาก The Lab Trading** | New post\n{p['permalink_url']}"
    if test:
        content = "🧪 **ทดสอบระบบ | Test message**\n" + content
    payload = {"username": "The Lab • Facebook", "avatar_url": LOGO, "content": content}
    if text or p.get("full_picture"):
        embed = {"url": p["permalink_url"], "color": 0x1877F2}
        if text:
            embed["description"] = text
        if p.get("full_picture"):
            embed["image"] = {"url": p["full_picture"]}
        payload["embeds"] = [embed]
    req = urllib.request.Request(WEBHOOK, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "TheLab-Discord-FB/1.0"})
    urllib.request.urlopen(req, timeout=30).read()


def main():
    if not TOKEN or not WEBHOOK:
        print("Facebook bot not set up yet (FB_PAGE_TOKEN / THELAB_WEBHOOK_URL missing) - skipping")
        return
    if not WEBHOOK.startswith("https://"):
        print("THELAB_WEBHOOK_URL doesn't look like a webhook link (should start with https://discord.com/api/webhooks/)")
        return
    posts = fetch_posts()
    if TEST:  # share the newest post once, leave state alone
        latest = [p for p in posts if p.get("permalink_url")]
        if latest:
            post(latest[0])  # posted exactly as a real share would look
        print(f"test: fetched {len(posts)} posts, shared {1 if latest else 0}")
        return
    seen = load_state()
    if seen is None:  # first run: remember what's already there, post nothing
        save_state([p["id"] for p in reversed(posts)])
        print(f"first run: recorded {len(posts)} existing posts")
        return
    new = [p for p in reversed(posts) if p["id"] not in seen and p.get("permalink_url")]
    for p in new:
        post(p)
        seen.append(p["id"])
    save_state(seen)
    print(f"posted {len(new)} new posts")


if __name__ == "__main__":
    main()
