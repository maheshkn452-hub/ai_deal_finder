import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus

import gspread
import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

SEARCHAPI_KEY = os.environ["SEARCHAPI_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

SHEET_URL = "https://docs.google.com/spreadsheets/d/10Qu4P0Px6SwD8DFjVlZzaK1IY1d35d8uXLw0popR1yc/edit"
QUERY = "laptop under 60000"
TARGET_BUDGET = 60000  # Strictly keep laptops <= ₹60,000
MAX_DEALS = 10  # Max deals to save to Sheet & display in Telegram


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


def clean_url(url: str) -> str:
    """Strip long Amazon tracking query parameters for cleaner alerts."""
    if "amazon." in url and "?" in url:
        return url.split("?")[0]
    return url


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


def fetch_google_shopping(query):
    params = {
        "engine": "google_shopping",
        "q": query,
        "gl": "in",
        "hl": "en",
        "api_key": SEARCHAPI_KEY,
    }
    resp = requests.get("https://www.searchapi.io/api/v1/search", params=params, timeout=30)
    resp.raise_for_status()
    items = []
    for p in resp.json().get("shopping_results", [])[:5]:
        title = p.get("title", "Unknown")
        source = str(p.get("source", "")).strip()
        store = f"Google Shopping ({source})" if source else "Google Shopping"
        direct_link = (
            p.get("link")
            or f"https://www.google.com/search?tbm=shop&q={quote_plus(title)}"
        )
        items.append({
            "title": title,
            "store": store,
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
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        data = json.loads(text)
        if isinstance(data, list) and len(data) == len(items):
            for item, meta in zip(items, data):
                if not meta.get("brand") or meta.get("brand") == "N/A":
                    meta["brand"] = item["title"].split()[0] if item["title"] else "Unknown"
            return data
        print(f"Warning: unexpected metadata JSON structure: {str(data)[:200]}")
    except Exception as e:
        print(f"extract_metadata_with_gemini error: {e}")

    return [
        {
            "brand": item["title"].split()[0] if item["title"] else "Unknown",
            "mfg_year": "N/A",
            "mfg_country": "N/A",
        }
        for item in items
    ]


def evaluate_deals_with_gemini(deal_candidates):
    """Score deals on Spec-per-Rupee and assign BUY NOW / GOOD DEAL / WAIT verdicts."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = (
        "You are a strict laptop hardware and pricing analyst for the Indian market.\n"
        "For each deal below, evaluate its specs relative to its price AND historical stats.\n"
        "Return a JSON array of objects in the exact same order, each with keys:\n"
        '- "specs_summary": concise string like "i5-13th | 16GB RAM | 512GB SSD"\n'
        '- "deal_score": float from 1.0 to 10.0 (weigh spec-per-rupee value and discount vs avg)\n'
        '- "verdict": strictly one of "BUY NOW", "GOOD DEAL", or "WAIT"\n'
        '- "reason": 1 concise sentence explaining why using specs and price stats\n\n'
        + json.dumps(deal_candidates, ensure_ascii=False)
    )
    try:
        res = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
        data = json.loads(text)
        if isinstance(data, list) and len(data) == len(deal_candidates):
            return data
        print(f"Warning: unexpected Gemini JSON structure: {str(data)[:200]}")
    except Exception as e:
        print(f"evaluate_deals_with_gemini error: {e}")

    return [
        {
            "specs_summary": "Specs in title",
            "deal_score": 0.0,
            "verdict": "GOOD DEAL",
            "reason": "Under ₹60,000 target budget.",
        }
        for _ in deal_candidates
    ]


def build_platform_summary(ranked_deals):
    """Compare Amazon.in, Flipkart, and Google Shopping to show which platform wins."""
    buckets = {}
    for d in ranked_deals:
        store = d["store"]
        if store == "Amazon.in":
            platform = "Amazon.in"
        elif store == "Flipkart":
            platform = "Flipkart"
        else:
            platform = "Google Shopping"
        buckets.setdefault(platform, []).append(d)

    lines = ["📊 PLATFORM COMPARISON (Under ₹60,000)"]
    best_platform = None
    best_avg_score = -1.0

    for platform in ["Amazon.in", "Flipkart", "Google Shopping"]:
        deals = buckets.get(platform, [])
        if not deals:
            continue
        top_deal = deals[0]  # Already sorted by highest deal_score
        avg_score = sum(x.get("deal_score", 0) for x in deals) / len(deals)
        if avg_score > best_avg_score:
            best_avg_score = avg_score
            best_platform = platform
        lines.append(
            f"• {platform}: {len(deals)} deal(s) | Avg Score: {avg_score:.1f}/10 "
            f"| Best: {top_deal['brand']} ₹{top_deal['price']:,.0f} ({top_deal['deal_score']}/10)"
        )

    if best_platform:
        lines.append(
            f"🏆 Winning Platform Today: {best_platform} (Avg {best_avg_score:.1f}/10)"
        )

    return "\n".join(lines)


def build_telegram_messages(top_deals):
    """Return 1+ Telegram messages (auto-split under 4096 chars) for the Top 10 deals."""
    best = top_deals[0]
    price_drops = [d for d in top_deals if d["is_drop"]]
    platform_summary = build_platform_summary(top_deals)

    drop_banner = (
        f"🔻 {len(price_drops)} PRICE DROP(S) DETECTED TODAY!\n\n"
        if price_drops
        else ""
    )

    header = (
        f"🚨 AI DEAL FINDER — TOP {len(top_deals)} DEALS (UNDER ₹{TARGET_BUDGET:,.0f})\n\n"
        f"{drop_banner}"
        f"{platform_summary}\n\n"
        f"🥇 Overall Best Deal: {best['brand']} on {best['store']} "
        f"(₹{best['price']:,.0f} | {best['deal_score']}/10 — {best['verdict']})\n"
    )

    blocks = []
    for idx, d in enumerate(top_deals, start=1):
        verdict = d["verdict"]
        badge = (
            "🟢"
            if verdict == "BUY NOW"
            else ("🟡" if verdict == "GOOD DEAL" else "⏳")
        )
        drop_tag = (
            f" | 🔻 PRICE DROP (-₹{d['prev_low'] - d['price']:,.0f})"
            if d["is_drop"]
            else ""
        )
        prev_text = (
            f"₹{d['prev_low']:,.0f}" if d["prev_low"] is not None else "First check"
        )
        avg_text = (
            f"₹{d['avg_price']:,.0f} ({d['delta_vs_avg']:+.1f}%)"
            if d["avg_price"] is not None
            else "N/A"
        )
        blocks.append(
            f"#{idx} {badge} {verdict} — Score: {d['deal_score']}/10{drop_tag}\n"
            f"🏪 Platform: {d['store']}\n"
            f"💻 {d['title']}\n"
            f"⚙️ {d['specs_summary']}\n"
            f"💰 ₹{d['price']:,.0f} (Low: {prev_text} | Avg: {avg_text})\n"
            f"💡 {d['reason']}\n"
            f"🔗 {clean_url(d['link'])}"
        )

    footer = f"\n\n📊 Synced {len(top_deals)} exact deals to Google Sheet:\n{SHEET_URL}"

    # Split cleanly at deal boundaries so no message exceeds Telegram's 4096-char limit
    messages = []
    current = header
    for block in blocks:
        candidate = f"{current}\n\n{block}"
        if len(candidate) > 3800:
            messages.append(current)
            current = block
        else:
            current = candidate

    if len(current) + len(footer) > 4000:
        messages.append(current)
        messages.append(footer.strip())
    else:
        messages.append(current + footer)

    return messages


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
    all_items = (
        fetch_amazon(QUERY)
        + fetch_flipkart(QUERY)
        + fetch_google_shopping(QUERY)
    )

    # Strictly keep valid priced laptops <= TARGET_BUDGET (₹60,000)
    under_budget = [
        i
        for i in all_items
        if i["price"] is not None and i["price"] <= TARGET_BUDGET
    ]

    # Deduplicate identical products (e.g. sponsored + organic Amazon listings)
    seen = set()
    unique_under_budget = []
    for i in under_budget:
        key = (i["title"].strip().lower(), i["store"])
        if key not in seen:
            seen.add(key)
            unique_under_budget.append(i)
    under_budget = unique_under_budget

    if not under_budget:
        print(f"No laptops found under ₹{TARGET_BUDGET:,.0f} today.")
        return

    metadata = extract_metadata_with_gemini(under_budget)
    sheet = get_sheet()
    records = sheet.get_all_records()

    # Deterministic history aggregation from Google Sheet
    price_history = {}
    for row in records:
        pname = str(row.get("Product Name", "")).strip().lower()
        pprice = parse_price(row.get("Price (INR)"))
        if pname and pprice is not None:
            price_history.setdefault(pname, []).append(pprice)

    candidates = []
    for item, meta in zip(under_budget, metadata):
        name = item["title"]
        price = item["price"]
        brand = meta.get("brand", "Unknown")
        hist = price_history.get(name.strip().lower(), [])
        prev_low = min(hist) if hist else None
        avg_price = (sum(hist) / len(hist)) if hist else None
        delta_vs_avg = (
            round(((price - avg_price) / avg_price) * 100, 1) if avg_price else 0.0
        )
        is_drop = prev_low is not None and price < prev_low

        candidates.append({
            "title": name,
            "brand": brand,
            "store": item["store"],
            "price": price,
            "prev_low": prev_low,
            "avg_price": round(avg_price, 0) if avg_price else None,
            "delta_vs_avg": delta_vs_avg,
            "target_budget": TARGET_BUDGET,
            "is_drop": is_drop,
            "mfg_year": meta.get("mfg_year", "N/A"),
            "mfg_country": meta.get("mfg_country", "N/A"),
            "link": item["link"],
        })

    # Score all under-₹60,000 candidates, then pick the Top 10 best deals
    evaluations = evaluate_deals_with_gemini(candidates)
    scored = [{**cand, **ev} for cand, ev in zip(candidates, evaluations)]
    top_deals = sorted(scored, key=lambda d: d.get("deal_score", 0), reverse=True)[:MAX_DEALS]

    # Log the EXACT SAME Top 10 deals to Google Sheet
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_rows = []
    for d in top_deals:
        if d["prev_low"] is None:
            status = "BASELINE"
        elif d["is_drop"]:
            status = f"YES (-{d['prev_low'] - d['price']:,.0f})"
        else:
            status = "NO"

        new_rows.append([
            today,
            d["title"],
            d["brand"],
            d["store"],
            d["price"],
            d["prev_low"] if d["prev_low"] is not None else d["price"],
            status,
            d["mfg_year"],
            d["mfg_country"],
            clean_url(d["link"]),
        ])

    sheet.append_rows(new_rows, value_input_option="USER_ENTERED")
    print(f"Logged exact Top {len(new_rows)} deals to Google Sheet.")

    # Send the EXACT SAME Top 10 deals to Telegram
    messages = build_telegram_messages(top_deals)
    for msg in messages:
        send_to_telegram(msg)
    print(
        f"Sent exact Top {len(top_deals)} deals across {len(messages)} Telegram message(s)."
    )


if __name__ == "__main__":
    main()
