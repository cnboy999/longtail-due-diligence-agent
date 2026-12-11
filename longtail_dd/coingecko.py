"""CoinGecko public API client (free, no key).

Endpoints used (all on the free public API):
- GET /search                 ticker -> coin id
- GET /coins/solana/contract/{mint}   coin + market data by Solana address
- GET /coins/{id}/market_chart       30-day daily prices (volatility)
- GET /coins/markets?category=...    same-category comparables
"""

from . import config, http


class CoinGecko:
    def __init__(self, cache, api_key=None):
        self.cache = cache
        self.api_key = api_key
        # A Pro key is rejected by the public endpoint (HTTP 400); it must
        # go to the Pro endpoint. Without a key, use the free public API.
        self.base = (config.COINGECKO_PRO_BASE if api_key
                     else config.COINGECKO_BASE)

    def _get(self, path, params=None, ttl=config.CACHE_TTL_MARKET):
        url = self.base + path
        key = url + "|" + str(sorted((params or {}).items()))
        cached = self.cache.get(key, ttl)
        if cached is not None:
            return cached
        headers = {}
        # Pro key support (optional; v1 runs without a key).
        if self.api_key:
            params = dict(params or {})
            params["x_cg_pro_api_key"] = self.api_key
        data = http.get_json(url, params=params,
                             min_interval=config.COINGECKO_MIN_INTERVAL,
                             host_key="coingecko")
        self.cache.set(key, data)
        return data

    def search(self, query):
        """Return the raw /search payload for a ticker/name query."""
        return self._get("/search", params={"query": query},
                         ttl=config.CACHE_TTL_MARKET)

    def coin_by_contract(self, mint):
        """Coin + market data for a Solana contract address."""
        return self._get(f"/coins/solana/contract/{mint}",
                         ttl=config.CACHE_TTL_MARKET)

    def coin_detail(self, coin_id):
        """Full coin detail (includes platforms -> Solana contract address)."""
        return self._get(f"/coins/{coin_id}",
                         params={"localization": "false", "tickers": "false",
                                 "market_data": "false",
                                 "community_data": "false",
                                 "developer_data": "false",
                                 "sparkline": "false"},
                         ttl=config.CACHE_TTL_MARKET)

    def categories_list(self):
        """All CoinGecko categories: [{category_id, name}, ...]."""
        return self._get("/coins/categories/list",
                         ttl=config.CACHE_TTL_STRUCTURE)

    def category_id(self, display_name):
        """Map a category display name (e.g. 'Meme') to its slug id."""
        for row in self.categories_list():
            if row.get("name") == display_name:
                return row.get("category_id")
        return None

    def market_chart(self, coin_id, days=30):
        """Daily [timestamp_ms, price] pairs for the last `days` days."""
        data = self._get(f"/coins/{coin_id}/market_chart",
                         params={"vs_currency": "usd", "days": days,
                                 "interval": "daily"},
                         ttl=config.CACHE_TTL_MARKET)
        return data.get("prices", [])

    def markets_by_category(self, category, per_page=5):
        """Top coins in a CoinGecko category, by market cap."""
        return self._get("/coins/markets",
                         params={"vs_currency": "usd", "category": category,
                                 "order": "market_cap_desc",
                                 "per_page": per_page, "page": 1,
                                 "sparkline": "false",
                                 "price_change_percentage": "24h"},
                         ttl=config.CACHE_TTL_MARKET)
