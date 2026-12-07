"""Guards the package layout: each layer imports only from the layers below it.

Layers, lowest first (a module may import from any lower layer, never a higher one):

0. ``domain``                     records and rules, no other numbergoup imports
1. ``catalogue``, ``vault``,      built-in tasks; encryption;
   ``palette``, ``square``,       colours shared by every UI; the Town Square's layout;
   ``games``                      the games' rules
2. ``storage``                    the database
3. ``sync``                       merging two copies of a profile
4. ``profiles``, ``service``,     profiles over storage; the operations the UI calls;
   ``sound``                      sound effects
5. ``wording``                    the Town Square's words and icons, shared by both UIs
6. ``drawing``                    the games drawn (through a sketch each UI gives), shared
7. ``ui_qt``, ``ui_mobile``       the Qt (PySide6) UI; the Android (Flet) UI
8. ``smoke``                      ``--smoke-test``: checks an installed copy works
9. ``main``                       start-up, wires everything together
10. ``__main__``                  ``python -m numbergoup``, just runs ``main``

Modules inside one package (such as ``storage.*`` or ``ui_qt.*``) may import each
other, as long as there are no cycles. Imports under ``if TYPE_CHECKING:`` are
type hints only and don't count.
"""

from __future__ import annotations

import ast
import importlib
import os
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

PACKAGE = Path(__file__).resolve().parent.parent / "numbergoup"
LIBS = Path(__file__).resolve().parent.parent / "libs"
LAYERS = {
    "domain": 0,
    "catalogue": 1,
    "sealing": 1,
    "palette": 1,
    "square": 1,
    "games": 1,
    "storage": 2,
    "sync": 3,
    "profiles": 4,
    "service": 4,
    "sound": 4,
    "wording": 5,
    "drawing": 6,
    "ui_qt": 7,
    "ui_mobile": 7,
    "smoke": 8,
    "main": 9,
    "__main__": 10,
}


