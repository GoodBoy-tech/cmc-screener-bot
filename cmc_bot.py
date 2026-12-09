#!/usr/bin/env python3
"""CMC Screener Bot — CoinMarketCap API Hackathon Round 2 entry.

A Telegram bot + CLI demo that screens crypto markets with live
CoinMarketCap data: top coins, 24h gainers/losers, price lookup,
global market metrics, and a custom screener filter.

CMC API endpoints used (https://pro-api.coinmarketcap.com):
  - GET /v1/cryptocurrency/listings/latest   (top coins, gainers, losers, screener)
  - GET /v1/cryptocurrency/quotes/latest     (price lookup by symbol)
  - GET /v1/global-metrics/quotes/latest     (total market cap, BTC dominance)

Usage:
  python3 cmc_bot.py --demo            # print sample outputs (mock data if no key)
  CMC_API_KEY=xxx python3 cmc_bot.py --demo   # demo against the live CMC API
  CMC_API_KEY=xxx TELEGRAM_BOT_TOKEN=yyy python3 cmc_bot.py   # run the Telegram bot

Keys are read from environment variables only — never hard-coded or committed.
Without a CMC key the bot runs on clearly-labelled mock data so the demo
still works end to end.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request

CMC_BASE = "https://pro-api.coinmarketcap.com"
CMC_API_KEY = os.environ.get("CMC_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()

# ---------------------------------------------------------------- mock data
MOCK_LISTINGS = [
    {"name": "Bitcoin", "symbol": "BTC", "cmc_rank": 1,
     "quote": {"USD": {"price": 97412.55, "percent_change_24h": 2.41,
                        "percent_change_7d": 5.87, "volume_24h": 48200000000,
                        "market_cap": 1925000000000}}},
    {"name": "Ethereum", "symbol": "ETH", "cmc_rank": 2,
     "quote": {"USD": {"price": 3418.20, "percent_change_24h": -1.12,
                        "percent_change_7d": 3.44, "volume_24h": 21400000000,
                        "market_cap": 411000000000}}},
    {"name": "Solana", "symbol": "SOL", "cmc_rank": 5,
     "quote": {"USD": {"price": 214.67, "percent_change_24h": 6.83,
                        "percent_change_7d": 11.20, "volume_24h": 4900000000,
                        "market_cap": 104000000000}}},
    {"name": "XRP", "symbol": "XRP", "cmc_rank": 4,
     "quote": {"USD": {"price": 2.31, "percent_change_24h": -3.95,
                        "percent_change_7d": -6.10, "volume_24h": 6100000000,
                        "market_cap": 132000000000}}},
    {"name": "Dogecoin", "symbol": "DOGE", "cmc_rank": 8,
     "quote": {"USD": {"price": 0.312, "percent_change_24h": 9.24,
                        "percent_change_7d": 14.02, "volume_24h": 3800000000,
                        "market_cap": 46000000000}}},
    {"name": "Cardano", "symbol": "ADA", "cmc_rank": 10,
     "quote": {"USD": {"price": 0.98, "percent_change_24h": -5.61,
                        "percent_change_7d": -2.88, "volume_24h": 920000000,
                        "market_cap": 34000000000}}},
]
MOCK_GLOBAL = {
    "total_market_cap": {"USD": 3410000000000},
    "total_volume_24h": {"USD": 148000000000},
    "btc_dominance": 56.4,
    "eth_dominance": 12.1,
    "active_cryptocurrencies": 10234,
}


# ---------------------------------------------------------------- CMC client
def cmc_get(path, params=None):
    """GET a CMC endpoint. Returns parsed JSON, or None on any failure."""
    if not CMC_API_KEY:
        return None
    url = CMC_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "X-CMC_PRO_API_KEY": CMC_API_KEY,
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # network, HTTP, JSON — caller falls back to mock
        print(f"[cmc] request failed for {path}: {exc}", file=sys.stderr)
        return None


def get_listings(limit=100):
    """Top coins by market cap. Returns (coins, is_live)."""
    data = cmc_get("/v1/cryptocurrency/listings/latest",
                   {"start": 1, "limit": limit, "convert": "USD"})
    if data and isinstance(data.get("data"), list) and data["data"]:
        return data["data"], True
    return MOCK_LISTINGS, False


def get_quote(symbol):
    """Latest quote for one symbol. Returns (coin_or_None, is_live)."""
    symbol = symbol.upper().strip()
    data = cmc_get("/v1/cryptocurrency/quotes/latest",
                   {"symbol": symbol, "convert": "USD"})
    if data and isinstance(data.get("data"), dict) and symbol in data["data"]:
        entry = data["data"][symbol]
        return (entry[0] if isinstance(entry, list) else entry), True
    for coin in MOCK_LISTINGS:
        if coin["symbol"] == symbol:
            return coin, False
    return None, False


def get_global():
    """Global market metrics. Returns (metrics_dict, is_live)."""
    data = cmc_get("/v1/global-metrics/quotes/latest", {"convert": "USD"})
    if data and isinstance(data.get("data"), dict):
        return data["data"], True
    return MOCK_GLOBAL, False


# ---------------------------------------------------------------- formatting
def fmt_price(p):
    if p is None:
        return "?"
    if p >= 1000:
        return f"${p:,.2f}"
    if p >= 1:
        return f"${p:,.3f}"
    if p >= 0.01:
        return f"${p:,.5f}"
    return f"${p:,.8f}".rstrip("0")


def fmt_big(n):
    if n is None:
        return "?"
    for unit, div in (("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(n) >= div:
            return f"${n / div:,.2f}{unit}"
    return f"${n:,.0f}"


def fmt_pct(p):
    if p is None:
        return "?"
    arrow = "▲" if p >= 0 else "▼"
    return f"{arrow} {p:+.2f}%"


def coin_line(c):
    q = c.get("quote", {}).get("USD", {})
    return (f"#{c.get('cmc_rank', '?')} {c.get('name', '?')} ({c.get('symbol', '?')})\n"
            f"   {fmt_price(q.get('price'))}  24h {fmt_pct(q.get('percent_change_24h'))}"
            f"  7d {fmt_pct(q.get('percent_change_7d'))}\n"
            f"   Vol 24h {fmt_big(q.get('volume_24h'))} · MCap {fmt_big(q.get('market_cap'))}")


def live_tag(is_live):
    return "📡 Live CMC data" if is_live else "🧪 Demo data (set CMC_API_KEY for live)"


# ---------------------------------------------------------------- commands
def cmd_top(n=10):
    coins, live = get_listings(limit=max(n, 10))
    lines = [f"🏆 Top {n} by market cap", live_tag(live), ""]
    lines += [coin_line(c) for c in coins[:n]]
    return "\n".join(lines)


def cmd_movers(kind="gainers", n=5):
    coins, live = get_listings(limit=100)
    def chg(c):
        return c.get("quote", {}).get("USD", {}).get("percent_change_24h") or 0
    coins.sort(key=chg, reverse=(kind == "gainers"))
    title = "🚀 Top gainers (24h)" if kind == "gainers" else "🔻 Top losers (24h)"
    lines = [title, live_tag(live), ""]
    lines += [coin_line(c) for c in coins[:n]]
    return "\n".join(lines)


def cmd_price(symbol):
    if not symbol:
        return "Usage: /harga BTC"
    coin, live = get_quote(symbol)
    if coin is None:
        return f"Symbol '{symbol.upper()}' not found. Try BTC, ETH, SOL…"
    return "\n".join([f"💲 {coin.get('name')} ({coin.get('symbol')})",
                      live_tag(live), "", coin_line(coin)])


def cmd_global():
    g, live = get_global()
    quote_usd = (g.get("quote") or {}).get("USD") or {}
    def usd(key):
        if key in quote_usd:
            return quote_usd.get(key)
        v = g.get(key)
        return v.get("USD") if isinstance(v, dict) else v
    return "\n".join([
        "🌍 Global crypto market", live_tag(live), "",
        f"Total market cap : {fmt_big(usd('total_market_cap'))}",
        f"Volume 24h       : {fmt_big(usd('total_volume_24h'))}",
        f"BTC dominance    : {round(g['btc_dominance'], 2) if isinstance(g.get('btc_dominance'), (int, float)) else g.get('btc_dominance', '?')}%",
        f"ETH dominance    : {round(g['eth_dominance'], 2) if isinstance(g.get('eth_dominance'), (int, float)) else g.get('eth_dominance', '?')}%",
        f"Active coins     : {g.get('active_cryptocurrencies', '?')}",
    ])


def cmd_screener(min_change=5.0, min_volume=1e9, n=10):
    """Coins moving at least min_change% in 24h with real volume behind them.

    If nothing passes the strict filter, show the strongest movers that
    clear the volume bar so the command always returns useful signal.
    """
    coins, live = get_listings(limit=100)
    hits = []
    for c in coins:
        q = c.get("quote", {}).get("USD", {})
        if abs(q.get("percent_change_24h") or 0) >= min_change and \
                (q.get("volume_24h") or 0) >= min_volume:
            hits.append(c)
    lines = [f"🔎 Screener: |24h change| ≥ {min_change}% and volume ≥ {fmt_big(min_volume)}",
             live_tag(live), ""]
    if hits:
        lines += [coin_line(c) for c in hits[:n]]
        return "\n".join(lines)
    movers = [c for c in coins
              if (c.get("quote", {}).get("USD", {}).get("volume_24h") or 0) >= min_volume]
    movers.sort(key=lambda c: abs(c.get("quote", {}).get("USD", {}).get("percent_change_24h") or 0),
                reverse=True)
    lines.append("No coin passes the strict filter right now — strongest movers with real volume:")
    lines.append("")
    lines += [coin_line(c) for c in movers[:5]] or ["No coins match right now."]
    return "\n".join(lines)


HELP = """🤖 CMC Screener Bot — live market screening powered by the CoinMarketCap API.

