"""Generate README screenshots from the demo reports (no browser needed).

Outputs (docs/):
- screenshot-risk-chart.png : factor-score bars for the three demo tokens
- screenshot-memo.png       : rendered preview of the BONK memo verdict
- screenshot-cli.png        : terminal-style capture of `python cli.py BONK`

Run:  python demo/make_screenshots.py
"""

import json
import os
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), "..")
DOCS = os.path.join(ROOT, "docs")
MEMOS = os.path.join(ROOT, "demo", "memos")
os.makedirs(DOCS, exist_ok=True)


def load(slug):
    with open(os.path.join(MEMOS, f"{slug}.json")) as f:
        return json.load(f)


def font(size, bold=False):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def risk_chart():
    reports = {t: load(t) for t in ("bonk", "jup", "ray")}
    factors = [f["factor"].replace("_", " ") for f in
               reports["bonk"]["risk"]["factors"]]
    colors = {"bonk": "#f59e0b", "jup": "#0ea5e9", "ray": "#8b5cf6"}
    labels = {"bonk": "BONK", "jup": "JUP", "ray": "RAY"}
    fig, ax = plt.subplots(figsize=(10, 5.2))
    y = list(range(len(factors)))[::-1]
    width = 0.26
    for i, slug in enumerate(("bonk", "jup", "ray")):
        scores = [f["score"] if f["score"] is not None else 0
                  for f in reports[slug]["risk"]["factors"]]
        ax.barh([v + (i - 1) * width for v in y], scores, height=width,
                color=colors[slug],
                label=f"{labels[slug]} "
                      f"({reports[slug]['risk']['score']}/100 "
                      f"{reports[slug]['risk']['label']})")
    ax.set_yticks(y)
    ax.set_yticklabels(factors)
    ax.set_xlabel("Factor risk score (0 = safest, 100 = riskiest)")
    ax.set_title("Auditable risk score — factor breakdown (demo tokens)")
    ax.set_xlim(0, 105)
    ax.legend(loc="lower right")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(DOCS, "screenshot-risk-chart.png"), dpi=150)
    print("wrote screenshot-risk-chart.png")


def memo_preview():
    r = load("bonk")
    img = Image.new("RGB", (900, 560), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 900, 84], fill="#0f172a")
    d.text((28, 18), "Due-Diligence Memo: Bonk (BONK)", font=font(26, True),
           fill="white")
    d.text((28, 52), "Risk score: 22.3/100 — Moderate  (7/7 factors scored)",
           font=font(17), fill="#fbbf24")
    y = 110
    d.text((28, y), "Risk breakdown", font=font(19, True), fill="#0f172a")
    y += 34
    for fac in r["risk"]["factors"]:
        name = fac["factor"].replace("_", " ")
        score = fac["score"]
        bar_w = int(300 * (score or 0) / 100)
        d.text((28, y), f"{name:<22}", font=font(15), fill="#1e293b")
        d.rectangle([250, y + 2, 250 + 300, y + 16], outline="#94a3b8")
        d.rectangle([250, y + 2, 250 + bar_w, y + 16], fill="#f59e0b")
        d.text((560, y), f"{score}/100", font=font(15, True), fill="#1e293b")
        y += 28
    y += 8
    d.text((28, y), "Every figure links to its source (CoinGecko, GeckoTerminal,",
           font=font(15), fill="#475569")
    y += 24
    d.text((28, y), "RugCheck, Solana RPC). Nothing is fabricated.",
           font=font(15), fill="#475569")
    img.save(os.path.join(DOCS, "screenshot-memo.png"))
    print("wrote screenshot-memo.png")


def cli_capture():
    out = subprocess.run(
        [sys.executable, "cli.py", "BONK"],
        cwd=ROOT, capture_output=True, text=True, timeout=180).stdout
    import textwrap
    wrapped = []
    for line in out.splitlines()[:26]:
        wrapped.extend(textwrap.wrap(line, 118) or [""])
    img = Image.new("RGB", (1020, 20 * len(wrapped) + 44), "#0f172a")
    d = ImageDraw.Draw(img)
    d.text((14, 8), "$ python cli.py BONK", font=font(14, True), fill="#4ade80")
    y = 34
    for line in wrapped:
        d.text((14, y), line, font=font(13), fill="#e2e8f0")
        y += 20
    img.save(os.path.join(DOCS, "screenshot-cli.png"))
    print("wrote screenshot-cli.png")


if __name__ == "__main__":
    risk_chart()
    memo_preview()
    cli_capture()
