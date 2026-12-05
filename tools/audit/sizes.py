"""Report modules and classes big enough to be worth splitting: ``python tools/audit/sizes.py``.

One concern per module is the rule; size is the first sign one has more. This
lists modules over :data:`MODULE_LINES` lines and classes over
:data:`CLASS_METHODS` methods, in the app and the libraries, biggest first.
It only advises (exit 0); ``--strict`` exits 1 if it found any.
"""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [ROOT / "numbergoup", ROOT / "libs"]
MODULE_LINES = 400
CLASS_METHODS = 25


def measure(path: Path) -> tuple[int, list[tuple[str, int]]]:
    """Return a module's lines, and each of its classes with how many methods it has."""
    text = path.read_text(encoding="utf-8")
    classes = [
        (
            node.name,
            sum(isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef) for item in node.body),
        )
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.ClassDef)
    ]
    return len(text.splitlines()), classes


def main(arguments: list[str]) -> int:
    big_modules, big_classes = [], []
    for source in SOURCES:
        for path in sorted(source.rglob("*.py")):
            if "tests" in path.relative_to(ROOT).parts:
                continue
            name = path.relative_to(ROOT).as_posix()
            lines, classes = measure(path)
            if lines > MODULE_LINES:
                big_modules.append((lines, name))
            big_classes += [
                (count, f"{name}: {cls}") for cls, count in classes if count > CLASS_METHODS
            ]
    print(f"Modules over {MODULE_LINES} lines:")
    for lines, name in sorted(big_modules, reverse=True) or [(0, "(none)")]:
        print(f"  {lines:5d}  {name}" if lines else f"  {name}")
    print(f"Classes over {CLASS_METHODS} methods:")
    for count, name in sorted(big_classes, reverse=True) or [(0, "(none)")]:
        print(f"  {count:5d}  {name}" if count else f"  {name}")
    found = bool(big_modules or big_classes)
    return 1 if found and "--strict" in arguments else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
