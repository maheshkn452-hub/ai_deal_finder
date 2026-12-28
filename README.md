# AI Deal Finder — Automated Multi-Platform Decision Engine

**Personal AI Automation Project | Python · Gemini API · SearchApi · Google Sheets · Telegram · GitHub Actions · cron-job.org**

![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![LLM](https://img.shields.io/badge/Model-Gemini%203.5--flash--lite-4285F4) ![Database](https://img.shields.io/badge/Database-Google%20Sheets-34A853) ![Automation](https://img.shields.io/badge/Schedule-cron--job.org%20%2B%20GitHub%20Actions-2088FF) ![Status](https://img.shields.io/badge/Status-Live%20(v3)-287745)

| Project information | Details |
|---|---|
| Developer | Mahesha Kothuru Narayanaswamy |
| Repository | `maheshkn452-hub/ai_deal_finder` |
| Primary use case | Automated daily cross-platform laptop deal ranking, Spec-per-Rupee scoring & price-drop tracking |
| Data sources | Amazon.in (`amazon_search`), Flipkart (`google_shopping`), & Google Shopping (`gl=in`) |
| AI engine | Google Gemini (`gemini-3.5-flash-lite`) via `google-genai` (structured JSON output) |
| Database & history | Google Sheets API (`gspread`, `Price_History` & `Watchlist` tabs) |
| Delivery channel | Telegram Bot API (`mahesha_deal_finder_bot`) |
| Hosting & schedule | `cron-job.org` → GitHub Actions REST API (`workflow_dispatch`) — Daily at 08:00 UTC (09:00 CET) |
| Cost | **$0 / month** |
| Current status | Live & automated (v3) |
| Last updated | 28 December 2026 |

---

## Demo

<!-- Replace YOUR_DEMO_LINK with your recorded 50-second video/GIF once ready -->
![AI Deal Finder Demo](YOUR_DEMO_LINK)

---

## Overview

`ai_deal_finder` is a fully automated, **$0/month** cloud-based AI decision engine that monitors **Amazon.in**, **Flipkart**, and **Google Shopping** for laptops under **₹60,000**. Rather than spamming raw scraped listings, it combines deterministic Python price-history math with structured Gemini JSON scoring to rank the **Top 10 deals**, declare the **winning platform of the day**, and sync the exact same deals 1-to-1 to Google Sheets for future price-drop detection.

### Architecture

```text
cron-job.org (09:00 CET)
        │  REST API (workflow_dispatch)
        ▼
GitHub Actions (Python 3.11)
        │
        ├──► SearchApi (Amazon.in + Flipkart + Google Shopping)
        │         └── Filter <= ₹60,000 & deduplicate sponsored/organic listings
        │
        ├──► Google Sheets API (Price_History)
        │         └── Compute deterministic prev_low, avg_price & % delta
        │
        ├──► Gemini API (Structured JSON, temp=0.2)
        │         └── Extract brand/specs + Deal Score (1–10) + BUY NOW / GOOD DEAL / WAIT
        │
        ├──► Google Sheets API (1-to-1 batch append of exact Top 10 deals)
        └──► Telegram Bot API (auto-split ranked report + Platform Winner)
### How It Works

1. **Decoupled Cloud Scheduling:** Triggered externally via `cron-job.org` calling the GitHub Actions REST API (`workflow_dispatch`) with a fine-grained PAT—bypassing GitHub's congested native top-of-the-hour `schedule` queue so runs fire at **09:00:00 AM CET sharp**.
2. **Multi-Platform Collection & Deduplication:** Queries SearchApi across Amazon.in, Flipkart, and Google Shopping (`gl=in`), filters strictly to `<= ₹60,000`, and deduplicates identical listings (e.g., sponsored + organic Amazon results).
3. **Hybrid Deterministic + LLM Decision Engine:**
   - **Python (Deterministic):** Queries `Price_History` to calculate exact previous lows, historical averages, and percentage price deltas—avoiding LLM math hallucinations.
   - **Gemini API (`gemini-3.5-flash-lite`):** Extracts brand/specs and outputs validated JSON with a **1–10 Spec-per-Rupee Deal Score** and strict **`BUY NOW` / `GOOD DEAL` / `WAIT`** verdict (`temperature=0.2`).
4. **1-to-1 State Sync & Mobile-First Delivery:** Batch-appends the exact same Top 10 ranked deals displayed in Telegram to Google Sheets, strips Amazon tracking query parameters (`clean_url()`), and auto-splits alerts at deal boundaries to respect Telegram's 4,096-character limit.

---

## Sample Telegram Output

```text
🚨 AI DEAL FINDER — TOP 9 DEALS (UNDER ₹60,000)

📊 PLATFORM COMPARISON (Under ₹60,000)
• Amazon.in: 3 deal(s) | Avg Score: 5.8/10 | Best: ALKETRON ₹37,155 (6.8/10)
• Flipkart: 2 deal(s) | Avg Score: 3.8/10 | Best: Acer ₹39,490 (4.5/10)
• Google Shopping: 4 deal(s) | Avg Score: 6.8/10 | Best: Apple ₹60,000 (8.5/10)
🏆 Winning Platform Today: Google Shopping (Avg 6.8/10)

🥇 Overall Best Deal: Apple on Google Shopping (₹60,000 | 8.5/10 — BUY NOW)
```

---

## Features

- **Cross-platform ranking & winner summary:** Compares Amazon.in, Flipkart, and Google Shopping side by side every morning, showing average scores and the top deal per platform.
- **Hybrid deterministic + LLM scoring:** Separates pricing math (Python) from unstructured hardware parsing and Deal Score / verdict reasoning (Gemini structured JSON).
- **1-to-1 Google Sheets sync:** Logs the exact same Top 10 deals (`Date`, `Product Name`, `Brand / Company`, `Store`, `Price (INR)`, `Previous Low (INR)`, `Drop?`, `Mfg Year`, `Mfg Country`, `Official Link`) shown in Telegram to `Price_History`.
- **Resilient error handling & fallbacks:** Includes JSON schema validation, Markdown-fence stripping, brand-name fallbacks, and automatic listing deduplication so one malformed API response never breaks the pipeline.
- **Auto-splitting Telegram alerts:** Cleanly splits long reports at deal boundaries under 4,096 characters with stripped tracking URLs and `disable_web_page_preview: true`.
- **Zero-cost cloud automation:** Runs daily at 09:00 CET via `cron-job.org` + GitHub Actions with encrypted repository secrets.

---

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 (local development via `.venv`) |
| Live product data | [SearchApi](https://www.searchapi.io/) (`amazon_search` & `google_shopping`) |
| AI analysis | [Google Gemini API](https://ai.google.dev/) (`gemini-3.5-flash-lite`, `google-genai`) |
| Database & logging | [Google Sheets API](https://developers.google.com/sheets/api) & [Google Drive API](https://developers.google.com/drive/api) (`gspread`) |
| Messaging | [Telegram Bot API](https://core.telegram.org/bots/api) |
| HTTP & config | `requests`, `python-dotenv`, `urllib.parse`, `json`, `re`, `datetime` |
| Cloud orchestration | `cron-job.org` → GitHub Actions (`ubuntu-latest`, `workflow_dispatch`) |

---

## Engineering Trade-offs

- **Google Sheets as a database:** Chosen intentionally to maintain a `$0/month` footprint with a built-in mobile-friendly UI for inspecting price history. For high-concurrency or multi-user workloads, this would migrate to PostgreSQL or Redis.
- **External scheduling (`cron-job.org`):** Avoids GitHub Actions' native `schedule` queue congestion while keeping execution completely serverless.
- **SearchApi free tier:** Uses 3 credits per run (1 for Amazon.in, 1 for Flipkart, 1 for Google Shopping).

---

## Repository structure

```text
ai_deal_finder/
├── .github/
│   └── workflows/
│       └── daily_deals.yml   # workflow_dispatch trigger for cron-job.org & manual runs
├── .gitignore                # Excludes .env, service_account.json, .venv/, and __pycache__/
├── README.md                 # Project documentation
├── main.py                   # End-to-end fetch, deduplication, Gemini scoring, Sheets sync & Telegram delivery
├── requirements.txt          # Python dependencies
└── service_account.json      # Local Google Cloud Service Account key (ignored by Git)
```

---

## Local setup and commands

### 1. Clone the repository

```bash
git clone [https://github.com/maheshkn452-hub/ai_deal_finder.git](https://github.com/maheshkn452-hub/ai_deal_finder.git)
cd ai_deal_finder
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the root directory (never commit this file—it is ignored by `.gitignore`):

```text
SEARCHAPI_KEY=your_searchapi_key_here
GEMINI_API_KEY=your_gemini_api_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
TELEGRAM_CHAT_ID=your_telegram_chat_id_here
```

Place your Google Cloud Service Account key in the root directory as `service_account.json` (also ignored by `.gitignore`). Make sure both **Google Sheets API** and **Google Drive API** are enabled in that project, and share your Google Sheet with the service account's `client_email` as **Editor**.

### 5. Run the pipeline locally

```bash
python3 main.py
```

### 6. Push updates to GitHub

```bash
git add .
git commit -m "Describe your change"
git push
```

---

## Cloud deployment (cron-job.org + GitHub Actions)

1. Push the repository to GitHub.
2. Navigate to **Settings → Secrets and variables → Actions → New repository secret** and add:
   - `SEARCHAPI_KEY`
   - `GEMINI_API_KEY`
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `GOOGLE_CREDENTIALS_JSON` *(full JSON content of `service_account.json`)*
3. Create a fine-grained GitHub Personal Access Token with **Actions: Read & write** permission for this repository.
4. Configure a daily `POST` job in `cron-job.org` at **09:00 CET** pointing to:
   `https://api.github.com/repos/maheshkn452-hub/ai_deal_finder/actions/workflows/daily_deals.yml/dispatches`
   with `Authorization: Bearer <YOUR_PAT>` and body `{"ref":"main"}`.

---

## Limitations and future improvements

- **Flipkart fallback:** Uses Google Shopping (`gl=in`) as there is no dedicated Flipkart engine; fallback search URLs are generated when direct store URLs are absent.
- **Metadata availability:** Manufacturing year and country are extracted by Gemini only when present in product titles; otherwise logged as `N/A`.
- **Planned enhancements:** Connect the `Watchlist` tab for multi-user, multi-category tracking (custom product queries, budgets, and Telegram Chat IDs from one shared sheet) and add Telegram inline buttons.

---

**Project status:** Deployed & running daily via `cron-job.org` + GitHub Actions (v3).
