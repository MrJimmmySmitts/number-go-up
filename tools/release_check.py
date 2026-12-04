"""Check a release tag matches the version everywhere: ``python tools/release_check.py v0.3.0``.

The release workflow runs it first, so a tag pushed before the version bump (or
a bump that missed a file) stops the release before anything is built.
Exits 0 when the tag is ``v`` plus the version in pyproject.toml,
mobile/pyproject.toml and numbergoup/domain/about.py.
"""

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def versions(root: Path = ROOT) -> dict[str, str]:
    """Return the version each file gives, by file."""
    found = {}
    for name in ("pyproject.toml", "mobile/pyproject.toml"):
        with (root / name).open("rb") as stream:
            found[name] = str(tomllib.load(stream)["project"]["version"])
    about = (root / "numbergoup" / "domain" / "about.py").read_text(encoding="utf-8")
    match = re.search(r'^VERSION = "([^"]+)"', about, re.MULTILINE)
    found["numbergoup/domain/about.py"] = match.group(1) if match else "(none)"
    return found


def problems(tag: str, found: dict[str, str]) -> list[str]:
    """Return what's wrong with releasing ``tag`` given the files' versions (none: fine)."""
    if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
        return [f"The tag {tag!r} isn't a version tag like v0.3.0."]
    wanted = tag[1:]
    return [
        f"{name} says {version}, not {wanted}."
        for name, version in found.items()
        if version != wanted
    ]


def main(arguments: list[str]) -> int:
    if len(arguments) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    found = problems(arguments[0], versions())
    for problem in found:
        print(problem, file=sys.stderr)
    if found:
        print("Bump the version in all three files, commit, then tag again.", file=sys.stderr)
        return 1
    print(f"{arguments[0]} matches the version everywhere.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
