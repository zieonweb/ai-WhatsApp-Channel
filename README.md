# ai-WhatsApp-Channel

A **zero-cost**, globally extensible automated driver-intelligence pipeline that collects real-time weather/road hazards, traffic incidents, 24/7 fuel & heavy-vehicle rest infrastructure, and vehicle recall/road-law updates, delivering localized briefings to WhatsApp Channels.

## Architecture

1. **Scheduler (`gas/TriggerDispatcher.gs`)**: Google Apps Script (GAS) runs on free time-driven triggers (e.g., 06:00 and 12:00 local time) and sends an HTTP POST `repository_dispatch` (`run-driver-news`) to the GitHub API.
2. **Runner (`.github/workflows/dispatch_news.yml`)**: GitHub Actions executes Python 3.11 on `ubuntu-latest` (free for public repositories).
3. **Core Engine (`src/main.py` & `src/adapters/*`)**: Region-agnostic Strategy/Adapter pattern driven by `config/profiles.json` (keyed by ISO-3166-2 codes such as `AU-SA`, `AU-NSW`, `AU-VIC`, `JP-13`). Every adapter runs in an isolated `try/except` block with a 12-second HTTP timeout.
4. **Dispatcher (`src/delivery/whatsapp_sender.py`)**: Formats localized reports via `config/i18n_templates.json` (`ja` / `en`) and posts to a WhatsApp webhook (WAHA or compatible) — or prints to stdout & saves `output/latest_report.txt` in Dry-Run mode.

---

## 1. GitHub & Google Apps Script (GAS) Setup

### A. GitHub Repository & Secrets
1. Push this repository to GitHub (keep it **Public** to use GitHub Actions free tier with zero cost).
2. Go to **Settings → Secrets and variables → Actions → New repository secret** and configure:
   - `WHATSAPP_WEBHOOK_URL`: Your WAHA or webhook endpoint URL (leave unset for Dry-Run testing).
   - `WHATSAPP_CHANNEL_ID`: Target WhatsApp Channel ID (e.g., `120363XXXXXXXXXX@newsletter`) or chat ID.
   - `WHATSAPP_API_KEY`: *(Optional)* API key for your WAHA instance (`X-Api-Key` / `Bearer`).
   - `NSW_TRANSPORT_API_KEY`: *(Optional)* Free API key from Transport for NSW Open Data Hub for `AU-NSW` live traffic.
3. Test manually from **Actions → ai-WhatsApp-Channel Dispatcher → Run workflow**.

