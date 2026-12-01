"""UI: the main application window."""

from __future__ import annotations

import contextlib
import functools
import re
import sqlite3
import time
import tkinter as tk
from collections.abc import Callable
from datetime import date
from tkinter import messagebox, simpledialog
from typing import TypeVar, Any

from numbergoup.domain.categories import Category
from numbergoup.domain.constants import APP_NAME
from numbergoup.domain.errors import UserError
from numbergoup.domain.progress import Outcome, character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import EVERY_DAY, WEEKDAY_NAMES
from numbergoup.domain.skills import Skill
from numbergoup.domain.tasks import Task, TaskState
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_JOURNAL_XP, TOPIC_NOTES, TOPIC_TASKS
from numbergoup.sound import MAX_VOLUME, VOLUME_STEP, SoundPlayer
from numbergoup.ui.character import CharacterStrip
from numbergoup.ui.editors.journal_panel import JournalPanel
from numbergoup.ui.editors.notes_panel import NotesPanel
from numbergoup.ui.gallery.board import GalleryBoard
from numbergoup.ui.gallery.challenges import ChallengeStrip
from numbergoup.ui.hold import Hold, HoldTarget
from numbergoup.ui.records import RecordsWindow
from numbergoup.ui.gallery.scroller import Gallery
from numbergoup.ui.mini import MiniWindow
from numbergoup.ui import tk_safety
from numbergoup.ui.theme import (
    DARK,
    Fonts,
    LIGHT,
    Palette,
    Theme,
    mix,
    rarity_colour,
    screen_work_area,
    skill_colour,
    tint,
)
from numbergoup.ui.widgets.chip import Chip
from numbergoup.ui.widgets.panel import Panel
from numbergoup.ui.widgets.scroll_list import ScrollList
from numbergoup.ui.widgets.slider import Slider


T = TypeVar("T")


