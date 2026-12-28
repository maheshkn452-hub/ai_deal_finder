1. **Multi-source data collection:** Queries SearchApi for live top listings from Amazon.in and Flipkart (`gl=in`).
2. **Direct link normalisation:** Preserves direct Amazon product links and ensures Flipkart URLs open directly on `flipkart.com` rather than redirecting through Google Shopping.
3. **LLM evaluation & formatting:** Sends structured JSON listings to `gemini-3.5-flash-lite` with strict plain-text + emoji formatting instructions (no raw Markdown symbols like `**` or `###`).
4. **Mobile delivery:** Pushes the final alert to Telegram with `disable_web_page_preview: true` for a compact, readable phone layout.

## Features

- **Multi-source price comparison:** Fetches live results from both Amazon.in and Flipkart using a single SearchApi key.
- **Clean Telegram formatting:** Eliminates raw Markdown artefacts in favour of structured emojis and scannable bullet points.
- **Direct clickable links:** Opens the exact laptop listing on mobile and desktop without regional Google Shopping redirects.
- **Zero-cost cloud automation:** Runs automatically every morning via GitHub Actions using encrypted repository secrets.
- **Manual on-demand triggers:** Supports `workflow_dispatch` so deals can be checked anytime with one click in GitHub.

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 (local development via `.venv`) |
| Live product data | [SearchApi](https://www.searchapi.io/) (`amazon_search` & `google_shopping`) |
| AI analysis | [Google Gemini API](https://ai.google.dev/) (`gemini-3.5-flash-lite`, `google-genai`) |
| Messaging | [Telegram Bot API](https://core.telegram.org/bots/api) |
| HTTP & config | `requests`, `python-dotenv`, `urllib.parse` |
| Cloud orchestration | GitHub Actions (`ubuntu-latest`) |

## Repository structure

```text
ai_deal_finder/
├── .github/
│   └── workflows/
│       └── daily_deals.yml   # Daily 08:00 UTC schedule & manual trigger
├── .gitignore                # Excludes .env, .venv/, and __pycache__/
├── README.md                 # Project documentation
├── main.py                   # End-to-end fetch, Gemini analysis & Telegram script
└── requirements.txt          # Python dependencies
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
3. Add the following four secrets:
   - `SEARCHAPI_KEY`
   - `GEMINI_API_KEY`
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
4. Open the **Actions** tab → **Daily AI Deal Finder** → **Run workflow** to trigger an immediate test.
5. Thereafter, the workflow executes automatically every day at `08:00 UTC` (`0 8 * * *`).

## Limitations and future improvements

- **SearchApi free tier:** Uses 2 credits per run (1 for Amazon, 1 for Flipkart).
- **Flipkart fallback:** Uses Google Shopping (`gl=in`) as there is no dedicated Flipkart engine; fallback search URLs are generated when direct store URLs are absent.
- **Planned enhancements:** Add price-history tracking to alert only on true price drops, support custom product categories via CLI arguments, and add Telegram inline buttons.

---

**Project status:** Deployed & running daily on GitHub Actions.
