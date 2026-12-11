"""Solana JSON-RPC client (public endpoints, no key).

Used for onchain facts the offchain APIs do not carry reliably:
- getAccountInfo (mint account) -> mint authority / freeze authority,
  decoded from the 82-byte Mint layout.
- getTokenSupply -> total supply (cross-check).
- getTokenLargestAccounts -> largest holders (best effort: public RPCs
  rate-limit this call heavily, so it is retried across endpoints and
  allowed to fail gracefully).

Mint layout (82 bytes, little-endian):
  0..4   mintAuthorityOption (u32; 0 = none)
  4..36  mintAuthority (32 bytes, if option != 0)
  36..44 supply (u64)
  44     decimals (u8)
  45     isInitialized (u8)
  46..50 freezeAuthorityOption (u32; 0 = none)
  50..82 freezeAuthority (32 bytes, if option != 0)
"""

import base64
import struct

from . import config, http

BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def looks_like_address(text):
    return (32 <= len(text) <= 44
            and all(c in BASE58 for c in text))


def decode_mint(data_b64):
    """Decode a base64 mint account into authority facts."""
    raw = base64.b64decode(data_b64)
    if len(raw) < 82:
        raise ValueError(f"mint account too short: {len(raw)} bytes")
    mint_opt = struct.unpack("<I", raw[0:4])[0]
    mint_auth = _b58(raw[4:36]) if mint_opt else None
    supply = struct.unpack("<Q", raw[36:44])[0]
    decimals = raw[44]
    freeze_opt = struct.unpack("<I", raw[46:50])[0]
    freeze_auth = _b58(raw[50:82]) if freeze_opt else None
    return {
        "mint_authority": mint_auth,          # None = revoked
        "freeze_authority": freeze_auth,      # None = revoked
        "supply_raw": supply,
        "decimals": decimals,
    }


def _b58(data: bytes) -> str:
    n = int.from_bytes(data, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = BASE58[r] + out
    # Leading zero bytes are leading '1's.
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return "1" * pad + (out or "")


class SolanaRPC:
    def __init__(self, cache, endpoints=None):
        self.cache = cache
        self.endpoints = endpoints or config.SOLANA_RPC_URLS

    def _call(self, method, params, cache_key, ttl):
        cached = self.cache.get(cache_key, ttl)
        if cached is not None:
            return cached
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        last_exc = None
        for url in self.endpoints:
            try:
                resp = http.post_json(url, payload)
            except Exception as exc:  # noqa: BLE001 - try next endpoint
                last_exc = exc
                continue
            if "error" in resp:
                last_exc = RuntimeError(resp["error"])
                continue
            result = resp["result"]
            self.cache.set(cache_key, result)
            return result
        raise last_exc

    def mint_info(self, mint):
        """Mint authority / freeze authority / supply / decimals."""
        result = self._call(
            "getAccountInfo", [mint, {"encoding": "base64"}],
            f"sol-mint-{mint}", config.CACHE_TTL_STRUCTURE)
        value = result.get("value")
        if not value:
            raise ValueError("mint account not found on Solana")
        return decode_mint(value["data"][0])

    def token_supply(self, mint):
        result = self._call(
            "getTokenSupply", [mint],
            f"sol-supply-{mint}", config.CACHE_TTL_STRUCTURE)
        return result["value"]

    def largest_accounts(self, mint, limit=20):
        """Top token accounts by balance. Best effort: often 429 on public RPCs."""
        result = self._call(
            "getTokenLargestAccounts", [mint, {"commitment": "confirmed"}],
            f"sol-largest-{mint}", config.CACHE_TTL_STRUCTURE)
        return result.get("value", [])[:limit]
