"""Configuration for the Long Tail due-diligence agent.

All thresholds and weights are public and documented so the risk score is
auditable: anyone can re-derive the score from the memo's evidence.
"""

VERSION = "0.1.0"

# --- API endpoints (all free, no key required for v1) -----------------------
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
# Pro endpoint for the complimentary Analyst key (Long Tail hackathon):
# a Pro key is rejected by the public endpoint (HTTP 400), it must go here.
COINGECKO_PRO_BASE = "https://pro-api.coingecko.com/api/v3"
GECKOTERMINAL_BASE = "https://api.geckoterminal.com/api/v2"
SOLANA_RPC_URLS = [
    "https://api.mainnet-beta.solana.com",
    "https://ssc-dao.genesysgo.net",
]
RUGCHECK_BASE = "https://api.rugcheck.xyz/v1"

# --- HTTP / rate-limit behaviour -------------------------------------------
HTTP_TIMEOUT = 20
HTTP_RETRIES = 2
# Minimum seconds between CoinGecko calls (free public API is rate-limited).
COINGECKO_MIN_INTERVAL = 2.0
GECKOTERMINAL_MIN_INTERVAL = 0.5

# --- Cache ------------------------------------------------------------------
# Disk cache TTLs (seconds). Prices move fast; market structure moves slowly.
CACHE_TTL_PRICE = 300          # 5 min for price-ish data
CACHE_TTL_MARKET = 3600        # 1 h for market data / pools
CACHE_TTL_STRUCTURE = 86400    # 24 h for mint authority / holder lists

# --- Risk model --------------------------------------------------------------
# score 0-100 per factor (0 = safest, 100 = riskiest). Weights sum to 1.
RISK_WEIGHTS = {
    "mint_authority": 0.20,
    "freeze_authority": 0.15,
    "top10_concentration": 0.20,
    "liquidity": 0.15,
    "volatility_drawdown": 0.10,
    "pool_age": 0.10,
    "activity": 0.10,
}

# Score bands: (upper bound inclusive, score)
TOP10_BANDS = [(20, 10), (35, 30), (50, 55), (65, 75), (100, 95)]
LIQUIDITY_BANDS = [  # absolute USD liquidity
    (50_000, 95), (250_000, 70), (1_000_000, 45), (5_000_000, 20), (float("inf"), 5),
]
VOL_BANDS = [  # annualised volatility %
    (50, 10), (100, 30), (200, 55), (float("inf"), 80),
]
DRAWDOWN_BANDS = [  # % below all-time high
    (30, 10), (60, 30), (90, 55), (float("inf"), 80),
]
POOL_AGE_BANDS = [  # days
    (7, 95), (30, 70), (90, 45), (365, 20), (float("inf"), 5),
]
ACTIVITY_BANDS = [  # 24h unique traders on the top pool
    (10, 95), (50, 75), (200, 55), (1000, 30), (float("inf"), 10),
]

# Overall-score labels.
SCORE_LABELS = [(20, "Low"), (40, "Moderate"), (60, "Elevated"), (80, "High"), (101, "Critical")]
