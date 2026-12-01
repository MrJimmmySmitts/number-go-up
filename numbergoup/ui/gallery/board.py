"""A titled gallery of task cards: daily tasks or weekly duties."""

from __future__ import annotations

import contextlib
import functools
import tkinter as tk
from typing import Any, TYPE_CHECKING

from numbergoup.domain.categories import Category
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import WEEKDAY_NAMES
from numbergoup.ui.theme import mix, rarity_colour
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.new_task_dialog import NewTaskDialog
from numbergoup.ui.gallery.scroller import Gallery
from numbergoup.ui.gallery.task_card import TaskCard

if TYPE_CHECKING:
    from numbergoup.ui.host import BoardHost


ALL_DONE_DAILY = "All done for today!\nThey'll be back tomorrow. Records lists what you did."
ALL_DONE_DUTIES = "All caught up on this week's duties.\nEach comes back on its next due day."


class GalleryBoard:
    """A titled, sideways-scrolling row of task cards: daily tasks or weekly duties."""

    DAILY = "daily"
    DUTIES = "duties"
    SEARCH_LIMIT = 60

    def __init__(self, app: BoardHost, card: tk.Frame, kind: str) -> None:
        """Build the board inside ``card``."""
        self.app = app
        self.book = app.book
        self.kind = kind
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        self._category: Category | None = None
        self._rarity: Rarity | None = None
        self._search: Field | None = None
        self._search_job: str | None = None
        stored = app.book.setting(f"{kind}.filters", {})
        if isinstance(stored, dict):
            with contextlib.suppress(ValueError):
                self._category = Category(stored["category"]) if stored.get("category") else None
                self._rarity = Rarity(stored["rarity"]) if stored.get("rarity") else None

        top = tk.Frame(card, bg=surface)
        top.pack(fill="x")
        title = "Daily tasks" if kind == self.DAILY else "Weekly duties"
        tk.Label(top, text=title, font=fonts.heading, bg=surface, fg=palette.text).pack(side="left")
        self._subtitle = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._subtitle.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        arrows: dict[str, Any] = {
            "bg": surface, "fill": surface, "fg": palette.muted, "hover_fill": palette.hover,
            "font": fonts.heading, "padx": 8, "pady": 0, "radius": 8,
        }  # fmt: skip
        Chip(top, theme, "›", command=lambda: self.gallery.page(1), **arrows).pack(side="right")
        Chip(top, theme, "‹", command=lambda: self.gallery.page(-1), **arrows).pack(side="right")
        if kind == self.DAILY:
            Chip(
                top, theme, "＋ New", bg=surface, fill=palette.primary_soft, fg=palette.primary,
                hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
                font=fonts.small_bold, command=self._new_task, padx=10, pady=4, radius=10,
            ).pack(side="right", padx=(0, px(10)))  # fmt: skip
            self._build_filters(card)

        self.gallery = Gallery(card, theme, bg=surface)
        self.gallery.pack(fill="both", expand=True, pady=(px(8), 0))
        self.refresh()

    def _build_filters(self, card: tk.Frame) -> None:
        theme = self.app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        filters = tk.Frame(card, bg=surface)
        filters.pack(fill="x", pady=(px(8), 0))
        search = Field(
            filters, theme, f"Search {self.book.tasks.catalogue_size()} tasks…", bg=surface, width=1
        )
        search.pack(side="left", fill="x", expand=True)
        search.entry.bind("<KeyRelease>", lambda _event: self._search_soon(), add="+")
        search.entry.bind("<Escape>", lambda _event: self._clear_search())
        search.on_return(self.refresh)
        self._search = search
        picker: dict[str, Any] = {
            "bg": surface, "fill": palette.field, "fg": palette.text, "outline": palette.border,
            "hover_fill": palette.hover, "font": fonts.small_bold, "padx": 10, "pady": 7,
            "radius": 10,
        }  # fmt: skip
        self._category_chip = Chip(filters, theme, "", command=self._choose_category, **picker)
        self._category_chip.pack(side="left", padx=(px(6), 0))
        self._rarity_chip = Chip(filters, theme, "", command=self._choose_rarity, **picker)
        self._rarity_chip.pack(side="left", padx=(px(6), 0))
        self._paint_filters()

    # ----- drawing -----

    def refresh(self) -> None:
        """Rebuild the cards, keeping the scroll position."""
        self._search_job = None
        position = self.gallery.left
        self.gallery.clear()
        if self.kind == self.DAILY:
            self._fill_daily()
        else:
            self._fill_duties()
        self.gallery.after_idle(lambda: self.gallery.set_left(position))

    def _place(self, card: TaskCard) -> None:
        gap = self.app.theme.px(4)
        card.tile.configure(width=self.gallery.card_width)
        card.tile.pack(side="left", fill="y", padx=gap, pady=gap)

    def _fill_daily(self) -> None:
        query = self._search.value().strip() if self._search is not None else ""
        found = self.book.tasks.daily(query, self._category, self._rarity)
        # Finished tasks leave the list until tomorrow; Records lists them (with undo).
        states = [state for state in found if not state.done_today]
        done = len(found) - len(states)
        if query:
            extra = f"  ·  {done} done today" if done else ""
            self._subtitle.configure(text=f"{len(states)} found{extra}")
        else:
            self._subtitle.configure(text=f"{len(states)} to go  ·  {done} done today")
        if not states:
            if done and not query:
                self._message(ALL_DONE_DAILY)
            elif done:
                self._message(f"Everything matching “{query}” is done today.")
            else:
                self._message(
                    f"Nothing matches “{query}”." if query else "Nothing here with these filters.",
                    add_text=query,
                )
            return
        for state in states[: self.SEARCH_LIMIT]:
            self._place(TaskCard(self.app, self.gallery.inner, state, gallery=self.gallery))
        hidden = len(states) - self.SEARCH_LIMIT
        if hidden > 0:
            self._message(f"+ {hidden} more.\nNarrow the search to see them.", inline=True)

    def _fill_duties(self) -> None:
        palette = self.app.palette
        today = self.book.today()
        duties = self.book.tasks.weekly_duties()
        due_today = [duty for duty in duties if duty.day == today]
        done_today = sum(1 for duty in due_today if duty.done)
        weekday = f"{today:%A}"
        if due_today:
            self._subtitle.configure(text=f"{done_today} of {len(due_today)} due {weekday}")
        else:
            self._subtitle.configure(text=f"nothing due {weekday}")
        if not duties:
            self._message(
                "No weekly duties yet.\nRight-click any task  ›  Schedule to give it a day."
            )
            return
        # Done duties leave the list until they're next due; Records lists today's.
        waiting = [duty for duty in duties if not duty.done]
        if not waiting:
            self._message(ALL_DONE_DUTIES)
            return
        for duty in waiting:
            name = WEEKDAY_NAMES[duty.day.weekday()].upper()
            locked = None
            if duty.day == today:
                badge = ("TODAY", palette.primary)
            elif duty.day > today:
                badge = (name, palette.muted)
                locked = f"due {duty.day:%A}"
            else:
                badge = (f"MISSED {name}", palette.red)
                locked = f"was due {duty.day:%A}"
            self._place(
                TaskCard(
                    self.app, self.gallery.inner, duty.state, gallery=self.gallery,
                    badge=badge, locked=locked,
                )
            )  # fmt: skip

    def _message(self, text: str, *, add_text: str = "", inline: bool = False) -> None:
        palette, fonts, px = self.app.palette, self.app.fonts, self.app.theme.px
        holder = tk.Frame(self.gallery.inner, bg=palette.surface)
        holder.pack(side="left", fill="y", padx=px(14) if inline else px(4))
        tk.Label(
            holder, text=text, font=fonts.small if inline else fonts.body, bg=palette.surface,
            fg=palette.faint, justify="left",
        ).pack(anchor="w", pady=(px(18), 0))  # fmt: skip
        if add_text:
            Chip(
                holder, self.app.theme, f"＋ Add “{add_text}” as a new task", bg=palette.surface,
                fill=palette.primary_soft, fg=palette.primary,
                hover_fill=mix(palette.primary_soft, palette.primary, 0.12),
                font=fonts.small_bold, command=lambda: self._new_task(add_text),
                padx=12, pady=6, radius=10,
            ).pack(anchor="w", pady=(px(10), 0))  # fmt: skip

    def _paint_filters(self) -> None:
        palette = self.app.palette
        self._category_chip.update_style(
            text=f"{self._category.label if self._category else 'All categories'}  ▾"
        )
        if self._rarity is None:
            self._rarity_chip.update_style(text="Any rarity  ▾", dot=None, fg=palette.text)
        else:
            colour = rarity_colour(self._rarity, palette)
            self._rarity_chip.update_style(text=f"{self._rarity.label}  ▾", dot=colour, fg=colour)

    # ----- controls -----

    def _search_soon(self) -> None:
        if self._search_job is not None:
            self.app.root.after_cancel(self._search_job)
        self._search_job = self.app.root.after(220, self._search_now)

    def _search_now(self) -> None:
        self.gallery.set_left(0)
        self.refresh()

    def _clear_search(self) -> None:
        if self._search is not None:
            self._search.clear()
        self._search_now()

    def _save_filters(self) -> None:
        self.app.call(
            self.book.set_setting,
            f"{self.kind}.filters",
            {
                "category": self._category.value if self._category else None,
                "rarity": self._rarity.value if self._rarity else None,
            },
        )

    def _choose_category(self) -> None:
        menu = self.app.menu()
        options: list[Category | None] = [None, *Category]
        for category in options:
            mark = "✓  " if category is self._category else "     "
            menu.add_command(
                label=mark + (category.label if category else "All categories"),
                command=functools.partial(self._set_category, category),
            )
            if category is None:
                menu.add_separator()
        self.app.popup_below(menu, self._category_chip)

    def _set_category(self, category: Category | None) -> None:
        self._category = category
        self._save_filters()
        self._paint_filters()
        self._search_now()

    def _choose_rarity(self) -> None:
        menu = self.app.menu()
        menu.add_command(
            label=("✓  " if self._rarity is None else "     ") + "Any rarity",
            command=lambda: self._set_rarity(None),
        )
        menu.add_separator()
        self.app.rarity_items(menu, self._rarity, self._set_rarity)
        self.app.popup_below(menu, self._rarity_chip)

    def _set_rarity(self, rarity: Rarity | None) -> None:
        self._rarity = rarity
        self._save_filters()
        self._paint_filters()
        self._search_now()

    def _new_task(self, title: str = "") -> None:
        query = self._search.value().strip() if self._search is not None else ""
        NewTaskDialog(self.app, title or query, self._category)
