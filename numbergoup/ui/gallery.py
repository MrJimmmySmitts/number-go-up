"""UI galleries: task cards, boards, challenges and dialogs."""

from __future__ import annotations

import contextlib
import functools
import time
import tkinter as tk
from dataclasses import dataclass
from datetime import date
from typing import Any, TYPE_CHECKING

from numbergoup.catalogue import CHALLENGE_COUNT, guess_category
from numbergoup.domain import (
    APP_NAME,
    Category,
    EVERY_DAY,
    Rarity,
    Skill,
    Task,
    TaskState,
    WEEKDAY_NAMES,
    describe_schedule,
    short_date,
    suggest_skills,
)
from numbergoup.ui.theme import (
    Theme,
    mix,
    on_hover,
    rarity_colour,
    skill_colour,
    tint,
    with_descendants,
    wrap_to_width,
)
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.field import Field
from numbergoup.ui.widgets.hold_orb import HoldOrb
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.progress_bar import ProgressBar
from numbergoup.ui.widgets.scroll_list import ScrollList

if TYPE_CHECKING:
    from numbergoup.ui.app import App


@dataclass
class Hold:
    """A press-and-hold in progress on a task."""

    target: HoldTarget
    started: float
    duration_ms: int
    job: str | None = None


class HoldTarget:
    """Anything that can be held to complete a task: a card or a mini-window row."""

    task: Task
    state: TaskState
    orb: HoldOrb
    locked: str | None = None

    @property
    def done(self) -> bool:
        """Return whether the task has been logged today."""
        return self.state.done_today or self.orb.done


class TaskCard(HoldTarget):
    """One task tile. Press and hold it to complete the task; drag to scroll its gallery."""

    def __init__(
        self,
        app: App,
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


class Gallery(tk.Frame):
    """A row of cards that scrolls sideways: drag it, use the mouse wheel, or the arrows."""

    DRAG_THRESHOLD = 8

    def __init__(self, parent: tk.Misc, theme: Theme, *, bg: str) -> None:
        """Create an empty gallery."""
        super().__init__(parent, bg=bg)
        self._theme = theme
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, xscrollincrement=1)
        self._canvas.pack(fill="both", expand=True)
        self.inner = tk.Frame(self._canvas, bg=bg)
        self._window = self._canvas.create_window(0, 0, anchor="nw", window=self.inner)
        self._canvas.bind("<Configure>", self._on_resize)
        self.inner.bind("<Configure>", lambda _event: self._update_region())
        self._press_x: int | None = None
        self._press_left = 0.0
        self.dragging = False
        self._animation: str | None = None
        for widget in (self._canvas, self.inner):
            widget.bind("<ButtonPress-1>", self.press)
            widget.bind("<B1-Motion>", self.drag)
            widget.bind("<ButtonRelease-1>", lambda _event: self.release())

    @property
    def card_width(self) -> int:
        """Return the width each card should be."""
        return self._theme.px(176)

    def clear(self) -> None:
        """Remove every card."""
        for child in self.inner.winfo_children():
            child.destroy()

    @property
    def left(self) -> float:
        """Return how far the strip is scrolled, in pixels."""
        return float(self._canvas.canvasx(0))

    def _content_width(self) -> int:
        return max(self.inner.winfo_reqwidth(), 1)

    def _max_left(self) -> float:
        return max(self._content_width() - self._canvas.winfo_width(), 0)

    def set_left(self, pixels: float) -> None:
        """Scroll to ``pixels`` from the start."""
        clamped = max(0.0, min(pixels, self._max_left()))
        self._canvas.xview_moveto(clamped / self._content_width())

    def scroll_by(self, pixels: float) -> None:
        """Glide by ``pixels`` (negative goes back)."""
        if self._animation is not None:
            self.after_cancel(self._animation)
        start = self.left
        target = max(0.0, min(start + pixels, self._max_left()))
        began = time.monotonic()

        def step() -> None:
            progress = min((time.monotonic() - began) / 0.22, 1.0)
            self.set_left(start + (target - start) * (1 - (1 - progress) ** 3))
            self._animation = self.after(16, step) if progress < 1 else None

        step()

    def page(self, direction: int) -> None:
        """Glide about one view-width forward (``1``) or back (``-1``)."""
        self.scroll_by(direction * max(self._canvas.winfo_width() * 0.85, 120))

    def wheel(self, direction: int) -> None:
        """Scroll a little in response to the mouse wheel."""
        self.scroll_by(direction * self._theme.px(150))

    def press(self, event: tk.Event[Any]) -> None:
        """Remember where a possible drag started."""
        if self._animation is not None:
            self.after_cancel(self._animation)
            self._animation = None
        self._press_x = event.x_root
        self._press_left = self.left
        self.dragging = False

    def drag(self, event: tk.Event[Any]) -> bool:
        """Follow the pointer once it has moved far enough; return whether dragging."""
        if self._press_x is None:
            return False
        moved = event.x_root - self._press_x
        if not self.dragging and abs(moved) >= self.DRAG_THRESHOLD:
            self.dragging = True
        if self.dragging:
            self.set_left(self._press_left - moved)
        return self.dragging

    def release(self) -> bool:
        """End a press; return whether it was a drag."""
        was_dragging = self.dragging
        self._press_x = None
        self.dragging = False
        return was_dragging

    def _on_resize(self, event: tk.Event[Any]) -> None:
        self._canvas.itemconfigure(self._window, height=event.height)
        self._update_region()

    def _update_region(self) -> None:
        self._canvas.configure(scrollregion=(0, 0, self._content_width(), 1))
        self.set_left(self.left)


