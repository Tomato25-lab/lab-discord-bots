"""Forex Factory -> Discord #economic-calendar.

Posts one alert per USD red-folder (High) or grey-folder (Holiday / Non-Economic)
event, about 5 hours before it happens. Times shown in Bangkok time.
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
LEAD = timedelta(hours=5)
# Post when the event is between 5h and (5h - grace) away. Grace covers
# GitHub's late cron runs so nothing is missed.
GRACE = timedelta(minutes=60)
WANTED = {"High": ("🔴", "High Impact", 0xE53935),
          "Holiday": ("⚪", "Bank Holiday / Non-Economic", 0x9E9E9E),
          "Non-Economic": ("⚪", "Non-Economic", 0x9E9E9E)}

TEST = os.environ.get("TEST_MODE") == "1"  # manual test run: post the next event now

THAI_DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]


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


def main():
    if not WEBHOOK:
        sys.exit("NEWS_WEBHOOK_URL secret is missing")
    if not WEBHOOK.startswith("https://"):
        sys.exit("NEWS_WEBHOOK_URL doesn't look like a webhook link "
                 f"(should start with https://discord.com/api/webhooks/, starts with {WEBHOOK[:4]!r})")
    now = datetime.now(timezone.utc)
    posted = load_state()
    events = fetch_events()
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
        elif key in posted or not (LEAD - GRACE < until <= LEAD):
            continue
        icon, label, color = WANTED[ev["impact"]]
        local = when.astimezone(BKK)
        day = THAI_DAYS[local.weekday()]
        fields = [{"name": "เวลา (ไทย) | Time (BKK)",
                   "value": f'วัน{day} {local:%d/%m/%Y} • **{local:%H:%M}**', "inline": False},
                  {"name": "ระดับ | Impact", "value": f"{icon} {label}", "inline": True}]
        if ev.get("forecast"):
            fields.append({"name": "Forecast", "value": ev["forecast"], "inline": True})
        if ev.get("previous"):
            fields.append({"name": "Previous", "value": ev["previous"], "inline": True})
        lead_text = (f"🧪 **ทดสอบระบบ | Test message** — ข่าวถัดไปจะออก <t:{int(when.timestamp())}:R>\n"
                     if TEST else
                     f"ข่าวจะออกในอีกประมาณ **5 ชั่วโมง** — <t:{int(when.timestamp())}:R>\n")
        embed = {
            "title": f'{icon} USD • {ev["title"]}',
            "description": lead_text + "ระวังความผันผวน วางแผนความเสี่ยงก่อนเข้าเทรด",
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