/top — top 10 coins by market cap
/gainers — biggest 24h gainers
/losers — biggest 24h losers
/harga BTC — price & stats for one coin
/global — total market cap, BTC dominance
/screener — coins moving ≥5% with ≥$1B volume
/help — this menu

Built for the CoinMarketCap API Hackathon (Markets & Trading Tools)."""


def handle(text):
    parts = (text or "").strip().split()
    if not parts:
        return HELP
    cmd = parts[0].lower().split("@")[0]
    arg = parts[1] if len(parts) > 1 else ""
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/top":
        return cmd_top()
    if cmd == "/gainers":
        return cmd_movers("gainers")
    if cmd == "/losers":
        return cmd_movers("losers")
    if cmd == "/harga":
        return cmd_price(arg)
    if cmd == "/global":
        return cmd_global()
    if cmd == "/screener":
        return cmd_screener()
    return "Unknown command.\n\n" + HELP


# ---------------------------------------------------------------- telegram
def tg(method, payload):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_bot():
    if not TELEGRAM_BOT_TOKEN:
        print("TELEGRAM_BOT_TOKEN is not set.", file=sys.stderr)
        return 1
    print("CMC Screener Bot running. Ctrl+C to stop.")
    offset = 0
    while True:
        try:
            data = tg("getUpdates", {"offset": offset, "timeout": 30})
            for upd in data.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                chat_id = (msg.get("chat") or {}).get("id")
                if chat_id and msg.get("text"):
                    tg("sendMessage", {"chat_id": chat_id,
                                       "text": handle(msg["text"])})
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            print(f"[tg] {exc}", file=sys.stderr)
            time.sleep(5)


def run_demo():
    print("=" * 60)
    print("CMC SCREENER BOT — DEMO")
    print("Live CMC API" if CMC_API_KEY else "Mock data (no CMC_API_KEY set)")
    print("=" * 60)
    for label, out in [
        ("HELP", handle("/help")),
        ("TOP", handle("/top")),
        ("GAINERS", handle("/gainers")),
        ("LOSERS", handle("/losers")),
        ("HARGA SOL", handle("/harga SOL")),
        ("GLOBAL", handle("/global")),
        ("SCREENER", handle("/screener")),
    ]:
        print(f"\n--- {label} ---\n{out}")
    return 0


if __name__ == "__main__":
    sys.exit(run_demo() if "--demo" in sys.argv else run_bot())
