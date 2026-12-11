"""Reading an HTML guide as a quest: its quest block, or its headings and lists.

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
is a step. Either way the result is checked as an import is, so what this returns
always imports. Nothing in the guide is run or fetched: it's only read as text.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_board import (
    MAX_DETAILS,
    MAX_QUEST_TITLE,
    MAX_STAGE,
    MAX_STEP_TITLE,
    MAX_STEPS,
    MAX_SUMMARY,
)
from numbergoup.domain.quest_file import (
    QuestFileError,
    QuestPlan,
    StagePlan,
    StepPlan,
    read_quest_text,
    write_quest,
)

GUIDE_SUFFIXES = frozenset({".html", ".htm"})
"""The file names read as guides rather than as quest files."""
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


def read_guide(data: bytes) -> QuestPlan:
    """Read a guide's bytes (at most :data:`MAX_GUIDE_BYTES`) as a quest.

    Raises:
        QuestFileError: if it's too big, or has no quest to read.
    """
    if len(data) > MAX_GUIDE_BYTES:
        raise QuestFileError("That guide is too big to read (over 8 MB).")
    text = data.decode("utf-8-sig", errors="replace")
    try:
        return plan_from_html(text)
    except QuestFileError:
        raise
    except UserError as error:
        raise QuestFileError(str(error)) from None
