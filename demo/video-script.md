# Long Tail demo video script (≤ 3 min, screen-only, no face, no real name)

Hackathon: Long Tail — CoinGecko API Hackathon, AI Agents track.
Submission needs: public GitHub repo + README + demo video ≤ 3 min.
Deadline: 2026-12-16 07:59 CST. Record after the repo is public so the
video can show the real repo URL. Re-run `python demo/run_demo.py`
the same day so the memos show fresh data, then record in one take
with the commands below. Total target: ~2:30.

## 0:00–0:20 — The problem (terminal + README)
- Show README headline: "Give it a Solana token ticker or mint address."
- Say: "Before you touch a Solana token, you want to know who can print
  more of it, who can freeze it, and how concentrated the holders are —
  with every number linked to its source. That's what this agent does."

## 0:20–1:10 — Live run: BONK (terminal)
- `python cli.py BONK`
- Point at the output as it appears: price / market cap / FDV from
  CoinGecko, pools from GeckoTerminal, mint + freeze authority decoded
  onchain from Solana RPC, top holders from RugCheck.
- Open `demo/memos/bonk.md`: risk score 22.3/100 Moderate, factor table,
  "Top-10 holders own 41.0% of supply" with its source link.

## 1:10–1:50 — The hook: auditable risk score (memo + chart)
- Show `docs/screenshot-risk-chart.png` / the factor table in the memo.
- Say: "Seven factors, each scored 0–100 against published bands, weights
  in `longtail_dd/config.py` — anyone can re-derive the score by hand
  from the memo's own evidence. A factor with no data is excluded and
  marked, never guessed."
- Flip to RAY: 30.1/100, top-10 holders 77.9% (factor 95/100).

## 1:50–2:20 — Data-quality guard (the sharp detail)
- Say: "Upstream data is sanity-checked, not blindly trusted. RugCheck
  once reported $169B of market liquidity for RAY — about 51,000% of its
  market cap. The agent rejects implausible liquidity and falls back to
  GeckoTerminal's $6.8M, and the memo cites the source actually used."

## 2:20–2:30 — Close (terminal)
- `python tests/run_tests.py` → "11 passed, 0 failed".
- Say: "No API key needed — it runs on the free public CoinGecko API.
  Repo link in the description. Not financial advice."

## Recording notes
- 1080p, screen only, terminal + browser (memo HTML). No face, no real
  name, no wallet address on screen. Check `.env` is never shown
  (there is no real key; `.env.example` only).
- Files: `demo/run_demo.py` regenerates memos; `demo/memos/*.md` are the
  three demo tokens; `tests/run_tests.py` is the closing shot.
