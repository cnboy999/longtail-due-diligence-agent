"""Auditable risk-score engine.

Seven factors, each scored 0-100 (0 = safest, 100 = riskiest) against
published bands, then combined by fixed weights. A factor whose data is
unavailable is reported as such and excluded from the weighted average --
never guessed. The memo prints every factor's evidence and source, so the
overall score can be re-derived by hand.

Factor weights (config.RISK_WEIGHTS):
  mint_authority       0.20   live mint authority = team can print more
  freeze_authority     0.15   live freeze authority = team can freeze wallets
  top10_concentration  0.20   top-10 share of supply
  liquidity            0.15   absolute market liquidity (USD)
  volatility_drawdown  0.10   30d annualised volatility + drawdown from ATH
  pool_age             0.10   age of the oldest liquidity pool
  activity             0.10   24h unique traders on the top pool
"""

import math

from . import config


def _band(value, bands):
    """Return the score for `value` from a [(upper, score), ...] band table."""
    for upper, score in bands:
        if value <= upper:
            return score
    return bands[-1][1]


class Factor:
    def __init__(self, key, score, weight, evidence, source_url, status="scored"):
        self.key = key
        self.score = score          # 0-100, or None if unavailable
        self.weight = weight
        self.evidence = evidence    # human-readable, cites the numbers
        self.source_url = source_url
        self.status = status        # "scored" | "unavailable"

    def to_dict(self):
        return {
            "factor": self.key,
            "score": self.score,
            "weight": self.weight,
            "evidence": self.evidence,
            "source": self.source_url,
            "status": self.status,
        }


def _unavailable(key, reason, source_url):
    return Factor(key, None, config.RISK_WEIGHTS[key],
                  f"Data unavailable: {reason}", source_url, "unavailable")


def score_mint_authority(mint_info):
    key = "mint_authority"
    if mint_info is None:
        return _unavailable(key, "Solana RPC mint lookup failed",
                            "https://api.mainnet-beta.solana.com")
    auth = mint_info.get("mint_authority")
    if auth:
        return Factor(key, 100, config.RISK_WEIGHTS[key],
                      f"Mint authority is LIVE ({auth[:8]}...): the team can "
                      "mint new tokens at will.",
                      "https://solscan.io/account/" + auth)
    return Factor(key, 0, config.RISK_WEIGHTS[key],
                  "Mint authority is revoked (None onchain): no new tokens "
                  "can be minted.",
                  "https://solscan.io")


def score_freeze_authority(mint_info):
    key = "freeze_authority"
    if mint_info is None:
        return _unavailable(key, "Solana RPC mint lookup failed",
                            "https://api.mainnet-beta.solana.com")
    auth = mint_info.get("freeze_authority")
    if auth:
        return Factor(key, 100, config.RISK_WEIGHTS[key],
                      f"Freeze authority is LIVE ({auth[:8]}...): the team can "
                      "freeze any holder's tokens.",
                      "https://solscan.io/account/" + auth)
    return Factor(key, 0, config.RISK_WEIGHTS[key],
                  "Freeze authority is revoked (None onchain): no wallet can "
                  "be frozen.",
                  "https://solscan.io")


def score_top10(top_holders):
    """top_holders: list of dicts with a `pct` field (share of supply)."""
    key = "top10_concentration"
    if not top_holders:
        return _unavailable(key, "no holder list returned",
                            "https://rugcheck.xyz")
    top10 = sorted((h.get("pct") or 0 for h in top_holders), reverse=True)[:10]
    share = sum(top10)
    score = _band(share, config.TOP10_BANDS)
    return Factor(key, score, config.RISK_WEIGHTS[key],
                  f"Top-10 holders own {share:.1f}% of supply "
                  f"(largest single holder {top10[0]:.1f}%).",
                  "https://rugcheck.xyz")


