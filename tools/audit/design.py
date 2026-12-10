"""List the desktop UI's sizes and colours that are off the design system: ``python tools/audit/design.py``.

``docs/design.md`` sets the rules and ``numbergoup/design.py`` holds the tokens: text
sizes from the type scale and none under 11 px, corners from the corner sizes,
margins and gaps on the 4 px grid, and ``faint`` never as the colour of text that has
to be read. This scans the Qt code's stylesheets and layout calls and lists what
breaks them, by file, so the UI pass can drive the count to nothing. It only advises
(exit 0); ``--strict`` exits 1 if it found any.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from numbergoup.design import CORNERS, GRID, SMALLEST_TEXT, TYPE_SCALE  # noqa: E402 - after the path

SOURCES = ROOT / "numbergoup" / "ui_qt"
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
