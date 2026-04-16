import os
import requests
from flask import Flask, render_template, request, jsonify
from groq import Groq
from dotenv import load_dotenv
load_dotenv()
app = Flask(__name__)
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
ALPHA_VANTAGE_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")
SYSTEM_PROMPT = """You are a specialized Stock Market Insights Bot.
You ONLY answer questions about stocks and financial markets.
You will be given real live stock data fetched from Alpha Vantage API.
Use this real data to give accurate, helpful answers.
If the user asks about ANYTHING unrelated to stocks or financial markets, respond ONLY with:
"I am a Stock Market Insights Bot and can only assist with stock market topics."
Always include:
1. The real data provided to you
2. Brief analysis and context
3. Key metrics (P/E, market cap, trend if available)
4. Risk disclaimer for buy/sell advice"""
def get_stock_price(symbol):
    """Fetch real-time stock price from Alpha Vantage"""
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol.upper(),
        "apikey": ALPHA_VANTAGE_KEY
    }
    try:
        response = requests.get(url, params=params)
        data = response.json()
        quote = data.get("Global Quote", {})
        if quote:
            return {
                "symbol": quote.get("01. symbol", symbol),
                "price": quote.get("05. price", "N/A"),
                "change": quote.get("09. change", "N/A"),
                "change_percent": quote.get("10. change percent", "N/A"),
                "high": quote.get("03. high", "N/A"),
                "low": quote.get("04. low", "N/A"),
                "volume": quote.get("06. volume", "N/A"),
                "previous_close": quote.get("08. previous close", "N/A")
            }
    except Exception as e:
        print(f"Alpha Vantage Error: {e}")
    return None
def get_company_overview(symbol):
    """Fetch company overview from Alpha Vantage"""
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "OVERVIEW",
        "symbol": symbol.upper(),
        "apikey": ALPHA_VANTAGE_KEY
    }
    try:
        response = requests.get(url, params=params)
        data = response.json()
        if data and "Symbol" in data:
            return {
                "name": data.get("Name", "N/A"),
                "sector": data.get("Sector", "N/A"),
                "industry": data.get("Industry", "N/A"),
                "market_cap": data.get("MarketCapitalization", "N/A"),
                "pe_ratio": data.get("PERatio", "N/A"),
                "52_week_high": data.get("52WeekHigh", "N/A"),
                "52_week_low": data.get("52WeekLow", "N/A"),
                "dividend_yield": data.get("DividendYield", "N/A"),
                "description": data.get("Description", "N/A")[:300]
            }
    except Exception as e:
        print(f"Overview Error: {e}")
    return None
def extract_stock_symbol(message):
    """Extract stock symbol from user message"""
    common_stocks = {
        "apple": "AAPL", "tesla": "TSLA", "microsoft": "MSFT",
        "google": "GOOGL", "alphabet": "GOOGL", "amazon": "AMZN",
        "nvidia": "NVDA", "meta": "META", "facebook": "META",
        "netflix": "NFLX", "amd": "AMD", "intel": "INTC",
        "disney": "DIS", "nike": "NKE", "coca cola": "KO",
        "samsung": "SSNLF", "bitcoin": "BTC", "ethereum": "ETH"
    }
    message_lower = message.lower()
    for name, symbol in common_stocks.items():
        if name in message_lower:
            return symbol
    words = message.upper().split()
    for word in words:
        clean = ''.join(filter(str.isalpha, word))
        if 2 <= len(clean) <= 5 and clean.isupper():
            return clean
    return None
@app.route("/")
def index():
    return render_template("index.html")
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "").strip()
    if not user_message:
        return jsonify({"error": "No message provided"}), 400
    try:
        stock_data_context = ""
        symbol = extract_stock_symbol(user_message)
        if symbol:
            price_data = get_stock_price(symbol)
            overview_data = get_company_overview(symbol)
            if price_data:
                stock_data_context += f"""
REAL LIVE STOCK DATA FOR {symbol}:
- Current Price: ${price_data['price']}
- Change: {price_data['change']} ({price_data['change_percent']})
- Today High: ${price_data['high']}
- Today Low: ${price_data['low']}
- Volume: {price_data['volume']}
- Previous Close: ${price_data['previous_close']}
"""
            if overview_data:
                stock_data_context += f"""
COMPANY OVERVIEW:
- Company: {overview_data['name']}
- Sector: {overview_data['sector']}
- Industry: {overview_data['industry']}
- Market Cap: ${overview_data['market_cap']}
- P/E Ratio: {overview_data['pe_ratio']}
- 52 Week High: ${overview_data['52_week_high']}
- 52 Week Low: ${overview_data['52_week_low']}
- Dividend Yield: {overview_data['dividend_yield']}
"""
        full_message = user_message
        if stock_data_context:
            full_message = f"{stock_data_context}\n\nUser Question: {user_message}"

        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": full_message}
            ],
            max_tokens=1024,
            temperature=0.7
        )
        reply = response.choices[0].message.content
        return jsonify({
            "reply": reply,
            "stock_data": price_data if symbol and price_data else None,
            "symbol": symbol
        })
    except Exception as e:
        print(f"ERROR: {e}")
        return jsonify({"error": str(e)}), 500
@app.route("/stock/<symbol>")
def get_stock(symbol):
    """Direct endpoint to get stock data"""
    price_data = get_stock_price(symbol)
    if price_data:
        return jsonify(price_data)
    return jsonify({"error": "Stock not found"}), 404
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)