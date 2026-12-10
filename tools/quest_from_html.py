"""Make a quest file from an HTML guide: ``python tools/quest_from_html.py guide.html``.

``task quest:from-html -- "Cart and IT Launch Roadmap.html"`` writes
``Cart and IT Launch Roadmap.quest.md`` beside it, for the Quest Board's Import.

A guide can carry its quest itself, written for the Quest Board, in a script
block the browser ignores::

    <script type="text/x-quest+markdown" id="quest">
    # Launch the coffee cart
    ## M0 Advice and groundwork
    - [ ] Book a free mentor session
      One-on-one, 45 minutes, free.
    </script>

That is used as it is. A guide without one is read as best it can be: its
``<h1>`` (or ``<title>``) is the quest, the first paragraph says what it's for,
each ``<h2>``/``<h3>`` starts a stage, and each list item (or ticked box's label)
is a step. Either way the result is checked as the app checks an import, so a
file this writes always imports. Guides made with the ``guide-quest`` Claude
skill carry the block.

Options: ``--out PATH`` (where to write; ``-`` prints it), ``--force`` (replace a
file already there).
"""

from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from numbergoup.domain.errors import UserError  # noqa: E402 - after the path is set
from numbergoup.domain.quest_board import (  # noqa: E402
    MAX_DETAILS,
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_STEPS,
    MAX_SUMMARY,
)
from numbergoup.domain.quest_file import (  # noqa: E402
    SUFFIX,
    QuestPlan,
    StagePlan,
    StepPlan,
    read_quest_text,
    write_quest,
)

MAX_GUIDE_BYTES = 8 * 1024 * 1024
BREAKS = frozenset({"br", "div", "li", "ol", "p", "ul"})
BLOCK = re.compile(
    r"<script\b[^>]*\btype\s*=\s*[\"']text/x-quest\+markdown[\"'][^>]*>(.*?)</script\s*>",
    re.IGNORECASE | re.DOTALL,
)


def _short(text: str, limit: int) -> str:
    """Return ``text`` on one line, cut to ``limit`` characters at a word if it's longer."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


class _Guide(HTMLParser):
    """Collects a guide's title, first paragraph, headings and list items, in order."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.h1 = ""
        self.summary = ""
        self.items: list[tuple[str, str]] = []  # ("stage" or "step", text)
        self._open: str | None = None  # the tag whose text is being collected
        self._text: list[str] = []
        self._skip = 0  # inside <script>/<style>/<template>
        self._list_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if self._open is not None and tag in BREAKS:
            self._text.append(" ")  # words either side of a block stay apart
        if tag in {"script", "style", "template", "noscript"}:
            self._skip += 1
        elif tag in {"ul", "ol"}:
            self._list_depth += 1
        elif tag in {"title", "h1", "h2", "h3", "p", "li", "label"} and self._open is None:
            if tag == "li" and self._list_depth > 1:
                return  # a nested list's items are details, not steps
            self._open, self._text = tag, []

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "template", "noscript"}:
            self._skip = max(self._skip - 1, 0)
        elif tag in {"ul", "ol"}:
            self._list_depth = max(self._list_depth - 1, 0)
        if tag != self._open:
            return
        text = " ".join("".join(self._text).split())
        self._open = None
        if not text:
            return
        if tag == "title":
            self.title = self.title or text
        elif tag == "h1":
            self.h1 = self.h1 or text
        elif tag == "p":
            if self.h1 and not self.summary and not self.items:
                self.summary = text
        elif tag in {"h2", "h3"}:
            self.items.append(("stage", text))
        else:
            self.items.append(("step", text))

    def handle_data(self, data: str) -> None:
        if self._open is not None and not self._skip:
            self._text.append(data)


def plan_from_html(html: str) -> QuestPlan:
    """Return the quest a guide's HTML carries, or the best reading of its headings and lists."""
    block = BLOCK.search(html)
    if block is not None:
        return read_quest_text(block.group(1).strip("\n"))
    guide = _Guide()
    guide.feed(html)
    guide.close()
    title = guide.h1 or guide.title
    if not title:
        raise UserError("That guide has no <h1> or <title> to name the quest.")
    plan = QuestPlan(_short(title, MAX_QUEST_TITLE), _short(guide.summary, MAX_SUMMARY))
    stage = StagePlan("")
    plan.stages.append(stage)
    for kind, text in guide.items:
        if kind == "stage":
            stage = StagePlan(_short(text, MAX_STAGE))
            plan.stages.append(stage)
        elif plan.step_count < MAX_STEPS:
            first, _, rest = text.partition(". ")
            if len(text) <= MAX_STEP_TITLE or not rest:
                stage.steps.append(StepPlan(_short(text, MAX_STEP_TITLE)))
            else:  # a long item: its first sentence is the step, the rest its details
                stage.steps.append(
                    StepPlan(_short(first, MAX_STEP_TITLE), _short(rest, MAX_DETAILS))
                )
    plan.stages = [s for s in plan.stages if s.steps]
    if not plan.stages:
        raise UserError("That guide has no list items or ticked boxes to make steps from.")
    return read_quest_text(write_quest(plan))  # checked as an import would be


def convert(source: Path, out: Path | None = None, *, force: bool = False) -> Path | None:
    """Write ``source``'s quest file (beside it unless ``out`` says); return where (``None``: printed)."""
    if source.stat().st_size > MAX_GUIDE_BYTES:
        raise UserError(f"{source.name} is too big to be a guide.")
    plan = plan_from_html(source.read_text(encoding="utf-8", errors="replace"))
    text = write_quest(plan)
    if out is not None and str(out) == "-":
        sys.stdout.write(text)
        return None
    target = out or source.with_name(source.name.removesuffix(source.suffix) + SUFFIX)
    if target.exists() and not force:
        raise UserError(f"{target.name} is already there (--force replaces it).")
    target.write_text(text, encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    """Convert the guide named on the command line; say where the quest file went."""
    parser = argparse.ArgumentParser(description="Make a quest file from an HTML guide.")
    parser.add_argument("guide", type=Path, help="the guide's .html file")
    parser.add_argument("--out", type=Path, help="where to write it (- prints it)")
    parser.add_argument("--force", action="store_true", help="replace a quest file there")
    args = parser.parse_args(argv)
    try:
        target = convert(args.guide, args.out, force=args.force)
    except (OSError, UserError) as error:
        print(f"quest_from_html: {error}", file=sys.stderr)
        return 1
    if target is not None:
        plan = read_quest_text(target.read_text(encoding="utf-8"))
        print(f"Wrote {target} ({plan.step_count} steps in {len(plan.stages)} stages).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
