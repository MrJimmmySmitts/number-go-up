"""List the UI's sizes and colours that are off the design system: ``python tools/audit/design.py``.

``docs/design.md`` sets the rules and ``numbergoup/design.py`` holds the tokens: text
sizes from the type scale and none under 11 px, corners from the corner sizes,
margins and gaps on the 4 px grid, and ``faint`` never as the colour of text that has
to be read. This scans the desktop's (Qt) stylesheets and layout calls line by line,
and the phone's (Flet) controls through their syntax tree, since a control's
arguments span lines, and lists what breaks the rules, by file. ``--strict`` exits 1
if it found any (``task check`` runs it so).
"""

from __future__ import annotations

import ast
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from numbergoup.design import CORNERS, GRID, SMALLEST_TEXT, TYPE_SCALE  # noqa: E402 - after the path

SOURCES = ROOT / "numbergoup" / "ui_qt"
PHONE = ROOT / "numbergoup" / "ui_mobile"
PADDINGS = {"all", "only", "symmetric"}
"""``ft.Padding``'s constructors, whose numbers are spacing too."""
POINTS_TO_PIXELS = 4 / 3
"""Qt's points at 96 dpi: 9 pt is 12 px."""

FONT = re.compile(r"font-size: ?(\d+(?:\.\d+)?)(pt|px)")
POINT_SIZE = re.compile(r"setPointSizeF?\((\d+(?:\.\d+)?)\)")
RADIUS = re.compile(r"border-radius: ?(\d+)px")
SPACING = re.compile(r"setSpacing\((\d+)\)")
MARGINS = re.compile(r"setContentsMargins\((\d+), ?(\d+), ?(\d+), ?(\d+)\)")
FAINT_TEXT = re.compile(r"(?<![-\w])color: ?\{(?:p|palette|self\._palette)\.faint\}")
DISABLED = re.compile(r":disabled|\[other=|dayNumber|upcomingMark")

SCALE = {role.size for role in TYPE_SCALE}


def font_problem(size: float) -> str | None:
    """Return what is wrong with a text size in pixels, if anything."""
    if size < SMALLEST_TEXT - 0.01:
        return f"text {size:g} px is under {SMALLEST_TEXT} px"
    if round(size) not in SCALE:
        return f"text {size:g} px is off the type scale"
    return None


def problems(line: str) -> list[str]:
    """Return the design rules one line of code breaks."""
    found: list[str] = []
    for value, unit in FONT.findall(line):
        size = float(value) * (POINTS_TO_PIXELS if unit == "pt" else 1)
        if "{SMALLEST_TEXT}" not in line and (problem := font_problem(size)):
            found.append(problem)
    for value in POINT_SIZE.findall(line):
        if problem := font_problem(float(value) * POINTS_TO_PIXELS):
            found.append(problem)
    found += [
        f"corner {value} px is off the corner sizes"
        for value in RADIUS.findall(line)
        if int(value) not in CORNERS
    ]
    found += [
        f"gap {value} is off the 4 px grid" for value in SPACING.findall(line) if int(value) % GRID
    ]
    for margins in MARGINS.findall(line):
        if any(int(value) % GRID for value in margins):
            found.append(f"margins ({', '.join(margins)}) are off the 4 px grid")
    if FAINT_TEXT.search(line) and not DISABLED.search(line):
        found.append("faint used as a text colour (use muted)")
    return found


def _number(node: ast.expr) -> float | None:
    """Return ``node``'s value if it is a number written in the code."""
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    return None


def _name(node: ast.expr) -> str:
    """Return a called thing's last name: ``Text`` for ``ft.Text``."""
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def _off_grid(value: float) -> bool:
    return value % GRID != 0


def phone_problems(call: ast.Call) -> list[tuple[int, str]]:
    """Return the design rules one Flet call breaks, with their line numbers."""
    found: list[tuple[int, str]] = []
    name = _name(call.func)
    for keyword in call.keywords:
        value = _number(keyword.value)
        line = keyword.value.lineno
        if keyword.arg in ("size", "text_size") and name in ("Text", "TextField"):
            if value is not None and (problem := font_problem(value)):
                found.append((line, problem))
        elif keyword.arg == "border_radius" and value is not None and value not in CORNERS:
            found.append((line, f"corner {value:g} px is off the corner sizes"))
        elif keyword.arg in ("spacing", "run_spacing", "padding") and value is not None:
            if _off_grid(value):
                found.append((line, f"{keyword.arg} {value:g} is off the 4 px grid"))
        elif keyword.arg == "color" and name == "Text" and _name(keyword.value) == "faint":
            found.append((line, "faint used as a text colour (use muted)"))
    if name in PADDINGS and _name(getattr(call.func, "value", call.func)) == "Padding":
        numbers = [_number(arg) for arg in [*call.args, *(k.value for k in call.keywords)]]
        if any(value is not None and _off_grid(value) for value in numbers):
            found.append((call.lineno, "padding is off the 4 px grid"))
    return found


def scan() -> dict[Path, list[tuple[int, str]]]:
    """Return each file's broken rules, with their line numbers."""
    report: dict[Path, list[tuple[int, str]]] = {}
    for path in sorted(SOURCES.rglob("*.py")):
        lines = path.read_text(encoding="utf-8").splitlines()
        found = [
            (number, problem) for number, line in enumerate(lines, 1) for problem in problems(line)
        ]
        if found:
            report[path] = found
    for path in sorted(PHONE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found = sorted(
            problem
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for problem in phone_problems(node)
        )
        if found:
            report[path] = found
    return report


def main(argv: list[str]) -> int:
    """Print the report; with ``--strict``, exit 1 if anything is off the system."""
    report = scan()
    kinds: Counter[str] = Counter()
    for path, found in report.items():
        print(f"{path.relative_to(ROOT).as_posix()}: {len(found)}")
        for number, problem in found:
            print(f"    {number}: {problem}")
            kinds[problem.split(" ")[0]] += 1
    total = sum(kinds.values())
    summary = ", ".join(f"{count} {kind}" for kind, count in kinds.most_common())
    print(f"\n{total} off the design system" + (f" ({summary})" if total else ""))
    return 1 if total and "--strict" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