def module_name(path: Path) -> str:
    parts = list(path.relative_to(PACKAGE.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def layer_of(module: str) -> int:
    """Return the layer of ``numbergoup.<top>...``."""
    parts = module.split(".")
    if len(parts) == 1:
        return -1  # the package itself (its docstring only)
    top = parts[1]
    if top not in LAYERS:
        raise AssertionError(f"{module} isn't in a layer; add it to LAYERS in {__file__}")
    return LAYERS[top]


def runtime_imports(path: Path) -> set[str]:
    """Return the numbergoup modules ``path`` imports, ignoring TYPE_CHECKING blocks."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    type_only: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            type_only.update(id(sub) for sub in ast.walk(node))
    found = set()
    for node in ast.walk(tree):
        if id(node) in type_only:
            continue
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if node.module.startswith("numbergoup"):
                found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names if a.name.startswith("numbergoup"))
    return found


def all_imports(path: Path) -> set[str]:
    """Return every module ``path`` imports, including type-only and nested imports."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
    return found


def all_modules() -> dict[str, Path]:
    return {module_name(path): path for path in sorted(PACKAGE.rglob("*.py"))}


# The phone's logic that the desktop tests run, so it can't need Flet.
FLET_FREE = {
    "numbergoup.ui_mobile.arcade.play",
    "numbergoup.ui_mobile.arcade.shelf",
    "numbergoup.ui_mobile.autosync",
    "numbergoup.ui_mobile.companion",
    "numbergoup.ui_mobile.companion_parts.everyday",
    "numbergoup.ui_mobile.companion_parts.games",
    "numbergoup.ui_mobile.companion_parts.linking",
    "numbergoup.ui_mobile.companion_parts.open_profile",
    "numbergoup.ui_mobile.paths",
    "numbergoup.ui_mobile.tavern",
    "numbergoup.ui_mobile.today",
}


class ArchitectureTests(unittest.TestCase):
    def test_every_module_belongs_to_a_layer(self) -> None:
        for name in all_modules():
            layer_of(name)

    def test_layers_only_import_downwards(self) -> None:
        problems = []
        for name, path in all_modules().items():
            source_layer = layer_of(name)
            for target in runtime_imports(path):
                target_layer = layer_of(target)
                same_package = name.split(".")[:2] == target.split(".")[:2]
                if target_layer >= source_layer and not same_package and target_layer != -1:
                    problems.append(f"{name} (layer {source_layer}) imports {target}")
        self.assertEqual(problems, [], "imports that go sideways or upwards")

    def test_no_import_cycles(self) -> None:
        modules = all_modules()
        graph = {name: runtime_imports(path) & modules.keys() for name, path in modules.items()}
        visiting: list[str] = []
        done: set[str] = set()

        def visit(name: str) -> None:
            if name in done:
                return
            if name in visiting:
                cycle = [*visiting[visiting.index(name) :], name]
                raise AssertionError("import cycle: " + " -> ".join(cycle))
            visiting.append(name)
            for target in sorted(graph[name]):
                visit(target)
            visiting.pop()
            done.add(name)

        for name in sorted(graph):
            visit(name)

    def test_no_module_reaches_into_another_objects_private_names(self) -> None:
        problems = []
        for name, path in all_modules().items():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Attribute)
                    and node.attr.startswith("_")
                    and not node.attr.startswith("__")
                    and not (isinstance(node.value, ast.Name) and node.value.id in {"self", "cls"})
                    and not (isinstance(node.value, ast.Name) and node.value.id in {"os", "sys"})
                ):
                    problems.append(f"{name}:{node.lineno} .{node.attr}")
        self.assertEqual(problems, [], "private names used from outside their object")

    def test_only_the_ui_uses_a_toolkit(self) -> None:
        """The core is toolkit-free (Qt stays in ``ui_qt``, Flet in ``ui_mobile``)."""
        problems = []
        for name, path in all_modules().items():
            imported = all_imports(path)
            if any(i == "tkinter" or i.startswith("tkinter.") for i in imported):
                problems.append(f"{name} uses tkinter")
            qt_used = any(i.startswith(("PySide6", "shiboken6")) for i in imported)
            if qt_used and not name.startswith("numbergoup.ui_qt"):
                problems.append(f"{name} uses Qt")
            flet_used = any(i.split(".")[0] in ("flet", "flet_audio") for i in imported)
            if flet_used and not name.startswith("numbergoup.ui_mobile"):
                problems.append(f"{name} uses Flet")
            if flet_used and name in FLET_FREE:
                problems.append(f"{name} must run without Flet, in the tests")
        self.assertEqual(problems, [])

    def test_only_start_up_knows_the_main_window(self) -> None:
        """Components take a small host interface (``ui_qt.host``), not the window."""
        windows = {
            "numbergoup.ui_qt.app": {
                "numbergoup.ui_qt.main",
                "numbergoup.ui_qt.app",
                "numbergoup.ui_qt.smoke",
            },
        }
        problems = []
        for name, path in all_modules().items():
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module in windows
                    and name not in windows[node.module]
                ):
                    problems.append(f"{name}:{node.lineno} imports {node.module}")
        self.assertEqual(problems, [], "use an interface from ui_qt.host instead")

    def test_no_module_imports_another_modules_private_names(self) -> None:
        problems = []
        for name, path in all_modules().items():
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                    "numbergoup"
                ):
                    problems += [
                        f"{name} imports {node.module}.{alias.name}"
                        for alias in node.names
                        if alias.name.startswith("_")
                    ]
        self.assertEqual(problems, [], "make shared names public instead")

    def test_the_libraries_stand_alone(self) -> None:
        """A library imports no app code, and sketchkit's core no toolkit (only its back ends)."""
        problems = []
        for path in sorted(LIBS.rglob("src/**/*.py")):
            source = path.relative_to(LIBS).as_posix()
            for module in all_imports(path):
                top = module.split(".")[0]
                if top == "numbergoup":
                    problems.append(f"{source} imports {module}")
                core = "/sketchkit/" in source and not any(
                    part in source for part in ("/sketchkit/qt/", "/sketchkit/flet/")
                )
                if core and top in {"flet", "PySide6"}:
                    problems.append(f"{source} needs {top}")
        self.assertEqual(problems, [])

    def test_every_module_imports(self) -> None:
        """Each module loads on its own, even ones only the type checker or a phone reads."""
        toolkits = ("PySide6", "shiboken6", "flet", "flet_audio")
        for name in all_modules():
            if name == "numbergoup.__main__":
                continue  # importing it starts the app
            with self.subTest(name):
                try:
                    importlib.import_module(name)
                except ImportError as error:
                    if (error.name or "").split(".")[0] not in toolkits:
                        raise
                    self.skipTest(f"{error.name} isn't installed")


if __name__ == "__main__":
    unittest.main()
