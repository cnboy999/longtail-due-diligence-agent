"""Orchestrator: resolve input -> gather data -> score -> report.

Resolution:
- Solana address (base58, 32-44 chars) -> used directly; the CoinGecko coin
  id is then looked up via /coins/solana/contract/{mint}.
- Anything else -> CoinGecko /search for the ticker/name, then the first
  result with a Solana contract address.

Every gathering step is wrapped: a failed source marks its factors
"unavailable" instead of stopping the run. Nothing is ever fabricated.
"""

import os
from datetime import datetime, timezone

from . import config
from .cache import DiskCache
from .coingecko import CoinGecko
from .geckoterminal import GeckoTerminal
from .memo import render_html, render_markdown
from .risk import (overall, score_activity, score_freeze_authority,
                   score_liquidity, score_mint_authority, score_pool_age,
                   score_top10, score_volatility_drawdown)
from .rugcheck import RugCheck
from .solana_rpc import SolanaRPC, looks_like_address


class Agent:
    def __init__(self, cache_dir=".cache", use_cache=True, api_key=None):
        self.cache = DiskCache(cache_dir, enabled=use_cache)
        self.cg = CoinGecko(self.cache, api_key=api_key)
        self.gt = GeckoTerminal(self.cache)
        self.sol = SolanaRPC(self.cache)
        self.rc = RugCheck(self.cache)

    # -- resolution --------------------------------------------------------
    def resolve_v2(self, query):
        """Cleaner resolver: returns dict with mint, coin_id, coin payload."""
        query = query.strip()
        if looks_like_address(query):
            mint = query
            coin = None
            try:
                coin = self.cg.coin_by_contract(mint)
            except Exception:
                coin = None
            return {"mint": mint,
                    "coin_id": coin.get("id") if coin else None,
                    "coin": coin}
        results = self.cg.search(query).get("coins", [])
        if not results:
            raise ValueError(f"No CoinGecko match for '{query}'")
        # Exact symbol match first, then any result. /search has no
        # platforms field, so fetch each candidate's detail (max 3) until
        # one carries a Solana contract address.
        ordered = sorted(
            results,
            key=lambda c: 0 if c.get("symbol", "").lower() == query.lower() else 1)
        for coin in ordered[:3]:
            try:
                detail = self.cg.coin_detail(coin.get("id"))
            except Exception:
                continue
            mint = (detail.get("platforms") or {}).get("solana")
            if mint:
                try:
                    full = self.cg.coin_by_contract(mint)
                except Exception:
                    full = detail
                return {"mint": mint,
                        "coin_id": coin.get("id"),
                        "coin": full}
        raise ValueError(f"No Solana token found for '{query}'")

    # -- gathering ----------------------------------------------------------
    def run(self, query):
        resolved = self.resolve_v2(query)
        mint = resolved["mint"]
        coin = resolved.get("coin") or {}
        coin_id = resolved.get("coin_id")

        md = (coin.get("market_data") or {}) if isinstance(coin, dict) else {}
        price = (md.get("current_price") or {}).get("usd")
        market_cap = (md.get("market_cap") or {}).get("usd")
        fdv = (md.get("fully_diluted_valuation") or {}).get("usd")
        volume_24h = (md.get("total_volume") or {}).get("usd")
        ath = (md.get("ath") or {}).get("usd")
        change_24h = md.get("price_change_percentage_24h")
        change_30d = md.get("price_change_percentage_30d")
        name = coin.get("name") or "Unknown"
        symbol = (coin.get("symbol") or "?").upper()
        categories = coin.get("categories") or []

        # GeckoTerminal token + pools.
        gt_token = gt_pools = None
        try:
            gt_token = self.gt.token(mint)
        except Exception:
            pass
        try:
            gt_pools = self.gt.token_pools(mint)
        except Exception:
            pass
        gt_attrs = ((gt_token or {}).get("data") or {}).get("attributes") or {}
        if price is None:
            try:
                price = float(gt_attrs.get("price_usd"))
            except (TypeError, ValueError):
                price = None
        if market_cap is None:
            try:
                market_cap = float(gt_attrs.get("market_cap_usd"))
            except (TypeError, ValueError):
                market_cap = None

        # RugCheck: top holders, risks, liquidity, total holders. Fetched
        # before the pools section because liquidity prefers its total.
        rc = None
        try:
            rc = self.rc.report(mint)
        except Exception:
            rc = None
        top_holders = (rc or {}).get("topHolders") or []
        top10_share = (sum(sorted((h.get("pct") or 0 for h in top_holders),
                                  reverse=True)[:10])
                       if top_holders else None)
        total_holders = (rc or {}).get("totalHolders")

        pools = ((gt_pools or {}).get("data") or [])
        top_pool = pools[0].get("attributes", {}) if pools else {}
        top_pool_name = top_pool.get("name")
        # Oldest pool across the returned page (not the top pool: the top
        # pool by reserve is often a recent one).
        created_dates = [p.get("attributes", {}).get("pool_created_at")
                         for p in pools]
        created_dates = [c for c in created_dates if c]
        oldest_pool_created = min(created_dates) if created_dates else None
        top_pool_age = oldest_pool_created
        if oldest_pool_created:
            from datetime import datetime as _dt, timezone as _tz
            _created = _dt.fromisoformat(
                oldest_pool_created.replace("Z", "+00:00"))
            _age_days = (_dt.now(_tz.utc) - _created).days
            oldest_pool_display = (f"{oldest_pool_created[:10]} "
                                   f"({_age_days} days ago)")
        else:
            oldest_pool_display = None
        # Total market liquidity. Sources disagree sometimes (RugCheck once
        # reported $169B for RAY -- a clear aggregation quirk), so candidates
        # are tried in order and must pass a plausibility check: positive,
        # under $50B, and at most 10x the market cap.
        def _plausible(value):
            if value is None or value <= 0:
                return False
            if value > 50_000_000_000:
                return False
            if market_cap and value > 10 * market_cap:
                return False
            return True

        liquidity_candidates = []
        try:
            liquidity_candidates.append(
                float(gt_attrs.get("total_reserve_in_usd")))
        except (TypeError, ValueError):
            pass
        if pools:
            try:
                liquidity_candidates.append(sum(
                    float(p.get("attributes", {}).get("reserve_in_usd") or 0)
                    for p in pools))
            except (TypeError, ValueError):
                pass
        if rc and rc.get("totalMarketLiquidity"):
            try:
                liquidity_candidates.append(
                    float(rc["totalMarketLiquidity"]))
            except (TypeError, ValueError):
                pass
        liquidity = next((v for v in liquidity_candidates
                          if _plausible(v)), None)
        traders_24h = None
        if top_pool:
            tx = top_pool.get("transactions", {}).get("h24", {})
            traders_24h = tx.get("unique_traders")

        # 30-day daily closes for volatility (CoinGecko chart, else GT OHLCV).
        daily_closes = []
        if coin_id:
            try:
                daily_closes = [p[1] for p in self.cg.market_chart(coin_id, 30)]
            except Exception:
                daily_closes = []

        # Solana onchain: mint authority / freeze authority / supply.
        mint_info = None
        try:
            mint_info = self.sol.mint_info(mint)
        except Exception:
            mint_info = None

        # -- risk scoring ---------------------------------------------------
        factors = [
            score_mint_authority(mint_info),
            score_freeze_authority(mint_info),
            score_top10(top_holders),
            score_liquidity(liquidity, market_cap),
            score_volatility_drawdown(daily_closes, ath, price),
            score_pool_age(top_pool_age),
            score_activity(traders_24h, total_holders),
        ]
        score, label, flags, n_scored, n_total = overall(factors)

        drawdown = (1 - price / ath) * 100 if (ath and price and ath > 0) else None

        # -- comparables ----------------------------------------------------
        # /coins/markets wants a category slug, not the display name, so map
        # via /coins/categories/list. Prefer a Solana/Meme category: a Solana
        # token's most relevant peers are not its BNB-chain cousins.
        comparables, comp_category = [], None
        preferred = ["Solana Meme", "Meme", "Solana Ecosystem", "Dog-Themed"]
        ordered_cats = sorted(
            categories,
            key=lambda c: next((i for i, p in enumerate(preferred)
                                if p.lower() in c.lower()), len(preferred)))
        for cat_name in ordered_cats:
            try:
                cat_id = self.cg.category_id(cat_name)
            except Exception:
                cat_id = None
            if not cat_id:
                continue
            try:
                rows = self.cg.markets_by_category(cat_id, per_page=6)
            except Exception:
                continue
            comparables = [{
                "name": r.get("name"),
                "symbol": r.get("symbol", ""),
                "price_usd": r.get("current_price"),
                "market_cap_usd": r.get("market_cap"),
                "change_24h": r.get("price_change_percentage_24h"),
            } for r in rows if r.get("id") != coin_id][:5]
            if comparables:
                comp_category = cat_name
                break

        report = {
            "generated_at": datetime.now(timezone.utc).strftime(
                "%Y-%m-%d %H:%M UTC"),
            "token": {
                "name": name,
                "symbol": symbol,
                "mint": mint,
                "coingecko_url": f"https://www.coingecko.com/en/coins/{coin_id}"
                                 if coin_id else
                                 "https://www.coingecko.com",
                "geckoterminal_url": "https://www.geckoterminal.com/solana/"
                                     f"tokens/{mint}",
                "rugcheck_url": f"https://rugcheck.xyz/tokens/{mint}",
                "solscan_url": f"https://solscan.io/token/{mint}",
            },
            "risk": {
                "score": score,
                "label": label,
                "flags": flags,
                "coverage_scored": n_scored,
                "coverage_total": n_total,
                "factors": [f.to_dict() for f in factors],
            },
            "figures": {
                "price_usd": price,
                "change_24h": change_24h,
                "change_30d": change_30d,
                "market_cap_usd": market_cap,
                "fdv_usd": fdv,
                "volume_24h_usd": volume_24h,
                "ath_usd": ath,
                "drawdown_pct": drawdown,
                "liquidity_usd": liquidity,
                "top_pool_name": top_pool_name,
                "top_pool_age": oldest_pool_display,
                "total_holders": total_holders,
                "top10_share": top10_share,
            },
            "comparables": comparables,
            "comparables_category": comp_category,
        }
        report["markdown"] = render_markdown(report)
        report["html"] = render_html(report)
        return report


