"""Run the whole audit and write its report: ``python tools/audit/run.py [check...]``.

Each check is a command; its output goes into ``.audit/report.md`` (not
committed) under its name, with a summary table at the top. Gates must pass;
advisory checks only report (a long module, a class with many methods, a
function rated C for complexity: things to look at, not to fail on). Exits 1
if a gate fails. Name checks to run only those (``run.py dead refs``): their
report goes to ``.audit/dead-refs.md``, leaving the whole audit's alone.

``task audit`` runs this; ``task audit:<check>`` runs one check on its own.
AGENTS.md says how to read the report and what to do about each finding.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / ".audit" / "report.md"
PY = sys.executable
REQUIREMENTS = ["requirements/dev.txt", "requirements/build-desktop.txt"]
REQUIREMENTS += ["requirements/build-android.txt"]
CODE = ("numbergoup",)
RADON = ("python", "-m", "radon", "cc", *CODE, "-s", "-n")  # then the lowest rank to list
PIP_AUDIT = ("python", "-m", "pip_audit", "--progress-spinner", "off")
# Bandit over the code and tools (pyproject.toml leaves out tests and builds).
BANDIT = ("python", "-m", "bandit", "-c", "pyproject.toml", "-r", *CODE, "NumberGoUp.pyw", "tools")
BANDIT_GATE = ("-q", "--severity-level", "medium", "--confidence-level", "medium")
PYTEST = ("-m", "pytest", "-q", "-p", "no:cacheprovider", "tests")


@dataclass(frozen=True)
class Step:
    """One command of a check, run in ``cwd`` (from the root)."""

    command: tuple[str, ...]
    cwd: str = "."
    fail_on_output: bool = False  # for tools that list problems but exit 0


@dataclass(frozen=True)
class Check:
    """A named check: what it looks at, its commands, and whether it's a gate."""

    name: str
    about: str
    steps: tuple[Step, ...]
    gate: bool = True


def step(*command: str, cwd: str = ".", fail_on_output: bool = False) -> Step:
    """Return a step running ``command`` (``python`` means this interpreter)."""
    return Step(tuple(PY if part == "python" else part for part in command), cwd, fail_on_output)


CHECKS = [
    Check(
        "policy",
        "Style, lint and every suppression's reason",
        (
            step("python", "-m", "ruff", "check", "."),
            step("python", "-m", "ruff", "format", "--check", "."),
            step("python", "tools/audit/noqa_reasons.py"),
        ),
    ),
    Check("types", "Type checks (mypy)", (step("python", "-m", "mypy"),)),
    Check(
        "refs",
        "Docstring references name real things",
        (step("python", "tools/audit/refs.py"),),
    ),
    Check("dead", "Dead code (vulture)", (step("python", "tools/audit/dead.py"),)),
    Check(
        "complexity",
        "No function rated D or worse (radon)",
        (step(*RADON, "D", fail_on_output=True),),
    ),
    Check(
        "deps",
        "Imports match the declared packages (deptry)",
        (step("python", "-m", "deptry", "."),),
    ),
    Check(
        "security",
        "No known vulnerability in a pinned package (pip-audit; online) and no unsafe code"
        " pattern of medium risk or more (bandit)",
        (
            step(*PIP_AUDIT, *(arg for path in REQUIREMENTS for arg in ("-r", path))),
            step(*BANDIT, *BANDIT_GATE),
        ),
    ),
    Check(
        "perf",
        "Phone frames within their time and size budgets",
        (step("python", "tools/bench_frames.py"),),
    ),
    Check(
        "coverage",
        "The tests pass and cover enough (coverage, with branches)",
        (
            step("python", "-m", "coverage", "run", *PYTEST),
            step("python", "-m", "coverage", "report"),
        ),
    ),
    Check(
        "structure",
        "Long modules, big classes and C-rated functions (advisory)",
        (
            step("python", "tools/audit/sizes.py", "--strict"),
            step(*RADON, "C", fail_on_output=True),
        ),
        gate=False,
    ),
    Check(
        "tests-only",
        "App code only the tests use: test hooks, or bloat (advisory)",
        (step("python", "tools/audit/dead.py", "--tests-only"),),
        gate=False,
    ),
    Check(
        "design",
        "Sizes and colours off the design system, in the desktop UI (advisory)",
        (step("python", "tools/audit/design.py", "--strict"),),
        gate=False,
    ),
    Check(
        "security-notes",
        "Bandit's low-risk notes, to look over (advisory)",
        (step(*BANDIT, "-q"),),
        gate=False,
    ),
]


def run_step(item: Step) -> tuple[bool, str]:
    """Run ``item``; return whether it passed and what it printed."""
    environment = {**os.environ, "NUMBERGOUP_SILENT": "1", "PYTHONUTF8": "1"}
    environment.setdefault("QT_QPA_PLATFORM", "offscreen")
    result = subprocess.run(  # noqa: S603 - our own interpreter and fixed arguments
        item.command,
        cwd=ROOT / item.cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=environment,
        check=False,
    )
    output = (result.stdout + result.stderr).strip()
    passed = result.returncode == 0 and not (item.fail_on_output and output)
    return passed, output


def shown(command: tuple[str, ...]) -> str:
    """Return ``command`` as someone would type it."""
    return " ".join("python" if part == PY else part for part in command)


def main(argv: list[str]) -> int:
    unknown = set(argv) - {check.name for check in CHECKS}
    if unknown:
        print(f"No check called {', '.join(sorted(unknown))}: {[c.name for c in CHECKS]}")
        return 2
    chosen = [check for check in CHECKS if not argv or check.name in argv]
    rows: list[str] = []
    sections: list[str] = []
    failed: list[str] = []
    for check in chosen:
        print(f"{check.name}: {check.about} ...", flush=True)
        start = time.perf_counter()
        results = [(item, *run_step(item)) for item in check.steps]
        seconds = time.perf_counter() - start
        passed = all(ok for _item, ok, _output in results)
        verdict = "pass" if passed else ("FAIL" if check.gate else "notes")
        if check.gate and not passed:
            failed.append(check.name)
        print(f"  {verdict} ({seconds:.0f} s)", flush=True)
        kind = "gate" if check.gate else "advisory"
        rows.append(f"| {check.name} | {kind} | {verdict} | {seconds:.0f} s | {check.about} |")
        body = [f"## {check.name}: {verdict}", ""]
        for item, ok, output in results:
            body += [f"`{shown(item.command)}`" + ("" if item.cwd == "." else f" (in {item.cwd})")]
            body += ["", "```", output or ("(nothing printed)" if ok else "(failed)"), "```", ""]
        sections.append("\n".join(body))
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    head = [
        f"# Audit, {stamp}",
        "",
        f"{len(failed)} gate(s) failed: {', '.join(failed)}" if failed else "Every gate passed.",
        "",
        "| check | kind | result | time | what it looks at |",
        "| --- | --- | --- | --- | --- |",
        *rows,
        "",
    ]
    report = REPORT.with_name("-".join(argv) + ".md") if argv else REPORT
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(head) + "\n" + "\n".join(sections), encoding="utf-8")
    print(f"Wrote {report.relative_to(ROOT).as_posix()}")
    print(f"Failed: {', '.join(failed)}" if failed else "Every gate passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
