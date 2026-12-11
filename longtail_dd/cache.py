"""Tiny disk cache so repeated runs (and the demo) stay inside the free
CoinGecko rate limit. Keys are the request URL; values are JSON + timestamp.
Cache lives in .cache/ next to the repo (gitignored) unless --cache-dir says
otherwise.
"""

import hashlib
import json
import os
import time


class DiskCache:
    def __init__(self, directory=".cache", enabled=True):
        self.directory = directory
        self.enabled = enabled
        if enabled:
            os.makedirs(directory, exist_ok=True)

    def _path(self, key):
        name = hashlib.sha256(key.encode()).hexdigest()[:32] + ".json"
        return os.path.join(self.directory, name)

    def get(self, key, ttl):
        if not self.enabled:
            return None
        try:
            with open(self._path(key)) as f:
                entry = json.load(f)
            if time.time() - entry["ts"] < ttl:
                return entry["data"]
        except (OSError, ValueError, KeyError):
            return None
        return None

    def set(self, key, data):
        if not self.enabled:
            return
        try:
            with open(self._path(key), "w") as f:
                json.dump({"ts": time.time(), "data": data}, f)
        except OSError:
            pass