class GalleryBoard:
    """A titled, sideways-scrolling row of task cards: daily tasks or weekly duties."""

    DAILY = "daily"
    DUTIES = "duties"
    SEARCH_LIMIT = 60

    def __init__(self, app: App, card: tk.Frame, kind: str) -> None:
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
            filters, theme, f"Search {self.book.catalogue_size()} tasks…", bg=surface, width=1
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
        states = self.book.daily_tasks(query, self._category, self._rarity)
        done = sum(1 for state in states if state.done_today)
        if query:
            self._subtitle.configure(text=f"{len(states)} found")
        else:
            self._subtitle.configure(text=f"{done} of {len(states)} done today")
        if not states:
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
        duties = self.book.weekly_duties()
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
        for duty in duties:
            name = WEEKDAY_NAMES[duty.day.weekday()].upper()
            locked = None
            if duty.day == today:
                badge = ("TODAY", palette.primary)
            elif duty.day > today:
                badge = (name, palette.muted)
                locked = f"due {duty.day:%A}"
            elif duty.done:
                badge = (f"{name} ✓", palette.green)
                locked = f"done on {duty.day:%A}"
            else:
                badge = (f"MISSED {name}", palette.red)
                locked = f"was due {duty.day:%A}"
            self._place(
                TaskCard(
                    self.app, self.gallery.inner, duty.state, gallery=self.gallery,
                    badge=badge, done=duty.done, locked=locked,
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


class ChallengeStrip:
    """A few random tasks from the wider catalogue, offered as today's challenges."""

    def __init__(self, app: App, card: tk.Frame) -> None:
        """Build the strip inside ``card``."""
        self.app = app
        self.book = app.book
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        surface = palette.surface
        top = tk.Frame(card, bg=surface)
        top.pack(fill="x")
        tk.Label(top, text="Challenges", font=fonts.heading, bg=surface, fg=palette.text).pack(
            side="left"
        )
        self._subtitle = tk.Label(top, font=fonts.small, bg=surface, fg=palette.faint)
        self._subtitle.pack(side="left", padx=(px(8), 0), pady=(px(3), 0))
        Chip(
            top, theme, "⟳ New set", bg=surface, fill=palette.primary_soft, fg=palette.primary,
            hover_fill=mix(palette.primary_soft, palette.primary, 0.12), font=fonts.small_bold,
            command=self._reroll, padx=10, pady=4, radius=10,
        ).pack(side="right")  # fmt: skip
        self._row = tk.Frame(card, bg=surface)
        self._row.pack(fill="both", expand=True, pady=(px(8), 0))
        for column in range(CHALLENGE_COUNT):
            self._row.columnconfigure(column, weight=1, uniform="challenge")
        self._row.rowconfigure(0, weight=1)
        self.refresh()

    def refresh(self) -> None:
        """Redraw today's challenges."""
        for child in self._row.winfo_children():
            child.destroy()
        states = self.book.challenges()
        done = sum(1 for state in states if state.done_today)
        self._subtitle.configure(
            text=f"{done} of {len(states)} done  ·  new picks at midnight"
            if done
            else "today's picks  ·  new ones at midnight"
        )
        gap = self.app.theme.px(4)
        for column, state in enumerate(states):
            card = TaskCard(self.app, self._row, state)
            card.tile.grid(row=0, column=column, sticky="nsew", padx=gap, pady=gap)

    def _reroll(self) -> None:
        self.app.call(self.book.reroll_challenges)
        self.app.say("A new set of challenges has been dealt.")


class NewTaskDialog(tk.Toplevel):
    """A small window for adding your own task to the catalogue."""

    def __init__(self, app: App, title: str, category: Category | None) -> None:
        """Open the dialog, pre-filled with ``title`` and ``category`` if given."""
        super().__init__(app.root)
        self._app = app
        theme = app.theme
        palette, fonts, px = theme.palette, theme.fonts, theme.px
        self.title("New task")
        self.configure(bg=palette.surface)
        self.resizable(False, False)
        self.transient(app.root)
        self._rarity = Rarity.COMMON
        self._category = category
        self._skills: set[Skill] = set()
        self._skills_touched = False
        self._weekdays = 0

        body = tk.Frame(self, bg=palette.surface)
        body.pack(padx=px(18), pady=px(16))
        tk.Label(
            body, text="NEW TASK", font=fonts.tiny_bold, bg=palette.surface, fg=palette.faint
        ).pack(anchor="w")
        self._input = Field(body, theme, "What's the task?", bg=palette.surface, width=42)
        self._input.pack(fill="x", pady=(px(6), 0))
        if title:
            self._input.set_value(title)
        self._input.on_return(self._add)
        self._input.entry.bind("<KeyRelease>", lambda _event: self._suggest(), add="+")
        self._input.entry.bind("<Escape>", lambda _event: self.destroy())

        row = tk.Frame(body, bg=palette.surface)
        row.pack(fill="x", pady=(px(10), 0))
        picker: dict[str, Any] = {
            "bg": palette.surface, "fill": palette.field, "fg": palette.text,
            "outline": palette.border, "hover_fill": palette.hover, "font": fonts.small_bold,
            "padx": 10, "pady": 6, "radius": 10,
        }  # fmt: skip
        self._category_chip = Chip(row, theme, "", command=self._choose_category, **picker)
        self._category_chip.pack(side="left", padx=(0, px(6)))
        self._rarity_chip = Chip(row, theme, "", command=self._choose_rarity, **picker)
        self._rarity_chip.pack(side="left")

        skills_row = tk.Frame(body, bg=palette.surface)
        skills_row.pack(fill="x", pady=(px(10), 0))
        tk.Label(
            skills_row, text="Trains", font=fonts.small, bg=palette.surface, fg=palette.muted
        ).pack(side="left", padx=(0, px(6)))
        self._toggles: dict[Skill, Chip] = {}
        for skill in Skill:
            chip = Chip(
                skills_row, theme, skill.short, bg=palette.surface, fill=palette.surface,
                fg=palette.faint, font=fonts.tiny_bold,
                command=functools.partial(self._toggle, skill), padx=6, pady=4,
            )  # fmt: skip
            chip.pack(side="left", padx=(0, px(3)))
            self._toggles[skill] = chip

        days_row = tk.Frame(body, bg=palette.surface)
        days_row.pack(fill="x", pady=(px(10), 0))
        tk.Label(
            days_row, text="Repeats", font=fonts.small, bg=palette.surface, fg=palette.muted
        ).pack(side="left", padx=(0, px(6)))
        self._day_chips: dict[int, Chip] = {}
        for index, name in enumerate(WEEKDAY_NAMES):
            chip = Chip(
                days_row, theme, name, bg=palette.surface, fill=palette.surface,
                fg=palette.faint, font=fonts.tiny_bold,
                command=functools.partial(self._toggle_day, 1 << index), padx=6, pady=4,
            )  # fmt: skip
            chip.pack(side="left", padx=(0, px(3)))
            self._day_chips[1 << index] = chip
        self._every_day_chip = Chip(
            days_row, theme, "Every day", bg=palette.surface, fill=palette.surface,
            fg=palette.faint, font=fonts.tiny_bold, command=self._toggle_every_day,
            padx=6, pady=4,
        )  # fmt: skip
        self._every_day_chip.pack(side="left", padx=(px(6), 0))
        self._schedule_note = tk.Label(
            body, font=fonts.small, bg=palette.surface, fg=palette.faint, anchor="w"
        )
        self._schedule_note.pack(fill="x", pady=(px(4), 0))

        buttons = tk.Frame(body, bg=palette.surface)
        buttons.pack(fill="x", pady=(px(14), 0))
        Chip(
            buttons, theme, "Add task", bg=palette.surface, fill=palette.primary,
            fg=palette.on_primary, hover_fill=palette.primary_hover, font=fonts.body_bold,
            command=self._add, padx=16, pady=6, radius=10,
        ).pack(side="right")  # fmt: skip
        Chip(
            buttons, theme, "Cancel", command=self.destroy, **picker
        ).pack(side="right", padx=(0, px(6)))  # fmt: skip
        self._suggest()
        self.update_idletasks()
        x = app.root.winfo_rootx() + (app.root.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.root.winfo_rooty() + (app.root.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()
        self._input.focus_set()

    def _current_category(self) -> Category:
        return self._category or guess_category(self._input.value())

    def _suggest(self) -> None:
        if not self._skills_touched:
            self._skills = set(suggest_skills(self._input.value()))
        self._paint()

    def _paint(self) -> None:
        palette = self._app.palette
        colour = rarity_colour(self._rarity, palette)
        self._rarity_chip.update_style(text=f"{self._rarity.label}  ▾", dot=colour, fg=colour)
        self._category_chip.update_style(text=f"{self._current_category().label}  ▾")
        for skill, chip in self._toggles.items():
            tone = skill_colour(skill, palette)
            chosen = skill in self._skills
            chip.update_style(
                fill=tint(tone, palette) if chosen else palette.surface,
                fg=tone if chosen else palette.faint,
                outline=tone if chosen else palette.border,
                hover_fill=None if chosen else palette.hover,
            )
        chips = [*self._day_chips.items(), (EVERY_DAY, self._every_day_chip)]
        for bits, chip in chips:
            if bits == EVERY_DAY:
                chosen = self._weekdays == EVERY_DAY
            else:
                chosen = bool(self._weekdays & bits) and self._weekdays != EVERY_DAY
            chip.update_style(
                fill=palette.primary_soft if chosen else palette.surface,
                fg=palette.primary if chosen else palette.faint,
                outline=palette.primary if chosen else palette.border,
                hover_fill=None if chosen else palette.hover,
            )
        if self._weekdays == 0:
            note = "Not scheduled: it shows in Daily tasks."
        elif self._weekdays == EVERY_DAY:
            note = "Every day: always shown first in Daily tasks."
        else:
            note = f"Weekly duty on {describe_schedule(self._weekdays)}."
        self._schedule_note.configure(text=note)

    def _toggle_day(self, bit: int) -> None:
        if self._weekdays == EVERY_DAY:
            self._weekdays = 0
        self._weekdays ^= bit
        self._paint()

    def _toggle_every_day(self) -> None:
        self._weekdays = 0 if self._weekdays == EVERY_DAY else EVERY_DAY
        self._paint()

    def _toggle(self, skill: Skill) -> None:
        self._skills_touched = True
        self._skills ^= {skill}
        self._paint()

    def _choose_category(self) -> None:
        menu = self._app.menu()
        current = self._current_category()
        for category in Category:
            menu.add_command(
                label=("✓  " if category is current else "     ") + category.label,
                command=functools.partial(self._set_category, category),
            )
        self._app.popup_below(menu, self._category_chip)

    def _set_category(self, category: Category) -> None:
        self._category = category
        self._paint()

    def _choose_rarity(self) -> None:
        menu = self._app.menu()
        self._app.rarity_items(menu, self._rarity, self._set_rarity)
        self._app.popup_below(menu, self._rarity_chip)

    def _set_rarity(self, rarity: Rarity | None) -> None:
        if rarity is not None:
            self._rarity = rarity
            self._paint()

    def _add(self) -> None:
        task = self._app.call(
            self._app.book.add_task,
            self._input.value(),
            self._rarity,
            self._skills,
            self._current_category(),
            self._weekdays,
        )
        if task is not None:
            self._app.say(f"Added “{task.title}” to {task.category.label}.")
            self.destroy()


class RecordsWindow(tk.Toplevel):
    """Personal bests, streaks and tallies."""

    def __init__(self, app: App) -> None:
        """Open the window."""
        super().__init__(app.root)
        self._app = app
        px = app.theme.px
        self.title(f"{APP_NAME} · Records")
        self.geometry(f"{px(560)}x{px(680)}")
        self.minsize(px(460), px(420))
        self.protocol("WM_DELETE_WINDOW", app.close_records)
        self._build()

    def rebuild(self) -> None:
        """Redraw after a theme change."""
        self._build()

    def _build(self) -> None:
        for child in self.winfo_children():
            child.destroy()
        palette, px = self._app.palette, self._app.theme.px
        self.configure(bg=palette.bg)
        card = Panel(
            self, self._app.theme, bg=palette.bg, fill=palette.surface, outline=palette.border,
            radius=16, padx=18, pady=16, shadow=True,
        )  # fmt: skip
        card.pack(fill="both", expand=True, padx=px(14), pady=px(14))
        self._list = ScrollList(card.inner, palette.surface)
        self._list.pack(fill="both", expand=True)
        self.refresh()

    def refresh(self) -> None:
        """Redraw from the current data."""
        palette, fonts, px = self._app.palette, self._app.fonts, self._app.theme.px
        surface = palette.surface
        listing = self._list
        listing.clear()
        records = self._app.book.records()
        today = self._app.book.today()

        def when(day: date | None) -> str:
            return "—" if day is None else ("today" if day == today else short_date(day))

        tk.Label(
            listing.inner, text="Records", font=fonts.heading, bg=surface, fg=palette.text,
            anchor="w",
        ).pack(fill="x", padx=px(4), pady=(0, px(10)))  # fmt: skip
        ongoing = records.longest_streak and records.current_streak == records.longest_streak
        cards = [
            ("CURRENT STREAK", str(records.current_streak), "days", f"best {records.longest_streak}"),
            ("LONGEST STREAK", str(records.longest_streak), "days",
             "still going" if ongoing else f"ended {when(records.longest_streak_end)}"),
            ("BEST DAY", f"{records.best_day_xp:,}", "XP", when(records.best_day_xp_date)),
            ("BUSIEST DAY", str(records.best_day_tasks), "tasks", when(records.best_day_tasks_date)),
            ("JOURNAL BEST", str(records.best_journal), "bullets", when(records.best_journal_date)),
            ("TASKS LOGGED", f"{records.total_logged:,}", "all time",
             f"{records.by_rarity[Rarity.LEGENDARY]} legendary"),
        ]  # fmt: skip
        grid = tk.Frame(listing.inner, bg=surface)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="record")
        grid.columnconfigure(1, weight=1, uniform="record")
        for index, (label, value, unit, detail) in enumerate(cards):
            card = Panel(
                grid, self._app.theme, bg=surface, fill=palette.field, outline=palette.border,
                radius=14, padx=14, pady=10, fit="y",
            )  # fmt: skip
            card.grid(
                row=index // 2, column=index % 2, sticky="ew",
                padx=(0, px(6)) if index % 2 == 0 else (px(6), 0), pady=(0, px(10)),
            )  # fmt: skip
            tk.Label(
                card.inner, text=label, font=fonts.tiny_bold, bg=palette.field, fg=palette.faint
            ).pack(anchor="w")
            line = tk.Frame(card.inner, bg=palette.field)
            line.pack(anchor="w")
            tk.Label(line, text=value, font=fonts.title, bg=palette.field, fg=palette.text).pack(
                side="left"
            )
            tk.Label(
                line, text=" " + unit, font=fonts.small, bg=palette.field, fg=palette.muted
            ).pack(side="left", anchor="s", pady=(0, px(6)))
            tk.Label(
                card.inner, text=detail, font=fonts.small, bg=palette.field, fg=palette.muted
            ).pack(anchor="w")

        self._heading("TOP STREAKS")
        if not records.top_streaks:
            self._note("Log a task two days running to start a streak.")
        for task, best, current in records.top_streaks:
            row = tk.Frame(listing.inner, bg=surface)
            row.pack(fill="x", padx=px(4), pady=px(3))
            tone = rarity_colour(task.rarity, palette)
            tk.Label(
                row, text=task.title, font=fonts.body_bold, bg=surface,
                fg=palette.text if task.rarity is Rarity.COMMON else tone, anchor="w",
            ).pack(side="left")  # fmt: skip
            tk.Label(
                row, text=f"best {best}", font=fonts.small_bold, bg=surface, fg=palette.text
            ).pack(side="right")
            if current:
                tk.Label(
                    row, text=f"▲ now {current}   ", font=fonts.small, bg=surface,
                    fg=palette.amber,
                ).pack(side="right")  # fmt: skip

        self._heading("LOOT TALLY")
        most = max(records.by_rarity.values()) or 1
        for rarity in reversed(Rarity):
            self._bar_row(
                rarity.label, records.by_rarity[rarity], most, rarity_colour(rarity, palette)
            )
        self._heading("FAVOURITE CATEGORIES")
        ranked = sorted(records.by_category.items(), key=lambda item: -item[1])[:6]
        if not ranked:
            self._note("Log some tasks to see where your time goes.")
        for category, count in ranked:
            self._bar_row(category.label, count, ranked[0][1], palette.primary)

    def _heading(self, text: str) -> None:
        px = self._app.theme.px
        tk.Label(
            self._list.inner, text=text, font=self._app.fonts.tiny_bold,
            bg=self._app.palette.surface, fg=self._app.palette.faint, anchor="w",
        ).pack(fill="x", padx=px(4), pady=(px(14), px(6)))  # fmt: skip

    def _note(self, text: str) -> None:
        tk.Label(
            self._list.inner, text=text, font=self._app.fonts.small,
            bg=self._app.palette.surface, fg=self._app.palette.faint, anchor="w",
        ).pack(fill="x", padx=self._app.theme.px(4))  # fmt: skip

    def _bar_row(self, label: str, count: int, most: int, colour: str) -> None:
        palette, fonts, px = self._app.palette, self._app.fonts, self._app.theme.px
        surface = palette.surface
        row = tk.Frame(self._list.inner, bg=surface)
        row.pack(fill="x", padx=px(4), pady=px(3))
        tk.Label(
            row, text=label, font=fonts.small_bold, bg=surface, fg=colour, width=20, anchor="w"
        ).pack(side="left")
        bar = ProgressBar(row, self._app.theme, bg=surface, width=220, height=8, colour=colour)
        bar.pack(side="left", padx=(px(6), px(10)))
        bar.set(count / (most or 1))
        tk.Label(row, text=str(count), font=fonts.small_bold, bg=surface, fg=palette.text).pack(
            side="left"
        )
