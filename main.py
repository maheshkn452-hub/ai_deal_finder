import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

import gspread
import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

SEARCHAPI_KEY = os.environ["SEARCHAPI_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

SHEET_URL = "https://docs.google.com/spreadsheets/d/10Qu4P0Px6SwD8DFjVlZzaK1IY1d35d8uXLw0popR1yc/edit"
QUERY = "laptop under 60000"
TARGET_BUDGET = 60000  # Instant alert if price <= this amount (INR)


def get_sheet():
    """Authenticate using GitHub Secret in the cloud, or local service_account.json."""
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if creds_json:
        gc = gspread.service_account_from_dict(json.loads(creds_json))
    else:
        gc = gspread.service_account(filename="service_account.json")
    return gc.open_by_url(SHEET_URL).worksheet("Price_History")


def parse_price(price_val):
    digits = re.sub(r"[^\d.]", "", str(price_val or ""))
    return float(digits) if digits else None


def fetch_amazon(query):
    params = {
        "engine": "amazon_search",
        "amazon_domain": "amazon.in",
        "q": query,
        "api_key": SEARCHAPI_KEY,
    }
    resp = requests.get("https://www.searchapi.io/api/v1/search", params=params, timeout=30)
    resp.raise_for_status()
    items = []
    for p in resp.json().get("organic_results", [])[:5]:
        items.append({
            "title": p.get("title", "Unknown"),
            "store": "Amazon.in",
            "price": parse_price(p.get("price")),
            "link": p.get("link", ""),
        })
    return items


def fetch_flipkart(query):
    params = {
        "engine": "google_shopping",
        "q": f"{query} flipkart",
        "gl": "in",
        "hl": "en",
        "api_key": SEARCHAPI_KEY,
    }
    resp = requests.get("https://www.searchapi.io/api/v1/search", params=params, timeout=30)
    resp.raise_for_status()
    items = []
    for p in resp.json().get("shopping_results", [])[:5]:
        title = p.get("title", "Unknown")
        direct_link = p.get("link") or f"https://www.flipkart.com/search?q={quote_plus(title)}"
        if "google.com" in direct_link:
            direct_link = f"https://www.flipkart.com/search?q={quote_plus(title)}"
        items.append({
            "title": title,
            "store": "Flipkart",
            "price": parse_price(p.get("price")),
            "link": direct_link,
        })
    return items


def extract_metadata_with_gemini(items):
    """Extract Brand, Mfg Year, and Mfg Country (if mentioned) for each product."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    titles = [item["title"] for item in items]
    prompt = (
        "For each product title below, return a JSON array of objects with keys: "
        '"brand", "mfg_year", "mfg_country". Use "N/A" if not mentioned. '
        "Return ONLY valid JSON, no markdown.\n\n"
        + json.dumps(titles, ensure_ascii=False)
    )
    try:
        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(text)
    except Exception:
        return [{"brand": "N/A", "mfg_year": "N/A", "mfg_country": "N/A"} for _ in items]


def format_deals_with_gemini(alerts):
    """Format alerted deals into a clean, rich mobile summary for Telegram."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        "Format these laptop price-drop deals into a clean, easy-to-read Telegram message "
        "for a mobile phone (no markdown bold/asterisks). For each deal, show:\n"
        "💻 Model Name\n"
        "🏷️ Brand | Store\n"
        "💰 Current Price (vs Previous Low)\n"
        "✨ 1-line key spec highlight\n"
        "🔗 Direct Link\n\n"
        "End with a 1-line '🏆 Best Pick' recommendation.\n\n"
        + "\n\n".join(alerts[:5])
    )
    res = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return res.text.strip()


def send_to_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    requests.post(
        url,
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": text,
            "disable_web_page_preview": True,
        },
        timeout=30,
    ).raise_for_status()


def main():
    all_items = fetch_amazon(QUERY) + fetch_flipkart(QUERY)
    valid_items = [i for i in all_items if i["price"] is not None]
    if not valid_items:
        print("No valid priced items found today.")
        return

    metadata = extract_metadata_with_gemini(valid_items)
    sheet = get_sheet()
    records = sheet.get_all_records()

    # Map each product name to its previous lowest recorded price
    prev_lows = {}
    for row in records:
        pname = str(row.get("Product Name", "")).strip().lower()
        pprice = parse_price(row.get("Price (INR)"))
        if pname and pprice is not None:
            if pname not in prev_lows or pprice < prev_lows[pname]:
                prev_lows[pname] = pprice

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_rows = []
    alerts = []

    for item, meta in zip(valid_items, metadata):
        name = item["title"]
        price = item["price"]
        brand = meta.get("brand", "N/A")
        prev_low = prev_lows.get(name.strip().lower())

        is_drop = prev_low is not None and price < prev_low
        is_target_hit = TARGET_BUDGET is not None and price <= TARGET_BUDGET

        if prev_low is None:
            status = "BASELINE"
        elif is_drop:
            status = f"YES (-{prev_low - price:,.0f})"
        else:
            status = "NO"

        new_rows.append([
            today,
            name,
            brand,
            item["store"],
            price,
            prev_low if prev_low is not None else price,
            status,
            meta.get("mfg_year", "N/A"),
            meta.get("mfg_country", "N/A"),
            item["link"],
        ])

        if is_drop or is_target_hit:
            prev_text = f"₹{prev_low:,.0f}" if prev_low is not None else "First check"
            alerts.append(
                f"💻 {name}\n"
                f"🏷️ Brand: {brand} | Store: {item['store']}\n"
                f"💰 ₹{price:,.0f} (Prev low: {prev_text})\n"
                f"🔗 {item['link']}"
            )

    # Batch-append all rows in a single API call
    sheet.append_rows(new_rows, value_input_option="USER_ENTERED")
    print(f"Logged {len(new_rows)} rows to Google Sheet.")

    if alerts:
        summary = format_deals_with_gemini(alerts)
        message = (
            "🚨 PRICE DROP ALARM!\n\n"
            + summary
            + f"\n\n📊 Full Price History ({len(new_rows)} laptops tracked):\n{SHEET_URL}"
        )
        send_to_telegram(message)
        print(f"Sent formatted summary for {len(alerts)} alert(s) to Telegram.")
    else:
        print("No price drops today. Staying silent on Telegram.")


if __name__ == "__main__":
    main()
