"""Tests for tools/quest_from_html.py: a guide's quest block, or its headings and lists."""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_file import read_quest_text

ROOT = Path(__file__).resolve().parent.parent


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "quest_from_html", ROOT / "tools" / "quest_from_html.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()

WITH_BLOCK = """<!doctype html><html><head><title>Roadmap</title></head><body>
<h1>Something else entirely</h1>
<script type="text/x-quest+markdown" id="quest">
# Launch the coffee cart
## M0 Advice
- [ ] Book a mentor session
  45 minutes & free.
</script>
<script>const M = [];</script>
</body></html>"""

PLAIN = """<!doctype html><html><head><title>Tab title</title>
<style>li { color: red }</style></head><body>
<h1>Plan the &amp; IT side</h1>
<p>Contracts and a <b>first</b> product.</p>
<h2>Setup</h2>
<ul><li>Register an ABN</li>
<li>Get insurance<ul><li>nested detail</li></ul></li></ul>
<h3>Sales</h3>
<ol><li>Write a rate card. Hourly and fixed prices, with a minimum of one hour for
callouts, travel charged after 20 km, and a written quote for anything over a day,
so that every client knows what they are paying before the work starts, and
nothing comes as a surprise on the invoice at the end of the month.</li></ol>
<label><input type="checkbox"> Tell three friends</label>
<script>document.write("<li>not a step</li>")</script>
</body></html>"""


class QuestFromHtmlTests(unittest.TestCase):
    def test_a_quest_block_is_used_as_it_is(self) -> None:
        plan = TOOL.plan_from_html(WITH_BLOCK)
        self.assertEqual(plan.title, "Launch the coffee cart")
        self.assertEqual(plan.stages[0].steps[0].details, "45 minutes & free.")

    def test_headings_and_lists_make_stages_and_steps(self) -> None:
        plan = TOOL.plan_from_html(PLAIN)
        self.assertEqual((plan.title, plan.summary),
                         ("Plan the & IT side", "Contracts and a first product."))  # fmt: skip
        self.assertEqual([s.name for s in plan.stages], ["Setup", "Sales"])
        self.assertEqual([s.title for s in plan.stages[0].steps],
                         ["Register an ABN", "Get insurance nested detail"])  # fmt: skip
        sales = plan.stages[1].steps
        self.assertEqual([s.title for s in sales], ["Write a rate card", "Tell three friends"])
        self.assertTrue(sales[0].details.startswith("Hourly and fixed prices"))

    def test_marks_in_a_block_or_a_list_are_kept_in_the_file(self) -> None:
        marked = WITH_BLOCK.replace("## M0 Advice", "## M0 Advice {critical}").replace(
            "- [ ] Book a mentor session",
            "- [ ] Critical: Book a mentor session\n- [ ] Checkpoint: Questions ready",
        )
        with tempfile.TemporaryDirectory() as folder:
            guide = Path(folder) / "Cart.html"
            guide.write_text(marked, encoding="utf-8")
            self.assertEqual(TOOL.main([str(guide)]), 0)
            text = (Path(folder) / "Cart.quest.md").read_text(encoding="utf-8")
        self.assertIn("## M0 Advice {critical}", text)
        self.assertIn("- [ ] Critical: Book a mentor session", text)
        self.assertIn("- [ ] Checkpoint: Questions ready", text)
        critical = PLAIN.replace("<li>Register an ABN", "<li>Critical: Register an ABN")
        listed = TOOL.plan_from_html(critical)
        first = listed.stages[0].steps[0]
        self.assertEqual((first.title, first.critical), ("Register an ABN", True))

    def test_a_guide_with_nothing_to_make_steps_from_is_refused(self) -> None:
        with self.assertRaises(UserError):
            TOOL.plan_from_html("<html><body><p>just words</p></body></html>")
        with self.assertRaises(UserError):
            TOOL.plan_from_html("<html><h1>Title</h1><p>no lists</p></html>")

    def test_it_writes_beside_the_guide_and_never_over_a_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            guide = Path(folder) / "IT plan.html"
            guide.write_text(PLAIN, encoding="utf-8")
            self.assertEqual(TOOL.main([str(guide)]), 0)
            made = Path(folder) / "IT plan.quest.md"
            self.assertEqual(read_quest_text(made.read_text(encoding="utf-8")).step_count, 4)
            self.assertEqual(TOOL.main([str(guide)]), 1, "already there")
            self.assertEqual(TOOL.main([str(guide), "--force"]), 0)


if __name__ == "__main__":
    unittest.main()
