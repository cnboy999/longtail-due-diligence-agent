# Long Tail Due-Diligence Agent

**Long Tail: CoinGecko API Hackathon — AI Agents track (Superteam × CoinGecko)**

Give it a Solana token ticker or mint address. It gathers live data from the
CoinGecko API, GeckoTerminal, Solana RPC and RugCheck, then writes a short
due-diligence memo where **every figure links to its source** — plus an
**auditable risk score** that scores each risk factor separately and cites
the underlying data. No generic summary, no invented numbers.

![Risk chart](docs/screenshot-risk-chart.png)

## Demo results (8 Dec 2026, live data)

| Token | Risk score | Label | Sharpest finding |
|---|---:|---|---|
| BONK | 22.3/100 | Moderate | Top-10 holders own 41.0% of supply |
| JUP | 29.5/100 | Moderate | Top-10 holders own 64.7% of supply |
| RAY | 30.1/100 | Moderate | ⚠️ Top-10 holders own 77.9% (factor 95/100) |

Full memos: [BONK](demo/memos/bonk.md) · [JUP](demo/memos/jup.md) · [RAY](demo/memos/ray.md)

## Quick start

```bash
git clone https://github.com/cnboy999/longtail-due-diligence-agent
cd longtail-dd
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Ticker or Solana mint address:
python cli.py BONK
python cli.py JUP --out memo.md --html memo.html
python cli.py DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --json report.json
```

No API key is needed: the agent runs on the free public CoinGecko API,
GeckoTerminal, Solana public RPC and RugCheck. If you have a CoinGecko Pro
key (or the complimentary Analyst key from the hackathon), set it in `.env`
— see `.env.example`. **Never commit a real key.**

```bash
# Reproduce the three demo memos:
python demo/run_demo.py

# Regenerate the README screenshots:
python demo/make_screenshots.py

# Unit tests (risk engine, no network):
python tests/run_tests.py
```

![CLI](docs/screenshot-cli.png)

## What it does

1. **Resolves the input.** A Solana address is used directly. A ticker is
   resolved through CoinGecko `/search` → coin detail → its Solana contract
   address.
2. **Gathers data from four live sources** (all free, no key):
   - CoinGecko: price, market cap, FDV, 24h volume, ATH, 24h/30d changes,
     30-day daily prices, same-category comparables.
   - GeckoTerminal: token price/FDV/volume, pools (liquidity, age,
     24h traders), OHLCV.
   - Solana RPC: mint-account decode (mint authority / freeze authority),
     total supply, largest accounts (best effort).
   - RugCheck: top-20 holders with % of supply, detected risks, total
     market liquidity, total holders.
3. **Scores seven risk factors** (see below) and writes a Markdown memo
   (+ an HTML twin) with a verdict, a factor table, key figures, same-
   category comparables, methodology and a sources list.

![Memo preview](docs/screenshot-memo.png)

## How the risk score works (the hook)

The score is a weighted average of seven factors, each scored 0–100
(0 = safest, 100 = riskiest) against published bands. A factor whose data
is unavailable is excluded from the average and marked as such — it is
never guessed. Overall bands: 0–19 Low, 20–39 Moderate, 40–59 Elevated,
60–79 High, 80–100 Critical.

| Factor | Weight | What it measures | Key bands |
|---|---:|---|---|
| Mint authority | 20% | Can the team print more tokens? | revoked 0, live 100 |
| Freeze authority | 15% | Can the team freeze wallets? | revoked 0, live 100 |
| Top-10 concentration | 20% | Top-10 share of supply | ≤20% → 10, >65% → 95 |
| Liquidity | 15% | Total market liquidity (USD) | ≥$5M → 5, <$50K → 95 |
| Volatility / drawdown | 10% | 30d annualised volatility + drawdown from ATH | <50% vol → 10, >200% → 80 |
| Pool age | 10% | Age of the oldest liquidity pool | >1y → 5, <7d → 95 |
| Activity | 10% | 24h unique traders on the top pool | ≥1000 → 10, <10 → 95 |

Any factor at 90+ (or a live mint/freeze authority) is listed as a
**critical flag** in the verdict. All bands and weights live in
`longtail_dd/config.py`, so the score can be re-derived by hand from the
memo's evidence.

### Data-quality guard

Upstream data is sanity-checked, not blindly trusted. Example found while
building: RugCheck reported $169B of market liquidity for RAY — about
51,000% of its market cap. The agent rejects implausible liquidity
(> $50B, or > 10× market cap) and falls back to GeckoTerminal's total
reserve ($6.8M for RAY). The memo always cites the source actually used.

## How CoinGecko API is used

CoinGecko is the core data source. Every price, market-cap, volume, ATH
and history figure in the memo comes from the CoinGecko public API:

- `GET /search` — resolve a ticker to a coin id.
- `GET /coins/{id}` — coin detail, including the Solana contract address.
- `GET /coins/solana/contract/{mint}` — coin + market data by mint address.
- `GET /coins/{id}/market_chart?days=30` — daily prices for the 30-day
  volatility calculation.
- `GET /coins/markets?category=...` — same-category comparables
  (top 5 by market cap).
- `GET /coins/categories/list` — map category names to slugs.

GeckoTerminal (CoinGecko's onchain API) supplies the Solana pool data:
token price/FDV/volume, pools with liquidity, creation dates and 24h
trader counts. The agent works without any key; a complimentary Analyst
key (hackathon access form, by 12 Dec 23:59 UTC) only raises rate limits.

## How Solana is used

Solana is not a label — the agent reads Solana itself:

- **Mint authority / freeze authority**: the agent fetches the mint
  account via Solana JSON-RPC `getAccountInfo` and decodes the 82-byte
  Mint layout onchain. A live mint authority means the team can print
  more tokens; a live freeze authority means it can freeze wallets.
  These are the two heaviest risk factors (35% of the score combined).
- **Supply and holders**: `getTokenSupply` cross-checks total supply;
  `getTokenLargestAccounts` is attempted (public RPCs rate-limit it, so
  RugCheck's holder list is the primary source and the RPC result is a
  cross-check when available).
- **Pools and prices**: every pool queried is a Solana pool
  (GeckoTerminal `networks/solana`), and every token is a Solana mint.

## Project structure

```
cli.py                    # python cli.py BONK
longtail_dd/
  agent.py                # orchestrator: resolve -> gather -> score -> memo
  coingecko.py            # CoinGecko public API client
  geckoterminal.py        # GeckoTerminal API client
  solana_rpc.py           # Solana JSON-RPC + Mint decoder
  rugcheck.py             # RugCheck report client
  risk.py                 # auditable risk-score engine
  memo.py                 # Markdown + HTML memo renderer
  http.py / cache.py      # retries, rate-limit pacing, disk cache
  config.py               # endpoints, weights, score bands (public)
demo/
  run_demo.py             # regenerate the three demo memos
  make_screenshots.py     # regenerate docs/*.png
  memos/                  # BONK / JUP / RAY memos (Markdown + HTML + JSON)
tests/
  run_tests.py            # risk-engine unit tests (no network)
docs/
  screenshot-risk-chart.png  screenshot-memo.png  screenshot-cli.png
```

## Built for the hackathon

Built 1–15 December 2026 for the Long Tail: CoinGecko API Hackathon,
AI Agents track. New work: this is not a reskin of the Builder Kit's
24/7 market-agent recipe — that agent watches the market; this one
audits a token before you touch it, and the risk score is the product.

## Disclaimer

Not financial advice. Figures come from the APIs listed above at
generation time and can move within seconds; verify before acting.
