# AI Deal Finder — Automated Multi-Source Shopping Assistant

**Personal AI Automation Project | Python · Gemini API · SearchApi · Google Sheets · Telegram · GitHub Actions**

![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![LLM](https://img.shields.io/badge/Model-Gemini%203.5--flash--lite-4285F4) ![Database](https://img.shields.io/badge/Database-Google%20Sheets-34A853) ![Automation](https://img.shields.io/badge/Schedule-GitHub%20Actions-2088FF) ![Status](https://img.shields.io/badge/Status-Deployed-287745)

| Project information | Details |
|---|---|
| Developer | Mahesha Kothuru Narayanaswamy |
| Repository | `maheshkn452-hub/ai_deal_finder` (Private) |
| Primary use case | Automated daily laptop deal discovery, price-history logging & price-drop alarm |
| Data sources | Amazon.in (`amazon_search`) & Flipkart (`google_shopping`, `gl=in`) |
| AI engine | Google Gemini (`gemini-3.5-flash-lite`) via `google-genai` |
| Database & history | Google Sheets API (`gspread`, `Price_History` & `Watchlist` tabs) |
| Delivery channel | Telegram Bot API (`mahesha_deal_finder_bot`) |
| Hosting & schedule | GitHub Actions — Daily at 08:00 UTC (09:00 CET) |
| Current status | Live & automated (v2) |
| Last updated | 28 December 2026 |

## Overview

`ai_deal_finder` is a fully automated, zero-cost, cloud-based AI shopping assistant that fetches live laptop listings across Amazon.in and Flipkart, extracts product metadata and logs daily prices into Google Sheets, and uses Gemini to deliver a clean, emoji-formatted price-drop alarm with direct clickable links straight to Telegram.

Designed to run completely hands-free on GitHub Actions, the pipeline logs every daily snapshot to the `Price_History` tab, compares current prices against each product's previous recorded low and target budget, and stays silent on Telegram unless a true price drop or target hit occurs.


1. **Multi-source data collection:** Queries SearchApi for live top listings from Amazon.in and Flipkart (`gl=in`).
2. **Direct link normalisation:** Preserves direct Amazon product links and ensures Flipkart URLs open directly on `flipkart.com` rather than redirecting through Google Shopping.
3. **LLM metadata extraction & price-history logging:** Uses `gemini-3.5-flash-lite` to extract Brand, Manufacturing Year, and Manufacturing Country, then batch-appends all rows to the `Price_History` tab in Google Sheets via `gspread`.
4. **Price-drop alarm & mobile delivery:** Compares each product against its previous lowest recorded price and `TARGET_BUDGET`, then formats alerted deals with `gemini-3.5-flash-lite` (no raw Markdown symbols like `**` or `###`) and pushes the alert—plus a read-only Google Sheet link—to Telegram with `disable_web_page_preview: true`.

## Features

- **Multi-source price comparison:** Fetches live results from both Amazon.in and Flipkart using a single SearchApi key.
- **Persistent Google Sheets database:** Logs daily product snapshots (`Date`, `Product Name`, `Brand / Company`, `Store`, `Price (INR)`, `Previous Low (INR)`, `Drop?`, `Mfg Year`, `Mfg Country`, `Official Link`) to the `Price_History` tab for easy mobile viewing.
- **Instant price-drop alarm:** Tracks each product's historical low and stays silent on Telegram when prices are unchanged, alerting only on true price drops or target budget hits.
- **Clean Telegram formatting:** Eliminates raw Markdown artefacts in favour of structured emojis, key spec highlights, and a `🏆 Best Pick` recommendation.
- **Direct clickable links:** Opens the exact laptop listing on mobile and desktop without regional Google Shopping redirects, alongside one read-only Google Sheet history link.
- **Zero-cost cloud automation:** Runs automatically every morning via GitHub Actions using encrypted repository secrets.
- **Manual on-demand triggers:** Supports `workflow_dispatch` so deals can be checked anytime with one click in GitHub.

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 (local development via `.venv`) |
| Live product data | [SearchApi](https://www.searchapi.io/) (`amazon_search` & `google_shopping`) |
| AI analysis | [Google Gemini API](https://ai.google.dev/) (`gemini-3.5-flash-lite`, `google-genai`) |
| Database & logging | [Google Sheets API](https://developers.google.com/sheets/api) & [Google Drive API](https://developers.google.com/drive/api) (`gspread`) |
| Messaging | [Telegram Bot API](https://core.telegram.org/bots/api) |
| HTTP & config | `requests`, `python-dotenv`, `urllib.parse`, `json`, `re`, `datetime` |
| Cloud orchestration | GitHub Actions (`ubuntu-latest`) |

## Repository structure

```text
ai_deal_finder/
├── .github/
│   └── workflows/
│       └── daily_deals.yml   # Daily 08:00 UTC schedule & manual trigger
├── .gitignore                # Excludes .env, service_account.json, .venv/, and __pycache__/
├── README.md                 # Project documentation
├── main.py                   # End-to-end fetch, Gemini analysis, Sheets logging & Telegram script
├── requirements.txt          # Python dependencies
└── service_account.json      # Local Google Cloud Service Account key (ignored by Git)
```

## Local setup and commands

### 1. Clone the repository

```bash
git clone https://github.com/maheshkn452-hub/ai_deal_finder.git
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

## Cloud deployment (GitHub Actions)

1. Push the repository to GitHub (kept **Private**).
2. Navigate to **Settings → Secrets and variables → Actions → New repository secret**.
3. Add the following five secrets:
   - `SEARCHAPI_KEY`
   - `GEMINI_API_KEY`
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `GOOGLE_CREDENTIALS_JSON` *(full JSON content of `service_account.json`)*
4. Open the **Actions** tab → **Daily AI Deal Finder** → **Run workflow** to trigger an immediate test.
5. Thereafter, the workflow executes automatically every day at `08:00 UTC` (`0 8 * * *`).

## Limitations and future improvements

- **SearchApi free tier:** Uses 2 credits per run (1 for Amazon, 1 for Flipkart).
- **Flipkart fallback:** Uses Google Shopping (`gl=in`) as there is no dedicated Flipkart engine; fallback search URLs are generated when direct store URLs are absent.
- **Metadata availability:** Manufacturing year and country are extracted by Gemini only when present in product titles; otherwise logged as `N/A`.
- **Planned enhancements:** Connect the `Watchlist` tab for multi-user, multi-category tracking (custom product queries, budgets, and Telegram Chat IDs from one shared sheet) and add Telegram inline buttons.

---

**Project status:** Deployed & running daily on GitHub Actions (v2).
