# The Lab Discord bots

Runs on GitHub Actions every 30 minutes (`.github/workflows/bots.yml`).

| Bot | What it does | Secrets |
|---|---|---|
| `news_bot.py` | Posts each USD red-folder (High) and grey-folder (Holiday/Non-Economic) Forex Factory event to #📅・economic-calendar about 5 hours before it happens (Bangkok time). | `NEWS_WEBHOOK_URL` |
| `facebook_bot.py` | Shares every new post on The Lab Trading Facebook Page to #🧪・the-lab as a link. | `FB_PAGE_TOKEN`, `THELAB_WEBHOOK_URL` |

`state/` remembers what was already posted so nothing is sent twice.
Test any time: Actions → Discord bots → Run workflow.
