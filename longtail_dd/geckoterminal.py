"""GeckoTerminal API client (free, no key).

Endpoints used:
- GET /networks/solana/tokens/{address}          token: price, FDV, volume
- GET /networks/solana/tokens/{address}/pools    pools: liquidity, txns, age
- GET /networks/solana/pools/{address}/ohlcv/day OHLCV (volatility fallback)
"""

from . import config, http


class GeckoTerminal:
    def __init__(self, cache):
        self.cache = cache
        self.base = config.GECKOTERMINAL_BASE

    def _get(self, path, params=None, ttl=config.CACHE_TTL_MARKET):
        url = self.base + path
        key = url + "|" + str(sorted((params or {}).items()))
        cached = self.cache.get(key, ttl)
        if cached is not None:
            return cached
        data = http.get_json(url, params=params,
                             min_interval=config.GECKOTERMINAL_MIN_INTERVAL,
                             host_key="geckoterminal")
        self.cache.set(key, data)
        return data

    def token(self, mint):
        return self._get(f"/networks/solana/tokens/{mint}",
                         ttl=config.CACHE_TTL_PRICE)

    def token_pools(self, mint, page=1):
        return self._get(f"/networks/solana/tokens/{mint}/pools",
                         params={"page": page},
                         ttl=config.CACHE_TTL_MARKET)

    def pool_ohlcv_day(self, pool_address, aggregate=1, limit=30):
        return self._get(
            f"/networks/solana/pools/{pool_address}/ohlcv/day",
            params={"aggregate": aggregate, "limit": limit},
            ttl=config.CACHE_TTL_MARKET)
