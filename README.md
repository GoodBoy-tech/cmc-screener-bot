# CMC Screener Bot

A Telegram bot that screens crypto markets with live CoinMarketCap data —
built for the **CoinMarketCap API Hackathon Round 2** (Markets & Trading Tools track).

**Try it live:** [@cmc_screener_bot](https://t.me/cmc_screener_bot) on Telegram.

## What it does

| Command | Result |
|---|---|
| `/top` | Top 10 coins by market cap with price, 24h/7d change, volume |
| `/gainers` | Biggest 24h gainers among the top 100 |
| `/losers` | Biggest 24h losers among the top 100 |
| `/harga BTC` | Price, change, volume and market cap for one coin |
| `/global` | Total market cap, 24h volume, BTC/ETH dominance |
| `/screener` | Coins moving ≥5% in 24h with ≥$1B volume — momentum with real money behind it |

## CoinMarketCap API endpoints used

- `GET /v1/cryptocurrency/listings/latest` — top coins, gainers/losers, screener
- `GET /v1/cryptocurrency/quotes/latest` — single-coin price lookup
- `GET /v1/global-metrics/quotes/latest` — global market metrics

Base URL: `https://pro-api.coinmarketcap.com`, authenticated with the
`X-CMC_PRO_API_KEY` header.

## Run it

Requires Python 3.9+ — standard library only, nothing to install.

```bash
# Demo in the terminal (mock data until a key is set)
python3 cmc_bot.py --demo

# Demo against the live CoinMarketCap API
CMC_API_KEY=your_key python3 cmc_bot.py --demo

# Run the Telegram bot (create a bot with @BotFather first)
CMC_API_KEY=your_key TELEGRAM_BOT_TOKEN=your_token python3 cmc_bot.py
```

API keys are read from environment variables only and are never committed.
Without a CMC key the bot serves clearly-labelled demo data so every
command still works end to end.

## Design notes

- **One file, zero dependencies** — runs anywhere Python 3 runs.
- **Graceful fallback** — if the API is unreachable the bot answers with
  demo data and says so, instead of crashing.
- **Screener logic** — a coin must move at least 5% *and* trade at least
  $1B in 24h, filtering out thin, noisy moves.    When nothing passes the strict filter, the bot shows the strongest movers that clear the volume bar instead of an empty answer.
When nothing passes the strict filter, the bot shows the strongest movers that clear the volume bar instead of an empty answer.

## What the CMC API made possible — and where it got in the way

Made possible: a single `listings/latest` call returns price, 24h/7d
change, volume and market cap for the whole top 100, so gainers, losers
and the screener all come from one request — the bot stays fast and
cheap on credits. `global-metrics/quotes/latest` gives total market cap
and BTC/ETH dominance in one call, which is exactly what `/global`
needs.

Got in the way: on the Basic plan every call costs credits and the
listings window is limited, so the screener can only scan the top 100
rather than the full market. Response fields are nested under
`quote.USD` (e.g. total market cap lives at `quote.USD.total_market_cap`),
which is easy to misread on the first pass. The bot handles both by
caching nothing it does not need, reading the nested fields explicitly,
and falling back to labelled demo data when a call fails.