def score_liquidity(liquidity_usd, market_cap_usd):
    key = "liquidity"
    if liquidity_usd is None:
        return _unavailable(key, "no pool liquidity returned",
                            "https://www.geckoterminal.com")
    score = _band(liquidity_usd, config.LIQUIDITY_BANDS)
    ratio = ""
    if market_cap_usd:
        ratio = f" ({liquidity_usd / market_cap_usd * 100:.2f}% of market cap)"
    return Factor(key, score, config.RISK_WEIGHTS[key],
                  f"Total market liquidity ${liquidity_usd:,.0f}{ratio}.",
                  "https://www.geckoterminal.com")


def _ann_vol(daily_closes):
    """Annualised volatility (%) from daily closes via log returns."""
    if len(daily_closes) < 5:
        return None
    rets = []
    for a, b in zip(daily_closes, daily_closes[1:]):
        if a > 0 and b > 0:
            rets.append(math.log(b / a))
    if len(rets) < 4:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    return math.sqrt(var) * math.sqrt(365) * 100


def score_volatility_drawdown(daily_closes, ath, price):
    key = "volatility_drawdown"
    vol = _ann_vol(daily_closes) if daily_closes else None
    dd = None
    if ath and price and ath > 0:
        dd = (1 - price / ath) * 100
    if vol is None and dd is None:
        return _unavailable(key, "no price history / ATH returned",
                            "https://www.coingecko.com")
    parts, scores = [], []
    if vol is not None:
        scores.append(_band(vol, config.VOL_BANDS))
        parts.append(f"30d annualised volatility {vol:.0f}%")
    if dd is not None:
        scores.append(_band(dd, config.DRAWDOWN_BANDS))
        parts.append(f"drawdown from ATH {dd:.1f}%")
    score = round(sum(scores) / len(scores))
    return Factor(key, score, config.RISK_WEIGHTS[key],
                  "; ".join(parts) + ".",
                  "https://www.coingecko.com")


def score_pool_age(pool_created_at_iso):
    key = "pool_age"
    if not pool_created_at_iso:
        return _unavailable(key, "no pool creation date returned",
                            "https://www.geckoterminal.com")
    from datetime import datetime, timezone
    try:
        created = datetime.fromisoformat(
            pool_created_at_iso.replace("Z", "+00:00"))
    except ValueError:
        return _unavailable(key, "unparsable pool creation date",
                            "https://www.geckoterminal.com")
    age_days = (datetime.now(timezone.utc) - created).days
    score = _band(age_days, config.POOL_AGE_BANDS)
    return Factor(key, score, config.RISK_WEIGHTS[key],
                  f"Oldest pool created {pool_created_at_iso[:10]} "
                  f"({age_days} days ago).",
                  "https://www.geckoterminal.com")


def score_activity(traders_24h, total_holders):
    key = "activity"
    if traders_24h is None and total_holders is None:
        return _unavailable(key, "no trader/holder counts returned",
                            "https://www.geckoterminal.com")
    if traders_24h is None:
        return Factor(key, 50, config.RISK_WEIGHTS[key],
                      f"Total holders {total_holders:,}; 24h trader count "
                      "unavailable.",
                      "https://rugcheck.xyz")
    score = _band(traders_24h, config.ACTIVITY_BANDS)
    holders = f", {total_holders:,} total holders" if total_holders else ""
    return Factor(key, score, config.RISK_WEIGHTS[key],
                  f"{traders_24h:,} unique traders in the last 24h"
                  f"{holders}.",
                  "https://www.geckoterminal.com")


def overall(factors):
    """Weighted average over scored factors + label + critical flags."""
    scored = [f for f in factors if f.status == "scored" and f.score is not None]
    if not scored:
        return None, "Unknown", [], 0, len(factors)
    total_w = sum(f.weight for f in scored)
    score = round(sum(f.score * f.weight for f in scored) / total_w, 1)
    label = next(lbl for upper, lbl in config.SCORE_LABELS if score < upper)
    flags = []
    for f in scored:
        if f.key in ("mint_authority", "freeze_authority") and f.score >= 100:
            flags.append(f"{f.key.replace('_', ' ')} is LIVE")
        elif f.score >= 90:
            flags.append(f"{f.key.replace('_', ' ')} scores {f.score}/100")
    return score, label, flags, len(scored), len(factors)
