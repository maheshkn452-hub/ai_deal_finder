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


def clean_url(url: str) -> str:
  """Strip long Amazon/Flipkart tracking query parameters for cleaner alerts."""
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
  resp = requests.get(
      "https://www.searchapi.io/api/v1/search", params=params, timeout=30
  )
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
  resp = requests.get(
      "https://www.searchapi.io/api/v1/search", params=params, timeout=30
  )
  resp.raise_for_status()
  items = []
  for p in resp.json().get("shopping_results", [])[:5]:
    title = p.get("title", "Unknown")
    direct_link = (
        p.get("link") or f"https://www.flipkart.com/search?q={quote_plus(title)}"
    )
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
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.0,
        ),
    )
    text = res.text.strip().removeprefix("```json").removesuffix("```").strip()
    return json.loads(text)
  except Exception as e:
    print(f"extract_metadata_with_gemini error: {e}")
    return [
        {"brand": "N/A", "mfg_year": "N/A", "mfg_country": "N/A"} for _ in items
    ]


def evaluate_deals_with_gemini(deal_candidates):
  """Score deals on Spec-per-Rupee and assign BUY NOW / GOOD DEAL / WAIT verdicts."""
  client = genai.Client(api_key=GEMINI_API_KEY)
  prompt = (
      "You are a strict laptop hardware and pricing analyst for the Indian"
      " market.\nFor each deal below, evaluate its specs relative to its price"
      " AND historical stats.\nReturn a JSON array of objects in the exact same"
      " order, each with keys:\n- \"specs_summary\": concise string like"
      ' "i5-13th | 16GB RAM | 512GB SSD"\n- "deal_score": float from 1.0 to'
      " 10.0 (weigh spec-per-rupee value and discount vs avg)\n- \"verdict\":"
      ' strictly one of "BUY NOW", "GOOD DEAL", or "WAIT"\n- "reason": 1'
      " concise sentence explaining why using specs and price stats\n\n"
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
          "reason": "Price dropped or hit target budget.",
      }
      for _ in deal_candidates
  ]


def build_telegram_message(evaluated_deals, total_tracked):
  """Build a crisp, mobile-friendly Telegram alert sorted by highest Deal Score."""
  ranked = sorted(
      evaluated_deals, key=lambda d: d.get("deal_score", 0), reverse=True
  )
  blocks = []
  for d in ranked[:5]:
    verdict = d["verdict"]
    badge = (
        "🟢"
        if verdict == "BUY NOW"
        else ("🟡" if verdict == "GOOD DEAL" else "⏳")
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
        f"{badge} {verdict} — Deal Score: {d['deal_score']}/10\n"
        f"💻 {d['title']}\n"
        f"⚙️ {d['specs_summary']}\n"
        f"🏷️ {d['brand']} | {d['store']}\n"
        f"💰 ₹{d['price']:,.0f} (Low: {prev_text} | Avg: {avg_text})\n"
        f"💡 {d['reason']}\n"
        f"🔗 {clean_url(d['link'])}"
    )

  best = ranked[0]
  header = "🚨 AI DEAL FINDER — SMART VERDICT\n\n"
  footer = (
      f"\n\n🏆 Best Pick: {best['brand']} ({best['deal_score']}/10 —"
      f" {best['verdict']})\n📊 Full Price History ({total_tracked} laptops"
      f" tracked):\n{SHEET_URL}"
  )
  return header + "\n\n".join(blocks) + footer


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

  # Deterministic history aggregation: track all recorded prices per product
  price_history = {}
  for row in records:
    pname = str(row.get("Product Name", "")).strip().lower()
    pprice = parse_price(row.get("Price (INR)"))
    if pname and pprice is not None:
      price_history.setdefault(pname, []).append(pprice)

  today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
  new_rows = []
  deal_candidates = []

  for item, meta in zip(valid_items, metadata):
    name = item["title"]
    price = item["price"]
    brand = meta.get("brand", "N/A")
    hist = price_history.get(name.strip().lower(), [])
    prev_low = min(hist) if hist else None
    avg_price = (sum(hist) / len(hist)) if hist else None
    delta_vs_avg = (
        round(((price - avg_price) / avg_price) * 100, 1) if avg_price else 0.0
    )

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
        clean_url(item["link"]),
    ])

    if is_drop or is_target_hit:
      deal_candidates.append({
          "title": name,
          "brand": brand,
          "store": item["store"],
          "price": price,
          "prev_low": prev_low,
          "avg_price": round(avg_price, 0) if avg_price else None,
          "delta_vs_avg": delta_vs_avg,
          "target_budget": TARGET_BUDGET,
          "link": item["link"],
      })

  # Batch-append all rows in a single API call
  sheet.append_rows(new_rows, value_input_option="USER_ENTERED")
  print(f"Logged {len(new_rows)} rows to Google Sheet.")

  if deal_candidates:
    evaluations = evaluate_deals_with_gemini(deal_candidates[:5])
    merged = [
        {**cand, **ev} for cand, ev in zip(deal_candidates[:5], evaluations)
    ]
    message = build_telegram_message(merged, len(new_rows))
    send_to_telegram(message)
    print(f"Sent scored verdicts for {len(merged)} alert(s) to Telegram.")
  else:
    print("No price drops today. Staying silent on Telegram.")


if __name__ == "__main__":
  main()
