"""RugCheck report client (free, no key).

GET /tokens/{mint}/report -> top holders (with % of supply), detected risks,
mint/freeze authority, total market liquidity, total holders. Used only as a
supplementary source for holder-concentration and security data; every number
is cited to the RugCheck report in the memo.
"""

from . import config, http


class RugCheck:
    def __init__(self, cache):
        self.cache = cache
        self.base = config.RUGCHECK_BASE

    def report(self, mint):
        url = f"{self.base}/tokens/{mint}/report"
        cached = self.cache.get(url, config.CACHE_TTL_STRUCTURE)
        if cached is not None:
            return cached
        data = http.get_json(url, host_key="rugcheck")
        self.cache.set(url, data)
        return data
