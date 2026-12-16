#!/usr/bin/env python3
"""Run versioned golden evals (deterministic; no live LLM required)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).resolve().parent / "golden" / "cases.json"
DEFAULT_THRESHOLD = float(__import__("os").environ.get("EVAL_THRESHOLD", "1.0"))


def run_evals(threshold: float = DEFAULT_THRESHOLD) -> dict:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    results = []
    score = 0.0
    total = 0.0

    for case in cases:
        weight = float(case.get("weight") or 1.0)
        total += weight
        ok = False
        detail = ""
        try:
            if case["type"] == "prompt_contains":
                text = (ROOT / case["path"]).read_text(encoding="utf-8")
                missing = [s for s in case["must_include"] if s not in text]
                ok = not missing
                detail = "ok" if ok else f"missing: {missing}"
            elif case["type"] == "python_assert":
                # Isolated exec with repo root on path
                sys.path.insert(0, str(ROOT / "src"))
                exec(case["expression"], {})
                ok = True
                detail = "ok"
            else:
                detail = f"unknown type {case['type']}"
        except Exception as exc:  # noqa: BLE001
            ok = False
            detail = str(exc)

        if ok:
            score += weight
        results.append({"id": case["id"], "ok": ok, "detail": detail, "weight": weight})

    ratio = (score / total) if total else 0.0
    payload = {
        "ok": ratio >= threshold,
        "score": ratio,
        "threshold": threshold,
        "passed": sum(1 for r in results if r["ok"]),
        "total": len(results),
        "results": results,
    }
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "evals.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    args = parser.parse_args()
    payload = run_evals(threshold=args.threshold)
    print(json.dumps(payload, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