def main():
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Long Tail due-diligence agent: token memo + risk score.")
    parser.add_argument("query", help="token ticker (e.g. BONK) or Solana mint address")
    parser.add_argument("--out", help="write the Markdown memo to this file")
    parser.add_argument("--html", help="also write an HTML memo to this file")
    parser.add_argument("--json", help="also write the full report JSON to this file")
    parser.add_argument("--no-cache", action="store_true", help="bypass the disk cache")
    parser.add_argument("--cache-dir", default=".cache", help="cache directory")
    args = parser.parse_args()

    api_key = os.environ.get("COINGECKO_API_KEY") or None
    agent = Agent(cache_dir=args.cache_dir, use_cache=not args.no_cache,
                  api_key=api_key)
    report = agent.run(args.query)
    print(report["markdown"])
    if args.out:
        with open(args.out, "w") as f:
            f.write(report["markdown"])
        print(f"\nMemo written to {args.out}")
    if args.html:
        with open(args.html, "w") as f:
            f.write(report["html"])
        print(f"HTML memo written to {args.html}")
    if args.json:
        slim = {k: v for k, v in report.items() if k not in ("markdown", "html")}
        with open(args.json, "w") as f:
            json.dump(slim, f, indent=2)
        print(f"Report JSON written to {args.json}")


if __name__ == "__main__":
    main()
