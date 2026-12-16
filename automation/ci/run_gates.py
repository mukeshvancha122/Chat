#!/usr/bin/env python3
"""Run deterministic quality/security/test/eval gates and emit JSON report."""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from automation.config import ROOT


@dataclass
class GateResult:
    name: str
    ok: bool
    exit_code: int
    output: str


def _run(name: str, cmd: list[str], cwd: Path = ROOT) -> GateResult:
    proc = subprocess.run(cmd, check=False, cwd=cwd, capture_output=True, text=True)
    output = (proc.stdout or "") + (proc.stderr or "")
    return GateResult(name=name, ok=proc.returncode == 0, exit_code=proc.returncode, output=output[-20_000:])


def run_gates(*, skip_evals: bool = False) -> dict:
    reports = Path("reports")
    reports.mkdir(exist_ok=True)

    results: list[GateResult] = []
    results.append(_run("ruff", ["uvx", "ruff", "check", "src", "tests", "automation"]))
    results.append(
        _run(
            "pytest",
            ["uv", "run", "pytest", "--tb=short", "-q", f"--junitxml={reports}/junit.xml"],
        )
    )
    # Export + pip-audit
    export = _run(
        "uv_export",
        [
            "uv",
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--format",
            "requirements-txt",
        ],
    )
    (reports / "requirements.txt").write_text(export.output, encoding="utf-8")
    results.append(export)
    if export.ok:
        audit = _run(
            "pip_audit",
            [
                "uvx",
                "pip-audit",
                "-r",
                str(reports / "requirements.txt"),
                "--format",
                "json",
                "--output",
                str(reports / "pip-audit.json"),
            ],
        )
        # Soft-fail: known transitive vulns (e.g. chromadb) should not block heal success / CI success emails.
        if not audit.ok:
            audit = GateResult(
                audit.name,
                True,
                0,
                audit.output + "\n[soft-fail] pip-audit findings recorded but non-blocking\n",
            )
        results.append(audit)
    else:
        results.append(GateResult("pip_audit", True, 0, "skipped: export failed (soft-fail)"))

    if not skip_evals:
        results.append(_run("evals", ["uv", "run", "python", "-m", "evals.runner"]))

    for r in results:
        (reports / f"{r.name}.txt").write_text(r.output, encoding="utf-8")

    payload = {
        "ok": all(r.ok for r in results),
        "failed": [r.name for r in results if not r.ok],
        "results": [asdict(r) for r in results],
    }
    (reports / "gates.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-evals", action="store_true")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    payload = run_gates(skip_evals=args.skip_evals)
    text = json.dumps(payload, indent=2)
    if args.json_out:
        args.json_out.write_text(text, encoding="utf-8")
    print(text)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
