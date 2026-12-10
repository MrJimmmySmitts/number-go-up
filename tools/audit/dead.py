"""Look for dead code with vulture: ``python tools/audit/dead.py [--allow | --tests-only]``.

Scans the app, the libraries, their tests and the tools together, so a name
only the tests use (a test hook, a library's API) counts as used. What vulture
can't see being used (Qt calling an overridden handler, Flet reading an
attribute set on a control, an enum member read by name) is listed in
``vulture_allowlist.py``. Exits 1 if anything else looks unused.

``--allow`` rewrites the allow-list from what vulture finds now: run it only
after checking by hand that each new finding is a false positive.

``--tests-only`` (advisory) scans the app alone, and lists the functions,
methods, properties and classes nothing but the tests and tools use: test
hooks, which are fine, and bloat kept alive by its tests, which isn't. Exits 1
if it lists any. Attributes and constants are left out: on Flet controls and in
enums they're read by name, which vulture can't see, and so are Qt's handlers.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = Path(__file__).with_name("vulture_allowlist.py")
APP = ["numbergoup", "NumberGoUp.pyw"]
PATHS = [*APP, "tests", "tools"]
APP_ONLY = [*APP, "tools/audit/vulture_allowlist.py"]
KINDS = ("unused function", "unused method", "unused property", "unused class")
QT_NAME = re.compile(r"'[a-z]+[A-Z]\w*'")  # Qt's camelCase handlers: Qt calls them
EXCLUDE = "*/mobile/*"  # the phone build's copies (the allow-list in tools/ is read)
CONFIDENCE = "60"
HEADER = '''"""Names vulture would call unused that are used: generated, then checked by hand.

Qt and Flet call overridden handlers and read attributes set on their
controls; enum members and dataclass fields are read by name. Regenerate with
``python tools/audit/dead.py --allow`` after checking each new finding.
"""

# ruff: noqa
# mypy: ignore-errors

'''


def vulture(*extra: str, paths: list[str] = PATHS) -> subprocess.CompletedProcess[str]:
    """Run vulture over ``paths`` (the whole project) with ``extra`` arguments."""
    exclude = EXCLUDE + (",vulture_allowlist.py" if "--make-whitelist" in extra else "")
    command = [sys.executable, "-m", "vulture", *paths, "--exclude", exclude]
    command += ["--min-confidence", CONFIDENCE, *extra]
    return subprocess.run(  # noqa: S603 - our own interpreter and fixed arguments
        command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )


def main(argv: list[str]) -> int:
    if "--allow" in argv:
        found = vulture("--make-whitelist").stdout.replace("\\", "/")
        ALLOWLIST.write_text(HEADER + found, encoding="utf-8", newline="\n")
        print(f"Wrote {ALLOWLIST.relative_to(ROOT).as_posix()}")
        return 0
    if "--tests-only" in argv:
        lines = vulture(paths=APP_ONLY).stdout.splitlines()
        found = [
            line for line in lines if any(k in line for k in KINDS) and not QT_NAME.search(line)
        ]
        print("\n".join(found) or "Nothing in the app is used only by the tests.")
        return 1 if found else 0
    result = vulture()
    print(result.stdout.strip() or "Nothing looks unused.")
    return result.returncode and 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
