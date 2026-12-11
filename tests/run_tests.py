"""Stdlib test runner (no pytest on this VM).

Run:  python tests/run_tests.py
"""

import importlib
import sys
import os
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import test_risk

passed = failed = 0
for name in sorted(dir(test_risk)):
    if not name.startswith("test_"):
        continue
    fn = getattr(test_risk, name)
    try:
        fn()
        print(f"PASS {name}")
        passed += 1
    except Exception:
        print(f"FAIL {name}")
        traceback.print_exc()
        failed += 1

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
