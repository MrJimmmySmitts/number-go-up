"""The Coffers tab's forms: a goal, money towards one, money in or out, an entry, a category.

Each wraps a :class:`~numbergoup.ui_mobile.views.forms.Form`: the companion checks
what's typed, a refusal is said, and the form stays open with it.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

import flet as ft

from numbergoup.domain.budget import Category, Entry, Flow
from numbergoup.domain.goals import Goal
from numbergoup.domain.money import format_amount
from numbergoup.ui_mobile.views.forms import DayButton, Form, field, name_chips
from numbergoup.ui_mobile.views.host import ScreenHost


def _amount(cents: int) -> str:
    return format_amount(cents) if cents > 0 else ""


class GoalForm:
    """A goal's name, target and (if you like) a day to reach it by."""

    def __init__(
        self, host: ScreenHost, done: Callable[[], None], goal: Goal | None = None
    ) -> None:
        """Build the form for a new goal, or for changing or deleting ``goal``."""
        self.host = host
        self.goal = goal
        self.name = field("Name", goal.name if goal else "")
        self.target = field("Target", _amount(goal.target) if goal else "", number=True)
        self.due = DayButton(host, goal.due if goal else None, optional=True)
        self.form = Form(
            host,
            "Change the goal" if goal else "New goal",
            [self.name, self.target, ft.Text("Reach it by", size=12), self.due.control],
            self.save,
            done=done,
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
            self.host.toast(f"New goal: {set_up.name}.")
        else:
            companion.change_goal(self.goal.id, name, target, self.due.day)

    def delete(self) -> None:
        """Delete the goal and what was put towards it."""
        assert self.goal is not None
        gone = self.host.companion.delete_goal(self.goal.id)
        self.host.toast(f"Deleted the goal “{gone.name}”.")


class TowardsForm:
    """How much to put towards a goal, starting from a suggestion (all that's free)."""

    def __init__(
        self, host: ScreenHost, goal: Goal, done: Callable[[], None], suggested: int = 0
    ) -> None:
        """Build the form for ``goal``."""
        self.host = host
        self.goal = goal
        self.amount = field("Amount", _amount(suggested), number=True)
        self.form = Form(host, f"Put towards {goal.name}", [self.amount], self.save, done=done)

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Put the amount towards the goal."""
        put = self.host.companion.put_towards(self.goal.id, self.amount.value or "")
        self.host.toast(f"Put {format_amount(put.amount)} towards {self.goal.name}.")


class MoneyForm:
    """Money in or out today, quickly: a category (new ones are planned at nothing)."""

    def __init__(self, host: ScreenHost, flow: Flow, done: Callable[[], None]) -> None:
        """Build the form for income or spending."""
        self.host = host
        self.flow = flow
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
        sign = "+" if entry.flow is Flow.INCOME else "−"
        self.host.toast(f"{sign}{format_amount(entry.amount)} {entry.category}.")


class EntryForm:
    """An entry's day, category, amount and note: a new one, or one to change or delete."""

    def __init__(
        self, host: ScreenHost, day: date, done: Callable[[], None], entry: Entry | None = None
    ) -> None:
        """Build the form for a new entry on ``day``, or for changing ``entry``."""
        self.host = host
        self.entry = entry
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
            done=done,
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
            companion.add_entry(day, category, amount, note)
        else:
            companion.change_entry(
                self.entry.id, day=day, category=category, amount=amount, note=note
            )

    def delete(self) -> None:
        """Take the entry out."""
        assert self.entry is not None
        self.host.companion.delete_entry(self.entry.id)
        self.host.toast("Entry deleted.")


class CategoryForm:
    """A planned category: its name, income or spending, and its amount a month."""

    def __init__(
        self, host: ScreenHost, done: Callable[[], None], category: Category | None = None
    ) -> None:
        """Build the form for a new category, or for changing or deleting ``category``."""
        self.host = host
        self.category = category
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
            done=done,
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
            companion.add_category(name, flow, amount)
        else:
            companion.change_category(self.category.id, name, flow, amount)

    def delete(self) -> None:
        """Take the category out of the plan."""
        assert self.category is not None
        gone = self.host.companion.delete_category(self.category.id)
        self.host.toast(f"Took “{gone.name}” out of the plan.")
