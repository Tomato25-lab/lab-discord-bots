"""Forex Factory -> Discord #economic-calendar.

Posts one alert per USD red-folder (High) or grey-folder (Holiday / Non-Economic)
event, about 8 hours before it happens. WEEKLY=1 posts the whole week's calendar once. English text, times in UTC+7 (Bangkok).
Runs every 30 minutes from GitHub Actions; state/news_posted.json prevents duplicates.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOGO = "https://cdn.discordapp.com/icons/1259229956559343688/81ac7fc6bd642a2114cbe1ab6abaf8a7.png?size=256"  # The Lab logo, used as the bot avatar

FEED = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
WEBHOOK = os.environ.get("NEWS_WEBHOOK_URL", "").strip().strip('"\'').strip()  # tolerate stray spaces/quotes from pasting
STATE = Path(__file__).parent / "state" / "news_posted.json"
BKK = timezone(timedelta(hours=7))
LEAD = timedelta(hours=8)
# Post when the event is between 8h and (8h - grace) away. Grace covers
# GitHub's late cron runs so nothing is missed.
GRACE = timedelta(minutes=60)
WANTED = {"High": ("🔴", "High Impact", 0xE53935),
          "Holiday": ("⚪", "Bank Holiday / Non-Economic", 0x9E9E9E),
          "Non-Economic": ("⚪", "Non-Economic", 0x9E9E9E)}

TEST = os.environ.get("TEST_MODE") == "1"  # manual test run: post the next event now
WEEKLY = os.environ.get("WEEKLY") == "1"  # manual run: post the whole week's calendar



def load_state():
    if STATE.exists():
        return set(json.loads(STATE.read_text()))
    return set()


def save_state(keys):
    STATE.parent.mkdir(exist_ok=True)
    # keep the file small: only the last ~300 keys
    STATE.write_text(json.dumps(sorted(keys)[-300:], ensure_ascii=False, indent=0))


def fetch_events():
    req = urllib.request.Request(FEED, headers={"User-Agent": "TheLab-Discord-News/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def post(embed):
    body = json.dumps({"username": "The Lab • News", "avatar_url": LOGO, "embeds": [embed]}).encode()
    req = urllib.request.Request(WEBHOOK, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "TheLab-Discord-News/1.0"})
    urllib.request.urlopen(req, timeout=30).read()


def weekly(events):
    """One message with every USD red/grey-folder event this week, grouped by Bangkok day."""
    rows = []
    for ev in events:
        if ev.get("country") != "USD" or ev.get("impact") not in WANTED:
            continue
        when = datetime.fromisoformat(ev["date"]).astimezone(BKK)
        rows.append((when, ev))
    rows.sort(key=lambda r: r[0])
    if not rows:
        print("weekly: no USD red/grey-folder events this week")
        return
    days = {}
    for when, ev in rows:
        days.setdefault(when.date(), []).append((when, ev))
    fields = []
    for day, items in days.items():
        lines = []
        for when, ev in items:
            icon = WANTED[ev["impact"]][0]
            extra = []
            if ev.get("forecast"):
                extra.append(f'F: {ev["forecast"]}')
            if ev.get("previous"):
                extra.append(f'P: {ev["previous"]}')
            tail = f' · {" · ".join(extra)}' if extra else ""
            t = "All day" if ev["impact"] != "High" and "T00:00:00" in ev["date"] else f"**{when:%H:%M}**"
            lines.append(f'{icon} {t} — {ev["title"]}{tail}')
        fields.append({"name": f"{day:%A %d %b}", "value": "\n".join(lines)[:1024], "inline": False})
    first, last = rows[0][0], rows[-1][0]
    embed = {
        "title": "📅 USD Economic Calendar — this week",
        "description": (f"{first:%d %b} – {last:%d %b %Y} · times in **UTC+7 (Bangkok)**\n"
                        "🔴 High impact · ⚪ Bank holiday / non-economic\n"
                        "Each event also gets its own alert about **8 hours** before release."),
        "color": 0xE53935,
        "fields": fields[:25],
        "footer": {"text": "Source: Forex Factory • The Lab Trading"},
    }
    post(embed)
    print(f"weekly: posted {len(rows)} events over {len(days)} days")


def main():
    if not WEBHOOK:
        sys.exit("NEWS_WEBHOOK_URL secret is missing")
    if not WEBHOOK.startswith("https://"):
        sys.exit("NEWS_WEBHOOK_URL doesn't look like a webhook link "
                 "(it should be the full link starting with https://discord.com/api/webhooks/)")
    now = datetime.now(timezone.utc)
    posted = load_state()
    events = fetch_events()
    if WEEKLY:
        weekly(events)
        return
    sent = 0
    for ev in events:
        if ev.get("country") != "USD" or ev.get("impact") not in WANTED:
            continue
        when = datetime.fromisoformat(ev["date"]).astimezone(timezone.utc)
        until = when - now
        key = f'{ev["date"]}|{ev["title"]}'
        if TEST:
            if until.total_seconds() <= 0:
                continue
        elif key in posted or not (timedelta(0) < until <= LEAD):  # catch up if a run was missed
            continue
        icon, label, color = WANTED[ev["impact"]]
        local = when.astimezone(BKK)
        fields = [{"name": "Time (UTC+7)",
                   "value": f'{local:%A, %d %b %Y} • **{local:%H:%M}**', "inline": False},
                  {"name": "Impact", "value": f"{icon} {label}", "inline": True}]
        if ev.get("forecast"):
            fields.append({"name": "Forecast", "value": ev["forecast"], "inline": True})
        if ev.get("previous"):
            fields.append({"name": "Previous", "value": ev["previous"], "inline": True})
        lead_text = (f"🧪 **Test message** — next event <t:{int(when.timestamp())}:R>\n"
                     if TEST else
                     f"Releasing in about **{max(1, round(until.total_seconds() / 3600))} hour{'s' if round(until.total_seconds() / 3600) != 1 else ''}** — <t:{int(when.timestamp())}:R>\n")
        embed = {
            "title": f'{icon} USD • {ev["title"]}',
            "description": lead_text + "Expect volatility. Plan your risk before you trade.",
            "color": color,
            "fields": fields,
            "footer": {"text": "Source: Forex Factory • The Lab Trading"},
            "timestamp": when.isoformat(),
        }
        post(embed)
        sent += 1
        if TEST:
            break  # one sample alert is enough; state is left untouched
        posted.add(key)
    if TEST and not sent:
        print("test: no upcoming USD red/grey-folder events left this week")
    if not TEST:
        save_state(posted)
    print(f"checked {len(events)} events, posted {sent}")


if __name__ == "__main__":
    main()
