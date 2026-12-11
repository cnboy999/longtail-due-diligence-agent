"""Unit tests for the risk engine (no network: fixture data only).

Run:  python -m pytest tests/ -q   (or: python -m unittest discover -s tests)
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from longtail_dd.risk import (overall, score_activity, score_freeze_authority,
                             score_liquidity, score_mint_authority,
                             score_pool_age, score_top10,
                             score_volatility_drawdown)


def test_mint_revoked_is_safe():
    f = score_mint_authority({"mint_authority": None})
    assert f.score == 0


def test_mint_live_is_critical():
    f = score_mint_authority({"mint_authority": "abc123"})
    assert f.score == 100


def test_freeze_live_is_critical():
    f = score_freeze_authority({"freeze_authority": "abc123"})
    assert f.score == 100


def test_top10_bands():
    low = score_top10([{"pct": 5}, {"pct": 4}] * 5)   # 45% total
    assert low.score == 55
    concentrated = score_top10([{"pct": 40}, {"pct": 30}] + [{"pct": 1}] * 8)
    assert concentrated.score == 95


def test_top10_missing_is_unavailable():
    f = score_top10([])
    assert f.status == "unavailable" and f.score is None


def test_liquidity_bands():
    assert score_liquidity(10_000_000, 100_000_000).score == 5
    assert score_liquidity(100_000, 10_000_000).score == 70
    assert score_liquidity(10_000, 1_000_000).score == 95


def test_volatility_and_drawdown():
    # Steady climb: low vol, small drawdown.
    closes = [100 * (1.001 ** i) for i in range(30)]
    f = score_volatility_drawdown(closes, ath=105, price=104)
    assert f.score <= 20
    # Wild swings + deep drawdown.
    closes = [100 * (1.15 if i % 2 else 0.85) for i in range(30)]
    f = score_volatility_drawdown(closes, ath=200, price=80)
    assert f.score >= 55


def test_pool_age_bands():
    assert score_pool_age("2020-01-01T00:00:00Z").score == 5
    assert score_pool_age("2026-12-01T00:00:00Z").score >= 70


def test_activity_bands():
    assert score_activity(5000, 100000).score == 10
    assert score_activity(5, 100).score == 95


def test_overall_weighted_average_and_flags():
    factors = [
        score_mint_authority({"mint_authority": None}),      # 0, w .20
        score_freeze_authority({"freeze_authority": None}),  # 0, w .15
        score_top10([{"pct": 10}] * 10),                     # 100% -> 95, w .20
        score_liquidity(10_000_000, 100_000_000),            # 5, w .15
        score_volatility_drawdown([100.0] * 30, 110, 105),   # low, w .10
        score_pool_age("2020-01-01T00:00:00Z"),              # 5, w .10
        score_activity(5000, 100000),                        # 10, w .10
    ]
    score, label, flags, n, total = overall(factors)
    assert n == total == 7
    # 0*.2 + 0*.15 + 95*.2 + 5*.15 + ~10*.1 + 5*.1 + 10*.1 = ~22.25
    assert 15 <= score <= 30
    assert label in ("Moderate", "Low")
    assert any("concentration" in flag for flag in flags)


def test_overall_skips_unavailable_factors():
    factors = [
        score_mint_authority(None),                          # unavailable
        score_top10([{"pct": 10}] * 10),                     # 95
    ]
    score, label, flags, n, total = overall(factors)
    assert n == 1 and total == 2
    assert score == 95.0
