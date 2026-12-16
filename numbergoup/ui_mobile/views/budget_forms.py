"""The Coffers tab's forms: a goal, money towards one, money in or out, an entry, a category.

Each wraps a :class:`~numbergoup.ui_mobile.views.forms.Form`: the companion checks
what's typed, a refusal is said, and the form stays open with it. What's saved isn't said
in a pop-up: its row arrives lit, and a deleted one leaves
(:class:`~numbergoup.ui_mobile.views.row_motion.Fresh`).
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from datetime import date

import flet as ft

from numbergoup.domain.budget import Category, Entry, Flow
from numbergoup.domain.goals import Goal
from numbergoup.domain.money import format_amount
from numbergoup.ui_mobile.views.forms import DayButton, Form, field, name_chips
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.row_motion import Fresh

GROWTH = "growth"
"""The key of the month's growth card (what's free to grow), which money in or out changes."""


def _amount(cents: int) -> str:
    return format_amount(cents) if cents > 0 else ""


class GoalForm:
    """A goal's name, target and (if you like) a day to reach it by."""

    def __init__(
        self,
        host: ScreenHost,
        done: Callable[[], None],
        goal: Goal | None = None,
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for a new goal, or for changing or deleting ``goal``.

        ``fresh``, if given, has the goal's card arrive lit, or leave once deleted.
        """
        self.host = host
        self.goal = goal
        self.fresh = fresh or Fresh(host)
        self.name = field("Name", goal.name if goal else "")
        self.target = field("Target", _amount(goal.target) if goal else "", number=True)
        self.due = DayButton(host, goal.due if goal else None, optional=True)
        self.form = Form(
            host,
            "Change the goal" if goal else "New goal",
            [self.name, self.target, ft.Text("Reach it by", size=12), self.due.control],
            self.save,
            done=self.fresh.after(done),
            delete=self.delete if goal else None,
            confirm="What was put towards it will be free to grow again.",
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Set the goal, or change it."""
        companion, name, target = (
            self.host.companion,
            self.name.value or "",
            self.target.value or "",
        )
        if self.goal is None:
            set_up = companion.add_goal(name, target, self.due.day)
            self.fresh.mark(("goal", set_up.id))
        else:
            companion.change_goal(self.goal.id, name, target, self.due.day)
            self.fresh.mark(("goal", self.goal.id))

    def delete(self) -> None:
        """Delete the goal and what was put towards it."""
        assert self.goal is not None
        self.host.companion.delete_goal(self.goal.id)
        self.fresh.going(("goal", self.goal.id))


class TowardsForm:
    """How much to put towards a goal, starting from a suggestion (all that's free)."""

    def __init__(
        self,
        host: ScreenHost,
        goal: Goal,
        done: Callable[[], None],
        suggested: int = 0,
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for ``goal`` (its card arrives lit in ``fresh``, if given)."""
        self.host = host
        self.goal = goal
        self.fresh = fresh or Fresh(host)
        self.amount = field("Amount", _amount(suggested), number=True)
        self.form = Form(host, f"Put towards {goal.name}", [self.amount], self.save, done=done)

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Put the amount towards the goal."""
        self.host.companion.put_towards(self.goal.id, self.amount.value or "")
        self.fresh.mark(("goal", self.goal.id), GROWTH)  # (the goal grew, and what's free)


class MoneyForm:
    """Money in or out today, quickly: a category (new ones are planned at nothing)."""

    def __init__(
        self,
        host: ScreenHost,
        flow: Flow,
        done: Callable[[], None],
        *,
        fresh: Fresh | None = None,
        glow: Hashable = GROWTH,
    ) -> None:
        """Build the form for income or spending; the row ``glow`` in ``fresh`` arrives lit."""
        self.host = host
        self.flow = flow
        self.fresh = fresh or Fresh(host)
        self.glow = glow
        self.category = field("Category")
        self.amount = field("Amount", number=True)
        self.note = field("Note (if you like)")
        names = [c.name for c in host.companion.categories() if c.flow is flow]
        self.chips = name_chips(names, self.category, host.page)
        title = "Money in" if flow is Flow.INCOME else "Money out"
        fields = [self.category, self.chips, self.amount, self.note]
        self.form = Form(host, title, fields, self.save, done=done)

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Put the money in or out."""
        entry = self.host.companion.record(
            self.flow, self.category.value or "", self.amount.value or "", self.note.value or ""
        )
        self.fresh.mark(self.glow, ("entry", entry.id))


class EntryForm:
    """An entry's day, category, amount and note: a new one, or one to change or delete."""

    def __init__(
        self,
        host: ScreenHost,
        day: date,
        done: Callable[[], None],
        entry: Entry | None = None,
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for a new entry on ``day``, or for changing ``entry``.

        ``fresh``, if given, has the entry arrive lit once saved, or leave once deleted.
        """
        self.host = host
        self.entry = entry
        self.fresh = fresh or Fresh(host)
        self.category = field("Category", entry.category if entry else "")
        self.amount = field("Amount", _amount(entry.amount) if entry else "", number=True)
        self.note = field("Note (if you like)", entry.note if entry else "")
        self.day = DayButton(host, entry.day if entry else day)
        names = [c.name for c in host.companion.categories()]
        self.chips = name_chips(names, self.category, host.page)
        self.form = Form(
            host,
            "Change the entry" if entry else "Money in or out",
            [self.category, self.chips, self.amount, self.note, self.day.control],
            self.save,
            done=self.fresh.after(done),
            delete=self.delete if entry else None,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Add the entry, or change it."""
        companion = self.host.companion
        day = self.day.day or companion.day_today()
        category, amount = self.category.value or "", self.amount.value or ""
        note = self.note.value or ""
        if self.entry is None:
            entry = companion.add_entry(day, category, amount, note)
        else:
            entry = companion.change_entry(
                self.entry.id, day=day, category=category, amount=amount, note=note
            )
        self.fresh.mark(("entry", entry.id))

    def delete(self) -> None:
        """Take the entry out."""
        assert self.entry is not None
        self.host.companion.delete_entry(self.entry.id)
        self.fresh.going(("entry", self.entry.id))


class CategoryForm:
    """A planned category: its name, income or spending, and its amount a month."""

    def __init__(
        self,
        host: ScreenHost,
        done: Callable[[], None],
        category: Category | None = None,
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for a new category, or for changing or deleting ``category``."""
        self.host = host
        self.category = category
        self.fresh = fresh or Fresh(host)
        self.name = field("Name", category.name if category else "")
        self.amount = field(
            "A month", format_amount(category.amount) if category else "", number=True
        )
        flow = category.flow if category else Flow.SPENDING
        self.flow = ft.SegmentedButton(
            segments=[ft.Segment(value=f.value, label=f.label) for f in Flow],
            selected=[flow.value],
            show_selected_icon=False,
        )
        self.form = Form(
            host,
            "Change the category" if category else "New category",
            [self.name, self.flow, self.amount],
            self.save,
            done=self.fresh.after(done),
            delete=self.delete if category else None,
            confirm="Its entries stay, shown as not in the plan.",
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Plan the category, or change it."""
        companion, flow = self.host.companion, Flow(self.flow.selected[0])
        name, amount = self.name.value or "", self.amount.value or ""
        if self.category is None:
            made = companion.add_category(name, flow, amount)
        else:
            made = companion.change_category(self.category.id, name, flow, amount)
        self.fresh.mark(("category", made.id))

    def delete(self) -> None:
        """Take the category out of the plan."""
        assert self.category is not None
        self.host.companion.delete_category(self.category.id)
        self.fresh.going(("category", self.category.id))
