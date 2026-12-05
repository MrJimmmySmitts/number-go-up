"""Check every cross-reference in the docstrings names something real: ``python tools/audit/refs.py``.

Docstrings point at code with Sphinx roles (:class:`Fit`, :meth:`Camera.zoom`,
:mod:`sketchkit.flet.shapes`, ...). A reference to something renamed, moved or
never there (a "hallucinated" one) misleads whoever reads it. This imports
each module of the app and the libraries and resolves each reference the way a
reader would: a dotted name from the top (``numbergoup.x.y``), else from the
module's own names, else from the class the docstring is in; an attribute set
on ``self`` counts. Exits 1 if any don't resolve.
"""

import ast
import builtins
import importlib
import os
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [ROOT / "numbergoup", *sorted((ROOT / "libs").glob("*/src/*"))]
ROLE = re.compile(
    r":(?:mod|class|meth|func|attr|data|exc|obj|const|type):`~?\.?(?P<target>[\w.]+)`"
)
MISSING = object()

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def module_name(path: Path) -> str:
    """Return the import name of the module at ``path``."""
    for source in SOURCES:
        if path.is_relative_to(source):
            parts = [source.name, *path.relative_to(source).with_suffix("").parts]
            return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
    raise ValueError(path)


def lookup(thing: Any, dotted: list[str]) -> Any:
    """Return ``thing``'s attribute ``a.b.c``, or :data:`MISSING`."""
    for name in dotted:
        thing = getattr(thing, name, MISSING)
        if thing is MISSING:
            return MISSING
    return thing


def from_top(dotted: str) -> Any:
    """Return what a full dotted name names (a module, or something in one), or :data:`MISSING`."""
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            module = importlib.import_module(".".join(parts[:cut]))
        except ImportError:
            continue
        return lookup(module, parts[cut:])
    return MISSING


def self_attributes(tree: ast.Module) -> dict[str, set[str]]:
    """Return, for each class in a module, the names it sets on ``self`` or declares."""
    found: dict[str, set[str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        names = found.setdefault(node.name, set())
        for item in ast.walk(node):
            if isinstance(item, ast.Attribute) and isinstance(item.value, ast.Name):
                if item.value.id == "self" and isinstance(item.ctx, ast.Store):
                    names.add(item.attr)
            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                names.add(item.target.id)
    return found


def resolves(target: str, module: ModuleType, cls: str | None, attrs: dict[str, set[str]]) -> bool:
    """Return whether ``target``, written in ``module`` (in class ``cls``), names something."""
    parts = target.split(".")
    scopes: list[Any] = []
    if cls is not None:
        scopes.append(getattr(module, cls, MISSING))
    scopes += [module, builtins]
    for scope in scopes:
        if scope is not MISSING and lookup(scope, parts) is not MISSING:
            return True
    # An attribute set on self: Class.name (or just name, inside the class).
    owner, name = (parts[-2], parts[-1]) if len(parts) >= 2 else (cls, parts[-1])
    if owner is not None and name in attrs.get(owner, set()):
        return True
    if owner is not None and len(parts) >= 2:  # Class.name where the class is imported
        found = from_top(".".join(parts[:-1])) if "." in target else MISSING
        cls_obj = found if found is not MISSING else lookup(module, parts[:-1])
        source = getattr(cls_obj, "__module__", None)
        if cls_obj is not MISSING and source and source in sys.modules:
            tree = ast.parse(Path(sys.modules[source].__file__ or "").read_text(encoding="utf-8"))
            if name in self_attributes(tree).get(parts[-2], set()):
                return True
    return "." in target and from_top(target) is not MISSING


def docstrings(tree: ast.Module) -> list[tuple[str | None, int, str]]:
    """Return (enclosing class, line, text) for every docstring in a module."""
    found = []
    module_doc = ast.get_docstring(tree, clean=False)
    if module_doc:
        found.append((None, 1, module_doc))

    def visit(node: ast.AST, cls: str | None) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                inner = child.name if isinstance(child, ast.ClassDef) else cls
                text = ast.get_docstring(child, clean=False)
                if text:
                    found.append((inner, child.lineno, text))
                visit(child, inner)

    visit(tree, None)
    return found


def check(path: Path) -> list[str]:
    """Return the references in ``path``'s docstrings that don't resolve."""
    module = importlib.import_module(module_name(path))
    tree = ast.parse(path.read_text(encoding="utf-8"))
    attrs = self_attributes(tree)
    shown = path.relative_to(ROOT).as_posix()
    return [
        f"{shown}:{line}: {match['target']}"
        for cls, line, text in docstrings(tree)
        for match in ROLE.finditer(text)
        if not resolves(match["target"], module, cls, attrs)
    ]


def main() -> int:
    sys.path.insert(0, str(ROOT))
    problems = [
        problem
        for source in SOURCES
        for path in sorted(source.rglob("*.py"))
        if path.name != "__main__.py"  # (importing one runs the app)
        for problem in check(path)
    ]
    for problem in problems:
        print(problem)
    print(
        f"{len(problems)} reference(s) name nothing" if problems else "Every reference resolves."
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
