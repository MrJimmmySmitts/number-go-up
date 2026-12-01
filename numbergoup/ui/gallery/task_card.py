"""One task tile: press and hold to complete it, drag to scroll its gallery."""

from __future__ import annotations

import functools
import tkinter as tk
from typing import Any, TYPE_CHECKING

from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import describe_schedule
from numbergoup.domain.tasks import TaskState
from numbergoup.ui.theme import (
    mix,
    on_hover,
    rarity_colour,
    skill_colour,
    tint,
    with_descendants,
    wrap_to_width,
)
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.hold_orb import HoldOrb
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.hold import HoldTarget
from numbergoup.ui.gallery.scroller import Gallery

if TYPE_CHECKING:
    from numbergoup.ui.host import CardHost


class TaskCard(HoldTarget):
    """One task tile. Press and hold it to complete the task; drag to scroll its gallery."""

    def __init__(
        self,
        app: CardHost,
        parent: tk.Misc,
        state: TaskState,
        *,
        gallery: Gallery | None = None,
        badge: tuple[str, str] | None = None,
        done: bool | None = None,
        locked: str | None = None,
    ) -> None:
        """Build the tile inside ``parent`` (the caller places it).

        Args:
            gallery: The gallery the card scrolls with, if any.
            badge: Text and colour for a small tag, such as ``("TODAY", blue)``.
            done: Overrides whether the card shows as done (for a duty's day).
            locked: If set, holding the card shows this message instead of completing it.
        """
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.app = app
        self.state = state
        self.task = state.task
        self.locked = locked
        self._gallery = gallery
        finished = state.done_today if done is None else done
        self._finished = finished
        colour = rarity_colour(self.task.rarity, palette)
        surface = palette.surface
        self._rest_fill = palette.raised if finished or locked else surface
        self.tile = Panel(
            parent, theme, bg=surface, fill=self._rest_fill,
            outline=mix(palette.border, colour, 0.25 if locked else 0.5), radius=14,
            padx=10, pady=8,
        )  # fmt: skip
        inner = self.tile.inner
        top = tk.Frame(inner, bg=self._rest_fill)
        top.pack(fill="x")
        if badge is not None:
            text, tone = badge
            Chip(
                top, theme, text, bg=self._rest_fill, fill=tint(tone, palette), fg=tone,
                font=fonts.tiny_bold, padx=5, pady=1,
            ).pack(side="left", padx=(0, px(5)))  # fmt: skip
        tag = self.task.rarity.label.upper()
        if self.task.starred and badge is None:
            tag = "★ " + tag
        tk.Label(top, text=tag, font=fonts.tiny_bold, bg=self._rest_fill, fg=colour).pack(
            side="left"
        )
        if state.streak >= 2:
            tk.Label(
                top, text=f"  ▲{state.streak}", font=fonts.tiny_bold, bg=self._rest_fill,
                fg=palette.amber,
            ).pack(side="left")  # fmt: skip
        self.orb = HoldOrb(top, theme, bg=self._rest_fill, colour=colour, done=finished, size=22)
        self.orb.pack(side="right")

        bottom = tk.Frame(inner, bg=self._rest_fill)
        bottom.pack(side="bottom", fill="x")
        for skill in self.task.skills:
            tone = skill_colour(skill, palette)
            Chip(
                bottom, theme, f"{skill.short} +{state.reward}", bg=self._rest_fill,
                fill=palette.track if finished else tint(tone, palette),
                fg=palette.faint if finished else tone, font=fonts.tiny_bold, padx=5, pady=1,
            ).pack(side="left", padx=(0, px(3)))  # fmt: skip

        title_colour = palette.text if self.task.rarity is Rarity.COMMON else colour
        title = tk.Label(
            inner,
            text=self.task.title,
            font=fonts.body_struck if finished else fonts.body_bold,
            bg=self._rest_fill,
            fg=palette.faint if finished or locked else title_colour,
            anchor="nw",
            justify="left",
        )
        title.pack(fill="both", expand=True, pady=(px(3), px(3)))
        wrap_to_width(title)

        for widget in with_descendants(self.tile):
            widget.bind("<ButtonPress-1>", self._press)
            widget.bind("<B1-Motion>", self._drag)
            widget.bind("<ButtonRelease-1>", self._release)
            widget.bind("<Button-3>", functools.partial(self._menu))
            widget["cursor"] = "hand2"
        on_hover(self.tile, self._hover_on, self._hover_off)

    @property
    def done(self) -> bool:
        """Return whether this card shows as done."""
        return self._finished or self.orb.done

    def _press(self, event: tk.Event[Any]) -> None:
        if self._gallery is not None:
            self._gallery.press(event)
        self.app.begin_hold(self)

    def _drag(self, event: tk.Event[Any]) -> None:
        if self._gallery is not None and self._gallery.drag(event):
            self.app.cancel_hold(self)

    def _release(self, _event: tk.Event[Any]) -> None:
        dragged = self._gallery.release() if self._gallery is not None else False
        self.app.end_hold(self, quiet=dragged)

    def _menu(self, event: tk.Event[Any]) -> None:
        self.app.task_menu(event, self.state)

    def _hover_on(self) -> None:
        self.tile.set_fill(self.app.palette.hover)
        if not self.locked:
            self.orb.set_hover(True)
        if self.locked:
            hint = self.locked
        elif self.done:
            hint = "done (right-click to undo)"
        else:
            hint = "press and hold to complete"
        schedule = f"  ·  {describe_schedule(self.task.weekdays)}" if self.task.weekdays else ""
        self.app.say(
            f"{self.task.title}  ·  {self.task.category.label}{schedule}  ·  {hint}", seconds=4
        )

    def _hover_off(self) -> None:
        self.tile.set_fill(self._rest_fill)
        self.orb.set_hover(False)
