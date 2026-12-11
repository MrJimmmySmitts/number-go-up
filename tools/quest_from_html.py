"""Make a quest file from an HTML guide: ``python tools/quest_from_html.py guide.html``.

``task quest:from-html -- "Cart and IT Launch Roadmap.html"`` writes
``Cart and IT Launch Roadmap.quest.md`` beside it. (The Quest Board's Import
reads a guide itself too: this is for keeping the quest file beside it.)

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
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from numbergoup.domain.errors import UserError  # noqa: E402 - after the path is set
from numbergoup.domain.quest_file import SUFFIX, read_quest_text, write_quest  # noqa: E402
from numbergoup.domain.quest_guide import MAX_GUIDE_BYTES, plan_from_html  # noqa: E402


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
