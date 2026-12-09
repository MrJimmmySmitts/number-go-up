"""The monthly budget: plan categories, put money in and out against them, read a month.

Amounts come as typed (``12.50``, ``1,200``) and are checked here, as are names
and notes; a category's name is used once, whatever its case. Each change
notifies :data:`~numbergoup.service.hub.TOPIC_BUDGET`.
"""

from __future__ import annotations

import dataclasses
from datetime import date, timedelta

from numbergoup.domain.budget import (
    Category,
    Entry,
    Flow,
    MonthBudget,
    build_month,
    clean_name,
    clean_note,
)
from numbergoup.domain.calendar import month_start, shift_month
from numbergoup.domain.errors import UserError
from numbergoup.domain.money import parse_amount
from numbergoup.service.hub import TOPIC_BUDGET, Hub
from numbergoup.storage.budget import BudgetStore

NO_CATEGORY = "Plan a category first, then put money against it."


class BudgetService:
    """Plans the budget's categories and keeps its entries."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``."""
        self._hub = hub
        self._store = BudgetStore(hub.database)

    # ----- reading -----

    def categories(self) -> list[Category]:
        """Return the plan's categories: income first, then spending, each by name."""
        return sorted(self._store.categories(), key=lambda c: c.flow is Flow.SPENDING)

    def month(self, day: date) -> MonthBudget:
        """Return the month ``day`` is in, against the plan."""
        first = month_start(day)
        last = shift_month(first, 1) - timedelta(days=1)
        entries = self._store.entries_between(first, last)
        return build_month(first, self._store.categories(), entries)

    # ----- the plan -----

    def _named(self, name: str, *, besides: int | None = None) -> str:
        cleaned = clean_name(name)
        for category in self._store.categories():
            if category.id != besides and category.name.casefold() == cleaned.casefold():
                raise UserError(f"There's already a category called “{category.name}”.")
        return cleaned

    def _category(self, category_id: int) -> Category:
        category = self._store.category(category_id)
        if category is None:
            raise UserError("That category no longer exists.")
        return category

    def add_category(self, name: str, flow: Flow, amount: str) -> Category:
        """Plan a new category: ``amount`` (as typed) of income or spending each month."""
        category = self._store.insert_category(
            self._named(name), flow, parse_amount(amount, zero=True)
        )
        self._hub.notify(TOPIC_BUDGET)
        return category

    def change_category(self, category_id: int, name: str, flow: Flow, amount: str) -> Category:
        """Change a category; its entries, in every month, follow its name and flow."""
        old = self._category(category_id)
        cleaned = self._named(name, besides=category_id)
        self._store.update_category(old, cleaned, flow, parse_amount(amount, zero=True))
        self._hub.notify(TOPIC_BUDGET)
        return self._category(category_id)

    def delete_category(self, category_id: int) -> Category:
        """Take a category out of the plan (its entries stay, unplanned); return it."""
        category = self._category(category_id)
        self._store.delete_category(category_id)
        self._hub.notify(TOPIC_BUDGET)
        return category

    # ----- money in and out -----

    def _planned(self, name: str) -> Category:
        wanted = name.strip().casefold()
        found = next((c for c in self._store.categories() if c.name.casefold() == wanted), None)
        if found is None:
            raise UserError(NO_CATEGORY)
        return found

    def _entry(self, entry_id: int) -> Entry:
        entry = self._store.entry(entry_id)
        if entry is None:
            raise UserError("That entry no longer exists.")
        return entry

    def add_entry(self, day: date, category: str, amount: str, note: str = "") -> Entry:
        """Put ``amount`` (as typed) in or out on ``day``, under the category named."""
        planned = self._planned(category)
        entry = self._store.insert_entry(day, planned, parse_amount(amount), clean_note(note))
        self._hub.notify(TOPIC_BUDGET)
        return entry

    def record(self, day: date, flow: Flow, category: str, amount: str, note: str = "") -> Entry:
        """Put money in or out quickly: under ``category``, planned (at nothing) if it's new.

        Raises:
            UserError: If ``category`` is planned the other way (income, not spending).
        """
        wanted = clean_name(category)
        found = next(
            (c for c in self._store.categories() if c.name.casefold() == wanted.casefold()), None
        )
        if found is not None and found.flow is not flow:
            raise UserError(f"“{found.name}” is planned as {found.flow.label.lower()}.")
        cents, cleaned_note = parse_amount(amount), clean_note(note)  # checked before planning
        if found is None:
            found = self._store.insert_category(wanted, flow, 0)
        entry = self._store.insert_entry(day, found, cents, cleaned_note)
        self._hub.notify(TOPIC_BUDGET)
        return entry

    def change_entry(
        self, entry_id: int, *, day: date, category: str, amount: str, note: str
    ) -> Entry:
        """Change an entry's day, category, amount (as typed) and note."""
        old = self._entry(entry_id)
        if category.strip().casefold() == old.category.casefold():
            name, flow = old.category, old.flow  # it may be unplanned now: it can stay so
        else:
            planned = self._planned(category)
            name, flow = planned.name, planned.flow
        changed = dataclasses.replace(
            old,
            day=day,
            category=name,
            flow=flow,
            amount=parse_amount(amount),
            note=clean_note(note),
        )
        self._store.update_entry(changed)
        self._hub.notify(TOPIC_BUDGET)
        return changed

    def delete_entry(self, entry_id: int) -> Entry:
        """Take an entry out; return it as it was."""
        entry = self._entry(entry_id)
        self._store.delete_entry(entry_id)
        self._hub.notify(TOPIC_BUDGET)
        return entry
