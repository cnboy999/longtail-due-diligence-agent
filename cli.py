"""Long Tail due-diligence agent (CLI entry point).

Usage:
    python cli.py BONK
    python cli.py DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --out memo.md --html memo.html
    python cli.py JUP --json report.json
"""

from longtail_dd.agent import main

if __name__ == "__main__":
    main()
