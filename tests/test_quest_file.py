"""Tests for quest files: reading them, writing them back, and refusing anything else."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.quest_board import MAX_STEPS
from numbergoup.domain.quest_file import (
    MAX_FILE_BYTES,
    QuestFileError,
    QuestPlan,
    StagePlan,
    StepPlan,
    file_name,
    read_quest_file,
    read_quest_text,
    write_quest,
)

CART = """\
# Launch the coffee cart
From a business plan
to the first weekend.

<!-- made from the roadmap -->
## M0 Advice and groundwork
- [ ] Book a free mentor session
  One-on-one, 45 minutes, free.
  Bring the plan.
- [x] Order the credit reports

### M1 Credit health
* [X] Dispute any errors
1. Write the budget
2) Save three months
"""


class ReadingTests(unittest.TestCase):
    def test_a_file_s_title_summary_stages_steps_and_details(self) -> None:
        plan = read_quest_text(CART)
        self.assertEqual(plan.title, "Launch the coffee cart")
        self.assertEqual(plan.summary, "From a business plan to the first weekend.")
        self.assertEqual([stage.name for stage in plan.stages],
                         ["M0 Advice and groundwork", "M1 Credit health"])  # fmt: skip
        first = plan.stages[0].steps
        self.assertEqual((first[0].title, first[0].details, first[0].done),
                         ("Book a free mentor session",
                          "One-on-one, 45 minutes, free.\nBring the plan.", False))  # fmt: skip
        self.assertTrue(first[1].done)
        self.assertEqual([(s.title, s.done) for s in plan.stages[1].steps],
                         [("Dispute any errors", True), ("Write the budget", False),
                          ("Save three months", False)])  # fmt: skip
        self.assertEqual(plan.step_count, 5)

    def test_steps_before_any_stage_have_none(self) -> None:
        plan = read_quest_text("# Tidy the shed\n- [ ] Sort the tools\n- Sweep\n")
        self.assertEqual([(stage.name, len(stage.steps)) for stage in plan.stages], [("", 2)])

    def test_a_stage_with_no_steps_is_dropped(self) -> None:
        plan = read_quest_text("# Q\n## Empty\n## Full\n- [ ] One\n")
        self.assertEqual([stage.name for stage in plan.stages], ["Full"])

    def test_writing_and_reading_back_keeps_everything(self) -> None:
        plan = read_quest_text(CART)
        again = read_quest_text(write_quest(plan))
        self.assertEqual(again, plan)

    def test_an_unnamed_stage_after_the_first_gets_a_heading(self) -> None:
        plan = QuestPlan(
            "Q", "", [StagePlan("A", [StepPlan("one")]), StagePlan("", [StepPlan("two")])]
        )
        again = read_quest_text(write_quest(plan))
        self.assertEqual([stage.name for stage in again.stages], ["A", "More steps"])

    def test_a_byte_order_mark_is_fine(self) -> None:
        self.assertEqual(read_quest_file(b"\xef\xbb\xbf# Q\n- [ ] one\n").title, "Q")

    def test_file_names_are_safe(self) -> None:
        self.assertEqual(file_name("Cart & IT: launch!"), "cart-it-launch.quest.md")
        self.assertEqual(file_name("../../etc/passwd"), "etc-passwd.quest.md")
        self.assertEqual(file_name("???"), "quest.quest.md")


class HostileFileTests(unittest.TestCase):
    """A quest file comes from outside: anything that isn't one is refused with a reason."""

    def refused(self, data: bytes) -> str:
        with self.assertRaises(QuestFileError) as caught:
            read_quest_file(data)
        return str(caught.exception)

    def test_wrong_shapes_are_refused_with_the_line(self) -> None:
        self.assertIn("empty", self.refused(b""))
        self.assertIn("Line 1", self.refused(b"Just some text\n- [ ] step\n"))
        self.assertIn("no steps", self.refused(b"# A quest\nWith a summary only\n"))
        self.assertIn("Line 3", self.refused(b"# Q\n## S\nloose text\n"))
        self.assertIn("Line 2", self.refused(b"# Q\n# Another title\n- [ ] s\n"))

    def test_fields_too_long_are_refused(self) -> None:
        self.assertIn("Line 1", self.refused(b"# " + b"t" * 81 + b"\n- [ ] s\n"))
        self.assertIn("Line 2", self.refused(b"# Q\n## " + b"s" * 81 + b"\n- [ ] s\n"))
        self.assertIn("Line 2", self.refused(b"# Q\n- [ ] " + b"s" * 201 + b"\n"))
        self.assertIn("Line 2", self.refused(b"# Q\n- [ ] s\n  " + b"d" * 1001 + b"\n"))
        self.assertIn("What it's for", self.refused(b"# Q\n" + b"w" * 301 + b"\n- [ ] s\n"))

    def test_binary_oversized_and_too_many_steps_are_refused(self) -> None:
        self.assertIn("UTF-8", self.refused(b"# Q\n- [ ] \xff\xfe\n"))
        self.assertIn("text", self.refused(b"# Q\n- [ ] a\x00b\n"))
        self.assertIn("too big", self.refused(b"# Q\n" + b"- [ ] s\n" * (MAX_FILE_BYTES // 7)))
        many = b"# Q\n" + b"- [ ] s\n" * (MAX_STEPS + 1)
        self.assertIn(str(MAX_STEPS), self.refused(many))

    def test_sql_and_markup_are_only_text(self) -> None:
        plan = read_quest_file(b"# Q'); DROP TABLE quests; --\n- [ ] <script>alert(1)</script>\n")
        self.assertEqual(plan.title, "Q'); DROP TABLE quests; --")
        self.assertEqual(plan.stages[0].steps[0].title, "<script>alert(1)</script>")


if __name__ == "__main__":
    unittest.main()
