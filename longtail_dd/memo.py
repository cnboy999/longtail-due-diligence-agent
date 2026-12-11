"""Memo renderer: Markdown (the deliverable) and a styled HTML twin for the
demo video / README screenshots. Every figure links to its source, so the
memo is auditable end to end.
"""

from datetime import datetime, timezone


def _fmt_usd(x):
    if x is None:
        return "n/a"
    if x >= 1_000_000_000:
        return f"${x / 1e9:.2f}B"
    if x >= 1_000_000:
        return f"${x / 1e6:.2f}M"
    if x >= 1_000:
        return f"${x / 1e3:.1f}K"
    return f"${x:,.2f}"


def _fmt_price(x):
    if x is None:
        return "n/a"
    if x >= 1:
        return f"${x:,.4f}"
    return f"${x:.8f}".rstrip("0").rstrip(".")


def _pct(x):
    return f"{x:+.1f}%" if x is not None else "n/a"


def render_markdown(report):
    t = report["token"]
    r = report["risk"]
    f = report["figures"]
    lines = []
    lines.append(f"# Due-Diligence Memo: {t['name']} ({t['symbol']})")
    lines.append("")
    lines.append(f"**Mint:** `{t['mint']}`  |  **Generated:** "
                 f"{report['generated_at']}  |  **Data as of:** "
                 f"{report['generated_at']}")
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    lines.append(f"**Risk score: {r['score']}/100 — {r['label']}** "
                 f"(scored {r['coverage_scored']}/{r['coverage_total']} factors)")
    lines.append("")
    if r["flags"]:
        lines.append("**Critical flags:**")
        for flag in r["flags"]:
            lines.append(f"- ⚠️ {flag}")
        lines.append("")
    lines.append("## Risk breakdown (auditable)")
    lines.append("")
    lines.append("| Factor | Score | Weight | Evidence | Source |")
    lines.append("|---|---:|---:|---|---|")
    for fac in r["factors"]:
        score = f"{fac['score']}/100" if fac["score"] is not None else "n/a"
        lines.append(f"| {fac['factor'].replace('_', ' ')} | {score} | "
                     f"{fac['weight']:.0%} | {fac['evidence']} | "
                     f"[source]({fac['source']}) |")
    lines.append("")
    lines.append("## Key figures")
    lines.append("")
    lines.append("| Figure | Value | Source |")
    lines.append("|---|---|---|")
    rows = [
        ("Price (USD)", _fmt_price(f.get("price_usd")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("24h change", _pct(f.get("change_24h")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("30d change", _pct(f.get("change_30d")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("Market cap", _fmt_usd(f.get("market_cap_usd")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("Fully diluted valuation", _fmt_usd(f.get("fdv_usd")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("24h volume", _fmt_usd(f.get("volume_24h_usd")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("All-time high", _fmt_price(f.get("ath_usd")),
         f"[CoinGecko]({t['coingecko_url']})"),
        ("Drawdown from ATH", f"{f['drawdown_pct']:.1f}% below ATH" if f.get("drawdown_pct") is not None else "n/a",
         f"[CoinGecko]({t['coingecko_url']})"),
        ("Total market liquidity", _fmt_usd(f.get("liquidity_usd")),
         f"[GeckoTerminal]({t['geckoterminal_url']})"),
        ("Top pool", f.get("top_pool_name", "n/a"),
         f"[GeckoTerminal]({t['geckoterminal_url']})"),
        ("Oldest pool", f.get("top_pool_age", "n/a"),
         f"[GeckoTerminal]({t['geckoterminal_url']})"),
        ("Total holders", f"{f['total_holders']:,}" if f.get("total_holders") else "n/a",
         f"[RugCheck]({t['rugcheck_url']})"),
        ("Top-10 holder share", f"{f['top10_share']:.1f}%" if f.get("top10_share") is not None else "n/a",
         f"[RugCheck]({t['rugcheck_url']})"),
    ]
    for name, val, src in rows:
        lines.append(f"| {name} | {val} | {src} |")
    lines.append("")
    if report.get("comparables"):
        lines.append("## Same-category comparables")
        lines.append("")
        lines.append(f"Category: **{report['comparables_category']}** "
                     "(top 5 by market cap, CoinGecko)")
        lines.append("")
        lines.append("| Token | Price | Market cap | 24h |")
        lines.append("|---|---:|---:|---:|")
        for c in report["comparables"]:
            lines.append(f"| {c['name']} ({c['symbol'].upper()}) | "
                         f"{_fmt_price(c.get('price_usd'))} | "
                         f"{_fmt_usd(c.get('market_cap_usd'))} | "
                         f"{_pct(c.get('change_24h'))} |")
        lines.append("")
    lines.append("## Methodology")
    lines.append("")
    lines.append(
        "Each risk factor is scored 0-100 against published bands "
        "(see README, 'How the risk score works') and combined by fixed "
        "weights. A factor whose data is unavailable is excluded from the "
        "average and marked as such -- it is never guessed. Overall score "
        "bands: 0-19 Low, 20-39 Moderate, 40-59 Elevated, 60-79 High, "
        "80-100 Critical.")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append(f"- CoinGecko coin page: {t['coingecko_url']}")
    lines.append(f"- GeckoTerminal token page: {t['geckoterminal_url']}")
    lines.append(f"- RugCheck report: {t['rugcheck_url']}")
    lines.append(f"- Solscan mint account: {t['solscan_url']}")
    lines.append("")
    lines.append("_Not financial advice. All figures come from the APIs "
                 "listed above at generation time; verify before acting._")
    lines.append("")
    return "\n".join(lines)


def render_html(report):
    """A styled HTML twin of the memo (used for the demo video / screenshots)."""
    import html as _html
    import re

    def inline(text):
        """Convert Markdown links and bold to HTML, then escape the rest."""
        parts = re.split(r"(\[.*?\]\(.*?\)|\*\*.*?\*\*)", text)
        out = []
        for part in parts:
            m = re.match(r"\[(.*?)\]\((.*?)\)", part)
            if m:
                out.append(f'<a href="{_html.escape(m.group(2))}">'
                           f"{_html.escape(m.group(1))}</a>")
            elif part.startswith("**") and part.endswith("**"):
                out.append(f"<strong>{_html.escape(part[2:-2])}</strong>")
            else:
                out.append(_html.escape(part))
        return "".join(out)

    md = render_markdown(report)
    body = []
    in_table = False
    for line in md.split("\n"):
        if line.startswith("# "):
            body.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("## "):
            body.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells and all(set(c) <= set("-: ") for c in cells):
                continue
            if not in_table:
                body.append("<table>")
                in_table = True
            is_header = body[-1] == "<table>"
            tag = "th" if is_header else "td"
            row = "".join(f"<{tag}>{inline(c)}</{tag}>" for c in cells)
            body.append(f"<tr>{row}</tr>")
        else:
            if in_table:
                body.append("</table>")
                in_table = False
            if line.strip():
                body.append(f"<p>{inline(line)}</p>")
    if in_table:
        body.append("</table>")
    t = report["token"]
    r = report["risk"]
    color = {"Low": "#16a34a", "Moderate": "#65a30d", "Elevated": "#d97706",
             "High": "#dc2626", "Critical": "#991b1b"}.get(r["label"], "#334155")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Due-Diligence Memo: {_html.escape(t['name'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:900px;margin:32px auto;
padding:0 20px;color:#1e293b}}h1{{font-size:26px}}h2{{font-size:19px;margin-top:28px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{border:1px solid #cbd5e1;
padding:6px 10px;text-align:left}}th{{background:#f1f5f9}}tr:nth-child(even) td{{background:#f8fafc}}
.score{{font-size:22px;font-weight:700;color:{color}}}</style></head><body>
<p class="score">Risk score: {r['score']}/100 — {r['label']}</p>
{''.join(body)}
</body></html>"""
