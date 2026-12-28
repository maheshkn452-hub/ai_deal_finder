import os
import json
from urllib.parse import quote_plus
import requests
from dotenv import load_dotenv
from google import genai

# 1. Load secret keys from .env (or GitHub Actions secrets)
load_dotenv()
SEARCHAPI_KEY = os.getenv("SEARCHAPI_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


def fetch_amazon(query="laptop under 60000", amazon_domain="amazon.in"):
    """Fetch top 5 live results directly from Amazon."""
    url = "https://www.searchapi.io/api/v1/search"
    params = {
        "engine": "amazon_search",
        "amazon_domain": amazon_domain,  # use "amazon.fr" for France
        "q": query,
        "api_key": SEARCHAPI_KEY,
    }
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    items = data.get("organic_results", [])[:5]
    return [
        {
            "source": amazon_domain,
            "title": item.get("title"),
            "price": item.get("price"),
            "rating": item.get("rating"),
            "link": item.get("link"),
        }
        for item in items
    ]


def fetch_flipkart(query="laptop under 60000"):
    """Fetch top 5 live Flipkart listings via Google Shopping (India) with direct Flipkart links."""
    url = "https://www.searchapi.io/api/v1/search"
    params = {
        "engine": "google_shopping",
        "q": f"{query} flipkart",
        "gl": "in",
        "hl": "en",
        "api_key": SEARCHAPI_KEY,
    }
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    data = response.json()

    items = data.get("shopping_results", [])
    flipkart_items = [
        item for item in items
        if "flipkart" in (item.get("seller") or "").lower()
    ][:5]

    # Fallback to top 5 Indian shopping results if fewer than 5 are strictly Flipkart
    if not flipkart_items:
        flipkart_items = items[:5]

    return [
        {
            "source": item.get("seller") or "Flipkart",
            "title": item.get("title"),
            "price": item.get("price"),
            "rating": item.get("rating"),
            "link": (
                item.get("link")
                if item.get("link") and "google." not in item.get("link")
                else f"https://www.flipkart.com/search?q={quote_plus(item.get('title') or query)}"
            ),
        }
        for item in flipkart_items
    ]


def analyze_with_gemini(laptops):
    """Send all listings to Gemini and format a clean, emoji-only Telegram alert with links."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"""
You are a smart shopping assistant. Below are live laptop listings from Amazon and Flipkart.
Pick the single best deal overall and format the message specifically for Telegram.

Formatting rules (VERY IMPORTANT):
- Do NOT use any Markdown symbols like **, *, #, or ###.
- Use clean emojis/symbols instead (for example: 🏆, 💰, 🔗, ✅, 📋, 🔹).
- Keep the message short, neat, and easy to read on a phone screen.
- Include the exact URL from the "link" field without shortening or changing it.

Structure:
🏆 BEST DEAL OVERALL: [Title]
💰 Price: [Price] ([source])
🔗 Link: [link]

Why it wins:
✅ [Reason 1]
✅ [Reason 2]
✅ [Reason 3]

📋 OTHER OPTIONS:
🔹 [Title] ([source]) — [Price]
🔗 [link]
🔹 [Title] ([source]) — [Price]
🔗 [link]
🔹 [Title] ([source]) — [Price]
🔗 [link]
🔹 [Title] ([source]) — [Price]
🔗 [link]

Listings:
{json.dumps(laptops, indent=2)}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text


def send_to_telegram(message):
    """Send the Gemini summary directly to your Telegram."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": True,
    }
    response = requests.post(url, json=payload, timeout=30)
    response.raise_for_status()


if __name__ == "__main__":
    print("1. Fetching live laptops from Amazon & Flipkart...")
    amazon_laptops = fetch_amazon("laptop under 60000", amazon_domain="amazon.in")
    flipkart_laptops = fetch_flipkart("laptop under 60000")
    all_laptops = amazon_laptops + flipkart_laptops
    print(f"Found {len(amazon_laptops)} from Amazon and {len(flipkart_laptops)} from Flipkart/Google Shopping.\n")

    print("2. Asking Gemini to pick the best deal...")
    summary = analyze_with_gemini(all_laptops)
    print(summary)

    print("\n3. Sending summary to Telegram...")
    send_to_telegram(summary)
    print("Sent! Check your phone.")
