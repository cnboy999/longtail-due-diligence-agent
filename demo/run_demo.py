"""Demo runner: generate memos for three example Solana tokens and print a
comparison table. Uses the disk cache, so re-runs are fast and gentle on
the free APIs.

Run:  python demo/run_demo.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from longtail_dd.agent import Agent

TOKENS = ["BONK", "JUP", "RAY"]


def main():
    agent = Agent(cache_dir=".cache", use_cache=True)
    out_dir = os.path.join(os.path.dirname(__file__), "memos")
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for token in TOKENS:
        print(f"== {token} ==")
        report = agent.run(token)
        slug = token.lower()
        with open(os.path.join(out_dir, f"{slug}.md"), "w") as f:
            f.write(report["markdown"])
        with open(os.path.join(out_dir, f"{slug}.html"), "w") as f:
            f.write(report["html"])
        slim = {k: v for k, v in report.items() if k not in ("markdown", "html")}
        with open(os.path.join(out_dir, f"{slug}.json"), "w") as f:
            json.dump(slim, f, indent=2)
        r = report["risk"]
        rows.append((token, r["score"], r["label"], r["flags"]))
        print(f"  risk {r['score']}/100 {r['label']} "
              f"({r['coverage_scored']}/{r['coverage_total']} factors)")
    print("\nComparison")
    print(f"{'Token':<8}{'Score':<8}{'Label':<10}Flags")
    for token, score, label, flags in rows:
        print(f"{token:<8}{score:<8}{label:<10}{'; '.join(flags) or '-'}")


if __name__ == "__main__":
    main()