### B. Google Apps Script Scheduler
1. Open [script.google.com](https://script.google.com/) and create a new project.
2. Copy the contents of [`gas/TriggerDispatcher.gs`](gas/TriggerDispatcher.gs) into `Code.gs`.
3. Open **Project Settings → Script Properties** and add:
   - `GITHUB_OWNER`: Your GitHub username or organization.
   - `GITHUB_TOKEN`: A GitHub Personal Access Token (Fine-grained or Classic) with `repo` / `Actions: Read and write` permission.
4. In the Apps Script editor, select `installDailyTriggers` from the function dropdown and click **Run** (this schedules daily 06:00 and 12:00 runs).
   - To switch cities, edit `targetHandler` in `installDailyTriggers()` to `runSydney`, `runMelbourne`, or `runTokyo`, or create separate triggers for each wrapper function.

---

## 2. WhatsApp Channel Connection (Zero-Cost Options)

### Option A: Self-Hosted WAHA (Recommended for WhatsApp Channels)
[WAHA (WhatsApp HTTP API)](https://waha.devlike.pro/) is an open-source, self-hosted WhatsApp API that supports posting directly to **WhatsApp Channels** (`@newsletter` IDs) at zero cost.

#### Step 1: Launch WAHA (Free Self-Hosted Docker)
Run WAHA on a free-tier VPS (e.g., Oracle Cloud Always Free, Google Cloud e2-micro, or a home server / Raspberry Pi with Cloudflare Tunnel):
```bash
docker run -d \
  --name waha \
  --restart unless-stopped \
  -p 3000:3000 \
  -e WHATSAPP_API_KEY=your-strong-secret-key \
  -e WAHA_DASHBOARD_ENABLED=true \
  devlikeapro/waha
```
> **Note**: GitHub Actions runs in the cloud, so your WAHA endpoint must be reachable over HTTPS (e.g., via **Cloudflare Tunnel `cloudflared`** or a reverse proxy with Let's Encrypt).

#### Step 2: Pair Your WhatsApp Account
1. Open the WAHA Dashboard (`http://localhost:3000/dashboard`) and enter your `WHATSAPP_API_KEY`.
2. Start the `default` session (`POST /api/sessions/start` with `{"name": "default"}`).
3. Scan the QR code using **WhatsApp → Linked Devices → Link a Device** on your smartphone.

#### Step 3: Get Your WhatsApp Channel ID (`@newsletter`)
1. Create (or follow as Admin) your WhatsApp Channel in the WhatsApp app.
2. Query your channels from WAHA:
   ```bash
   curl -H "X-Api-Key: your-strong-secret-key" \
     http://localhost:3000/api/default/channels
   ```
3. Copy the `id` field ending in `@newsletter` (e.g., `120363123456789012@newsletter`).

#### Step 4: Configure GitHub Actions Secrets
In your GitHub repository (**Settings → Secrets and variables → Actions**), add:
- `WHATSAPP_WEBHOOK_URL`: `https://<your-domain-or-tunnel>/api/sendText`
- `WHATSAPP_CHANNEL_ID`: `120363123456789012@newsletter`
- `WHATSAPP_API_KEY`: `your-strong-secret-key`

#### Step 5: Test Live Delivery
Run **Actions → ai-WhatsApp-Channel Dispatcher → Run workflow** and select e.g. `JP-515-0000` or `JP-460-0000`.

### Option B: CallMeBot (Quick Personal Notification)
If you only need personal WhatsApp notifications without hosting Docker:
1. Activate [CallMeBot WhatsApp API](https://www.callmebot.com/blog/free-api-whatsapp-messages/) on your phone.
2. Use a lightweight webhook relay (or Cloudflare Worker free tier) that accepts `{"chatId": "...", "text": "..."}` and forwards `text` to CallMeBot's GET endpoint, then set `WHATSAPP_WEBHOOK_URL` to your relay URL.

---

## 3. Add Any New Country or City in 60 Seconds

Adding a new region requires **zero changes to Python code**. Simply add a new ISO-3166-2 key to `config/profiles.json`:

```json
"US-CA": {
  "display_name": "Los Angeles (CA, USA)",
  "timezone": "America/Los_Angeles",
  "language": "en",
  "units": { "temp": "celsius", "wind": "kmh", "currency": "USD" },
  "coords": { "lat": 34.0522, "lon": -118.2437 },
  "adapters": {
    "weather": {
      "type": "open_meteo",
      "alert_rss": "https://alerts.weather.gov/cap/ca.php?x=0"
    },
    "traffic": {
      "type": "generic_rss",
      "endpoint": "",
      "fallback_url": "https://quickmap.dot.ca.gov/",
      "priority_roads": ["I-5", "I-10", "I-405", "US-101"]
    },
    "infrastructure": {
      "type": "osm_overpass",
      "radius_meters": 15000,
      "fuel_reference": "OpenStreetMap 24/7 Fuel & Rest Stops"
    },
    "news_recall": {
      "type": "rss_keyword_filter",
      "feeds": ["https://www.nhtsa.gov/rss/recalls"],
      "keywords": ["vehicle", "truck", "tire", "recall", "brake"]
    }
  }
}
```

Then run locally or via GitHub Actions with `TARGET_REGION=US-CA`:
```bash
python -m src.main --region US-CA
```

---

## Multi-Topic / Multi-Channel Support

Switch adapters and message formats via `--topic` (or `TARGET_TOPIC` env / GitHub Actions input):

- `driver_news` *(default)*: Traffic, weather/road hazards, 24h fuel/rest infra, vehicle recalls.
- `tech_monetize`: GitHub trending repos, Show HN, tech RSS, and monetization spec ideas.
- `dinner_recipe`: Weather-matched Japanese dinner suggestions + TheMealDB featured recipe.

```bash
# Dry-run each topic locally
python -m src.main --region JP-515-0000 --topic driver_news
python -m src.main --region JP-100-0000 --topic tech_monetize
python -m src.main --region JP-515-0000 --topic dinner_recipe
```

---

## Local Quick Start & Dry-Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Dry-run Adelaide (AU-SA)
python -m src.main --region AU-SA

# Dry-run Sydney (AU-NSW)
python -m src.main --region AU-NSW
```