class App:
    """The full window: tasks and challenges on the left, journal and notes on the right."""

    def __init__(self, root: tk.Tk, book: Book) -> None:
        """Build the window around ``book``."""
        tk_safety.install()  # widgets cancel their pending after() jobs when destroyed
        self.root = root
        self.book = book
        palette = DARK if book.setting("theme", "light") == "dark" else LIGHT
        self.theme = Theme(root, palette)
        self.sounds = SoundPlayer(
            book.data_folder / "sounds",
            bool(book.setting("sound", True)),
            book.setting("sound.volume", MAX_VOLUME),
        )
        self._known_today = book.today()
        self._journal_tier_seen = book.journal.state().tier
        self._hold: Hold | None = None
        self._mini: MiniWindow | None = None
        self._records: RecordsWindow | None = None
        self._status_job: str | None = None
        self._toast: tk.Misc | None = None
        self.journal: JournalPanel | None = None
        self.notes: NotesPanel | None = None
        self.strip: CharacterStrip | None = None
        self.boards: list[GalleryBoard | ChallengeStrip] = []

        root.title(APP_NAME)
        self._size_window()
        root.protocol("WM_DELETE_WINDOW", self._quit)
        root.bind_all("<MouseWheel>", self._on_wheel)
        root.bind_all("<Button-4>", self._on_wheel)
        root.bind_all("<Button-5>", self._on_wheel)
        root.bind_all("<Shift-MouseWheel>", self._on_wheel)
        root.bind("<Control-m>", lambda _event: self.open_mini())
        root.bind("<Control-s>", self._save_note_shortcut)

        book.subscribe(self._on_change)
        self._build(book.today())
        notices = [book.notice] if book.notice else []
        with contextlib.suppress(OSError, sqlite3.Error):
            book.back_up()
        if notices:
            self.say(" ".join(notices), seconds=20)
        root.after(30_000, self._tick)

    @property
    def palette(self) -> Palette:
        """Return the current colours."""
        return self.theme.palette

    @property
    def fonts(self) -> Fonts:
        """Return the fonts."""
        return self.theme.fonts

    def _save_note_shortcut(self, _event: tk.Event[Any]) -> None:
        if self.notes is not None:
            self.notes.save()

    def _size_window(self) -> None:
        """Open at 1440x900, or 95% of the screen if that's smaller."""
        px = self.theme.px
        left, top, right, bottom = screen_work_area(self.root)
        available_width, available_height = right - left, bottom - top
        self.root.minsize(min(px(1100), available_width), min(px(680), available_height))
        saved = self.book.setting("window", None)
        if isinstance(saved, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", saved):
            width, height = (int(part) for part in saved.split("x"))
        else:
            width, height = px(1440), px(900)
        width = min(width, int(available_width * 0.95))
        height = min(height, int(available_height * 0.95))
        x = left + (available_width - width) // 2
        y = top + max((available_height - height) // 3, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    # ----- building -----

    def _build(self, day: date) -> None:
        for child in self.root.winfo_children():
            if not isinstance(child, tk.Toplevel):
                child.destroy()
        palette, px = self.palette, self.theme.px
        self.root.configure(bg=palette.bg)
        self._build_header()
        self.strip = CharacterStrip(self, self.root)
        self._status = tk.Label(
            self.root, text="", anchor="w", font=self.fonts.small, bg=palette.bg, fg=palette.muted
        )
        self._status.pack(side="bottom", fill="x", padx=px(28), pady=(px(4), px(10)))

        body = tk.Frame(self.root, bg=palette.bg)
        body.pack(fill="both", expand=True, padx=px(24))
        body.columnconfigure(0, weight=1, uniform="column")
        body.columnconfigure(1, weight=1, uniform="column")
        body.rowconfigure(0, weight=1)
        left = tk.Frame(body, bg=palette.bg)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(9)))
        right = tk.Frame(body, bg=palette.bg)
        right.grid(row=0, column=1, sticky="nsew", padx=(px(9), 0))
        left.columnconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        cards: dict[str, tk.Frame] = {}
        layout = (
            (left, (("daily", 5), ("duties", 4), ("challenges", 4))),
            (right, (("journal", 1), ("notes", 1))),
        )
        for column, sections in layout:
            for row, (name, weight) in enumerate(sections):
                column.rowconfigure(
                    row, weight=weight, uniform="section" if column is right else ""
                )
                card = Panel(
                    column, self.theme, bg=palette.bg, fill=palette.surface,
                    outline=palette.border, radius=18, padx=18, pady=12, shadow=True,
                )  # fmt: skip
                card.grid(
                    row=row, column=0, sticky="nsew",
                    pady=(0 if row == 0 else px(7), 0 if row == len(sections) - 1 else px(7)),
                )  # fmt: skip
                cards[name] = card.inner
        self.boards = [
            GalleryBoard(self, cards["daily"], GalleryBoard.DAILY),
            GalleryBoard(self, cards["duties"], GalleryBoard.DUTIES),
            ChallengeStrip(self, cards["challenges"]),
        ]
        self.journal = JournalPanel(self, cards["journal"], day)
        self.notes = NotesPanel(self, cards["notes"])

    def _build_header(self) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        header = tk.Frame(self.root, bg=palette.bg)
        header.pack(fill="x", padx=px(24), pady=(px(14), px(10)))
        tk.Label(header, text=APP_NAME, font=fonts.title, bg=palette.bg, fg=palette.text).pack(
            side="left"
        )
        self._today_label = tk.Label(header, font=fonts.small, bg=palette.bg, fg=palette.muted)
        self._today_label.pack(side="left", padx=(px(14), 0), pady=(px(8), 0))
        actions = tk.Frame(header, bg=palette.bg)
        actions.pack(side="right")
        ghost: dict[str, Any] = {
            "bg": palette.bg, "fill": palette.bg, "fg": palette.muted, "outline": palette.border,
            "hover_fill": palette.surface, "font": fonts.small_bold, "padx": 12, "pady": 7,
            "radius": 10,
        }  # fmt: skip
        Chip(actions, self.theme, "◆  Records", command=self.open_records, **ghost).pack(
            side="left", padx=(0, px(8))
        )
        self._sound_chip = Chip(actions, self.theme, "", command=self._toggle_sound, **ghost)
        self._sound_chip.pack(side="left", padx=(0, px(4)))
        self._volume = Slider(
            actions, self.theme, bg=palette.bg, value=self.sounds.volume, step=VOLUME_STEP,
            width=84, on_release=self._set_volume,
        )  # fmt: skip
        self._volume.pack(side="left", padx=(0, px(12)))
        self._paint_sound()
        dark = palette is DARK
        Chip(
            actions, self.theme, "☀  Light mode" if dark else "☾  Dark mode",
            command=self._toggle_theme, **ghost,
        ).pack(side="left", padx=(0, px(8)))  # fmt: skip
        Chip(
            actions, self.theme, "Mini view", bg=palette.bg, fill=palette.primary,
            fg=palette.on_primary, hover_fill=palette.primary_hover, font=fonts.small_bold,
            command=self.open_mini, padx=14, pady=7, radius=10,
        ).pack(side="left")  # fmt: skip
        self._render_summary()

    # ----- refreshing -----

    def _on_change(self, topic: str) -> None:
        if topic == TOPIC_TASKS:
            self.refresh_tasks()
        elif topic == TOPIC_JOURNAL_XP:
            self._journal_changed()
        elif topic == TOPIC_NOTES and self.notes is not None:
            self.notes.refresh_list()

    def refresh_tasks(self, *, animate: bool = True) -> None:
        """Redraw everything that depends on logged tasks."""
        if self.strip is not None:
            self.strip.update(animate=animate)
        self._render_summary()
        for board in self.boards:
            board.refresh()
        if self._mini is not None:
            self._mini.refresh()
        if self._records is not None:
            self._records.refresh()

    def _render_summary(self) -> None:
        count, xp = self.book.tasks.today_summary()
        self._today_label.configure(
            text=f"{count} done today  ·  +{xp:,} XP" if count or xp else "Nothing done yet today"
        )

    def _journal_changed(self) -> None:
        """Light refresh after bullets change; reward the journal reaching a rarer tier."""
        if self.strip is not None:
            self.strip.update(animate=True)
        self._render_summary()
        if self.journal is not None:
            self.journal.update_count()
        if self._mini is not None:
            self._mini.refresh()
        if self._records is not None:
            self._records.refresh()
        latest = self.book.journal.last_outcome
        if latest is None:
            return
        state, outcome = latest
        if state.day != self.book.today():
            return
        seen = self._journal_tier_seen
        self._journal_tier_seen = state.tier
        if state.tier is not None and (seen is None or state.tier.rank > seen.rank):
            anchor = self.journal.tier_chip if self.journal is not None else None
            top, x, y = self._float_origin(anchor)
            self._reward(outcome, top, x, y)
            self.say(f"Journal reached {state.tier.label} today.")

    # ----- press and hold to complete -----

    def begin_hold(self, target: HoldTarget) -> None:
        """Start charging a task; it completes if held until the ring is full."""
        if self._hold is not None:
            return
        if target.locked:
            self.say(f"{target.task.title} is {target.locked}.")
            return
        if target.done:
            self.say("Already done today. Right-click it to undo.")
            return
        rarity = target.task.rarity
        self._hold = Hold(target, time.monotonic(), rarity.hold_ms)
        self.sounds.play(f"charge_{rarity.value}")
        self._hold_tick()

    def end_hold(self, target: HoldTarget, *, quiet: bool = False) -> None:
        """Cancel the charge if the task was let go of too soon."""
        if self.cancel_hold(target) and not quiet:
            self.say("Keep holding until the ring fills to complete it.", seconds=3)

    def cancel_hold(self, target: HoldTarget) -> bool:
        """Stop charging ``target`` (for example when the press turns into a drag).

        Returns whether a charge was cancelled.
        """
        hold = self._hold
        if hold is None or hold.target is not target:
            return False
        self._hold = None
        if hold.job is not None:
            self.root.after_cancel(hold.job)
        self.sounds.stop()
        with contextlib.suppress(tk.TclError):
            target.orb.reset()
        return True

    def _hold_tick(self) -> None:
        hold = self._hold
        if hold is None:
            return
        orb = hold.target.orb
        if not orb.winfo_exists():
            self._hold = None
            self.sounds.stop()
            return
        progress = (time.monotonic() - hold.started) * 1000 / hold.duration_ms
        orb.set_progress(progress)
        if progress >= 1:
            self._hold = None
            orb.set_done()
            self._complete(hold.target)
        else:
            hold.job = self.root.after(12, self._hold_tick)

    def _complete(self, target: HoldTarget) -> None:
        top, x, y = self._float_origin(target.orb)
        outcome = self.call(self.book.tasks.log, target.task.id)
        if outcome is None:
            self.refresh_tasks()
            return
        self._reward(outcome, top, x, y)

    def _float_origin(self, widget: tk.Misc | None) -> tuple[tk.Misc, int, int]:
        px = self.theme.px
        if widget is not None and widget.winfo_exists():
            top = widget.winfo_toplevel()
            return (
                top,
                widget.winfo_rootx() - top.winfo_rootx() + widget.winfo_width() + px(6),
                widget.winfo_rooty() - top.winfo_rooty() - px(2),
            )
        return self.root, self.root.winfo_width() // 3, px(200)

    def _reward(self, outcome: Outcome, top: tk.Misc, x: int, y: int) -> None:
        self.sounds.play("level_up" if outcome.celebrated else "complete")
        self._float_awards(top, x, y, outcome)
        if outcome.celebrated:
            self.root.after(250, lambda: self._celebrate(top, outcome))

    def _float_awards(self, top: tk.Misc, x: int, y: int, outcome: Outcome) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        holder = tk.Frame(top, bg=palette.surface)
        for skill, amount in outcome.awards.items():
            Chip(
                holder, self.theme, f"+{amount} {skill.short}", bg=palette.surface,
                fill=skill_colour(skill, palette), fg="#FFFFFF", font=fonts.small_bold,
                padx=8, pady=3,
            ).pack(side="left", padx=(0, px(4)))  # fmt: skip
        if outcome.bonus_percent:
            Chip(
                holder, self.theme, f"streak +{outcome.bonus_percent}%", bg=palette.surface,
                fill=tint(palette.amber, palette), fg=palette.amber, font=fonts.small_bold,
                padx=8, pady=3,
            ).pack(side="left")  # fmt: skip
        holder.update_idletasks()
        x = min(x, max(top.winfo_width() - holder.winfo_reqwidth() - px(8), 0))
        holder.place(x=x, y=y)
        started, duration, rise = time.monotonic(), 0.8, px(36)

        def step() -> None:
            if not holder.winfo_exists():
                return
            progress = (time.monotonic() - started) / duration
            if progress >= 1:
                holder.destroy()
                return
            holder.place_configure(y=int(y - rise * (1 - (1 - progress) ** 3)))
            holder.after(16, step)

        step()

    def _celebrate(self, top: tk.Misc, outcome: Outcome) -> None:
        palette, fonts, px = self.palette, self.fonts, self.theme.px
        headings, lines = [], []
        if outcome.character_level_up:
            level = outcome.character_level_up
            lines.append(f"You are now level {level}  ·  {character_title(level)}")
        lines += [
            f"{skill.label} reached level {level}" for skill, level in outcome.skill_level_ups
        ]
        if lines:
            headings.append("LEVEL UP")
        if outcome.new_records:
            headings.append("NEW RECORD")
            lines += outcome.new_records
        fill = palette.primary
        if outcome.rarity in (Rarity.EPIC, Rarity.LEGENDARY) and outcome.task is not None:
            fill = rarity_colour(outcome.rarity, palette)
            headings.insert(0, outcome.rarity.label.upper())
            lines.insert(0, outcome.task.title)
        if not lines or not top.winfo_exists():
            return
        if self._toast is not None and self._toast.winfo_exists():
            self._toast.destroy()
        toast = Panel(
            top, self.theme, bg=palette.bg, fill=fill, radius=16,
            padx=26, pady=12, shadow=True, fit="xy",
        )  # fmt: skip
        tk.Label(
            toast.inner, text="  ·  ".join(headings), font=fonts.tiny_bold, bg=fill,
            fg=mix(fill, "#FFFFFF", 0.75),
        ).pack()  # fmt: skip
        for line in lines:
            tk.Label(toast.inner, text=line, font=fonts.body_bold, bg=fill, fg="#FFFFFF").pack()
        toast.place(relx=0.5, y=px(14), anchor="n")
        toast.tk.call("raise", str(toast))
        toast.after(3200, toast.destroy)
        self._toast = toast

    def undo_task(self, task_id: int) -> None:
        """Take back today's completion of a task (and its XP); it returns to its list."""
        if self.call(self.book.tasks.undo_log, task_id) is not None:
            self.sounds.play("undo")
            self.say("Undone; its XP was taken back.")

    # ----- menus -----

    def menu(self) -> tk.Menu:
        """Return an empty pop-up menu in the current theme."""
        palette = self.palette
        return tk.Menu(
            self.root,
            tearoff=False,
            font=self.fonts.body,
            bg=palette.surface,
            fg=palette.text,
            activebackground=palette.primary,
            activeforeground=palette.on_primary,
            selectcolor=palette.primary,
            bd=0,
        )

    def popup(self, menu: tk.Menu, x: int, y: int) -> None:
        """Show ``menu`` at the screen point ``(x, y)``."""
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def popup_below(self, menu: tk.Menu, widget: tk.Misc) -> None:
        """Show ``menu`` just under ``widget``."""
        self.popup(menu, widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height())

    def rarity_items(
        self, menu: tk.Menu, current: Rarity | None, choose: Callable[[Rarity], object]
    ) -> None:
        """Add one coloured entry per rarity to ``menu``."""
        for rarity in Rarity:
            mark = "✓  " if rarity is current else "     "
            menu.add_command(
                label=f"{mark}{rarity.label}  (+{rarity.xp} XP)",
                foreground=rarity_colour(rarity, self.palette),
                command=functools.partial(choose, rarity),
            )

    def task_menu(self, event: tk.Event[Any], state: TaskState) -> None:
        """Right-click menu for a task card."""
        task = state.task
        menu = self.menu()
        if state.done_today:
            menu.add_command(
                label="Undo today's completion", command=lambda: self.undo_task(task.id)
            )
            menu.add_separator()
        menu.add_command(
            label="Unpin from Daily tasks" if task.starred else "Pin to Daily tasks",
            command=lambda: self._toggle_pin(task),
        )
        rarity_menu = self.menu()
        self.rarity_items(
            rarity_menu, task.rarity,
            lambda chosen: self.call(self.book.tasks.set_rarity, task.id, chosen),
        )  # fmt: skip
        menu.add_cascade(label="Schedule", menu=self._schedule_menu(task))
        menu.add_cascade(label="Rarity", menu=rarity_menu)
        category_menu = self.menu()
        for category in Category:
            mark = "✓  " if category is task.category else "     "
            category_menu.add_command(
                label=mark + category.label,
                command=functools.partial(
                    self.call, self.book.tasks.set_category, task.id, category
                ),
            )
        menu.add_cascade(label="Category", menu=category_menu)
        skills_menu = self.menu()
        variables = []
        for skill in Skill:
            variable = tk.BooleanVar(master=self.root, value=skill in task.skills)
            variables.append(variable)
            skills_menu.add_checkbutton(
                label=f"{skill.short}   {skill.label}",
                variable=variable,
                command=functools.partial(
                    self.call, self.book.tasks.set_skills, task.id, set(task.skills) ^ {skill}
                ),
            )
        skills_menu.variables = variables  # type: ignore[attr-defined]
        menu.add_cascade(label="Skills", menu=skills_menu)
        menu.add_command(label="Rename…", command=lambda: self._rename_task(task))
        menu.add_separator()
        menu.add_command(label="Delete from catalogue", command=lambda: self._delete_task(task))
        self.popup(menu, event.x_root, event.y_root)

    def _schedule_menu(self, task: Task) -> tk.Menu:
        """Return a submenu for choosing the weekdays a task is due."""
        menu = self.menu()
        variables = []
        for index, name in enumerate(WEEKDAY_NAMES):
            bit = 1 << index
            variable = tk.BooleanVar(master=self.root, value=bool(task.weekdays & bit))
            variables.append(variable)
            menu.add_checkbutton(
                label=f"{name}  (weekly duty)",
                variable=variable,
                command=functools.partial(
                    self.call, self.book.tasks.set_schedule, task.id, task.weekdays ^ bit
                ),
            )
        menu.variables = variables  # type: ignore[attr-defined]
        menu.add_separator()
        menu.add_command(
            label=("✓  " if task.is_every_day else "     ") + "Every day",
            command=functools.partial(self.call, self.book.tasks.set_schedule, task.id, EVERY_DAY),
        )
        menu.add_command(
            label=("✓  " if not task.weekdays else "     ") + "No schedule",
            command=functools.partial(self.call, self.book.tasks.set_schedule, task.id, 0),
        )
        return menu

    # ----- actions -----

    def call(self, operation: Callable[..., T], *args: Any) -> T | None:
        """Run a data operation, reporting problems in the status bar.

        Returns:
            The operation's result, or ``None`` if it failed. Operations that
            return nothing give back ``True`` on success.
        """
        try:
            result = operation(*args)
        except UserError as error:
            self.say(str(error), error=True)
            self.root.bell()
            return None
        except (OSError, sqlite3.Error) as error:
            self.say(f"Couldn't save: {error}", error=True, seconds=20)
            return None
        return True if result is None else result  # type: ignore[return-value]

    def _toggle_pin(self, task: Task) -> None:
        self.call(self.book.tasks.set_starred, task.id, not task.starred)
        self.say(
            f"Unpinned “{task.title}”." if task.starred
            else f"Pinned “{task.title}” to Daily tasks."
        )  # fmt: skip

    def _rename_task(self, task: Task) -> None:
        title = simpledialog.askstring(
            "Rename task", "Task:", initialvalue=task.title, parent=self.root
        )
        if title is not None:
            self.call(self.book.tasks.rename, task.id, title)

    def _delete_task(self, task: Task) -> None:
        if messagebox.askyesno(
            "Delete task",
            f"Remove “{task.title}” from the catalogue?\n\nXP you've already earned from it is kept.",
            parent=self.root,
        ):
            self.call(self.book.tasks.delete, task.id)

    def _toggle_sound(self) -> None:
        on = self.sounds.enabled and self.sounds.volume > 0
        self.sounds.enabled = not on
        self.call(self.book.set_setting, "sound", self.sounds.enabled)
        if self.sounds.enabled and self.sounds.volume == 0:
            self.sounds.volume = MAX_VOLUME // 2
            self.call(self.book.set_setting, "sound.volume", self.sounds.volume)
            self._volume.set(self.sounds.volume)
        self._paint_sound()
        if self.sounds.enabled:
            self.sounds.play("complete")

    def _set_volume(self, volume: int) -> None:
        """Store the slider's volume; moving it also switches sound back on."""
        self.sounds.volume = volume
        self.call(self.book.set_setting, "sound.volume", self.sounds.volume)
        if volume > 0 and not self.sounds.enabled:
            self.sounds.enabled = True
            self.call(self.book.set_setting, "sound", True)
        self._paint_sound()
        self.say(f"Volume {self.sounds.volume}%")
        self.sounds.play("complete")

    def _paint_sound(self) -> None:
        on = self.sounds.enabled and self.sounds.volume > 0
        self._sound_chip.update_style(
            text="♪  Sound on" if on else "♪  Sound off",
            fg=self.palette.primary if on else self.palette.faint,
        )
        self._volume.set_muted(not on)

    def _save_pending(self) -> None:
        if self.journal is not None:
            self.journal.flush()
        if self.notes is not None:
            self.notes.save_if_needed()

    def _toggle_theme(self) -> None:
        day = self.journal.day if self.journal else self.book.today()
        self._save_pending()
        palette = LIGHT if self.palette is DARK else DARK
        self.theme = Theme(self.root, palette, self.fonts)
        self.call(self.book.set_setting, "theme", palette.name)
        self._build(day)
        if self._mini is not None:
            self._mini.rebuild()
        if self._records is not None:
            self._records.rebuild()

    def say(self, message: str, *, error: bool = False, seconds: int = 6) -> None:
        """Show ``message`` in the status bar for a few seconds."""
        self._status.configure(text=message, fg=self.palette.red if error else self.palette.muted)
        if self._status_job is not None:
            self.root.after_cancel(self._status_job)
        self._status_job = self.root.after(seconds * 1000, lambda: self._status.configure(text=""))
        if self._mini is not None:
            self._mini.say(message, error=error)

    def _on_wheel(self, event: tk.Event[Any]) -> None:
        try:
            target: tk.Misc | None = self.root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            return
        while target is not None and not isinstance(target, (ScrollList, Gallery)):
            target = target.master
        upward = event.num == 4 or getattr(event, "delta", 0) > 0
        if isinstance(target, ScrollList):
            target.scroll(-1 if upward else 1)
        elif isinstance(target, Gallery):
            target.wheel(-1 if upward else 1)

    def _tick(self) -> None:
        """Roll everything over at midnight."""
        today = self.book.today()
        if today != self._known_today:
            if self.journal is not None and self.journal.day == self._known_today:
                self.journal.show_day(today)
            self._known_today = today
            self._journal_tier_seen = self.book.journal.state().tier
            with contextlib.suppress(OSError, sqlite3.Error):
                self.book.back_up()
            self.refresh_tasks(animate=False)
        self.root.after(30_000, self._tick)

    # ----- other windows -----

    def open_records(self) -> None:
        """Show the Records window."""
        if self._records is None:
            self._records = RecordsWindow(self)
        self._records.deiconify()
        self._records.lift()

    def close_records(self) -> None:
        """Close the Records window."""
        if self._records is not None:
            self._records.destroy()
            self._records = None

    def open_mini(self) -> None:
        """Swap the full window for the small always-on-top one."""
        self._save_pending()
        if self._mini is None:
            self._mini = MiniWindow(self)
        self.root.withdraw()
        self._mini.deiconify()
        self._mini.lift()

    def close_mini(self) -> None:
        """Close the small window and bring back the full one."""
        if self._mini is not None:
            self.call(self.book.set_setting, "mini.size", self._mini.size_text())
            self._mini.destroy()
            self._mini = None
        self.root.deiconify()
        self.root.lift()
        self.refresh_tasks(animate=False)

    def _quit(self) -> None:
        self._save_pending()
        if self.root.state() == "normal":
            self.call(self.book.set_setting, "window", self.root.geometry().split("+")[0])
        self.sounds.stop()
        self.book.close()
        self.root.destroy()
