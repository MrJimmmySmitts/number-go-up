"""Find lint suppressions that don't say why: ``python tools/audit/noqa_reasons.py [paths]``.

Every ``# noqa: CODE`` in the app and the libraries must give a reason after a
dash (``# noqa: S608 - table names from SYNCED_TABLES, never input``), so a
reader can tell a considered exception from a silenced warning. Bandit's
``# nosec`` must name its check (``# nosec B608``) and have a reason too: its
own, or the ``noqa`` beside it for the same rule in ruff. Tests are exempt.
Exits 1 if any lack one.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ["numbergoup", "libs", "NumberGoUp.pyw"]
NOQA = re.compile(r"#\s*noqa(?P<rest>[^\n]*)")
NOSEC = re.compile(r"#\s*nosec(?P<rest>[^#\n]*)")
NOSEC_NAMED = re.compile(r"\s+B[0-9]{3}(?:\s*,\s*B[0-9]{3})*(?P<why>\s+-\s+\S)?")
REASON = re.compile(r":\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*\s+-\s+\S")


def files(paths: list[str]) -> list[Path]:
    """Return the Python files under ``paths`` (from the repository's root), less tests."""
    found = []
    for name in paths:
        path = ROOT / name
        for file in [path] if path.is_file() else sorted(path.rglob("*.py")):
            if "tests" not in file.relative_to(ROOT).parts:
                found.append(file)
    return found


def unexplained(text: str) -> list[tuple[int, str]]:
    """Return (line number, line) for each suppression in ``text`` with no reason."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        noqa = NOQA.search(line)
        explained = noqa is not None and REASON.match(noqa["rest"]) is not None
        nosec = NOSEC.search(line)
        named = NOSEC_NAMED.match(nosec["rest"]) if nosec else None
        if (noqa and not explained) or (
            nosec and (named is None or not (named["why"] or explained))
        ):
            found.append((number, line.strip()))
    return found


def main(arguments: list[str]) -> int:
    problems = [
        f"{file.relative_to(ROOT).as_posix()}:{number}: {line}"
        for file in files(arguments or DEFAULT)
        for number, line in unexplained(file.read_text(encoding="utf-8"))
    ]
    for problem in problems:
        print(problem)
    print(
        f"{len(problems)} suppression(s) without a reason"
        if problems
        else "Every suppression says why."
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
