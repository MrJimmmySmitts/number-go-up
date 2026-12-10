"""How the budget reads, on the desktop and the phone alike: goals, growth, lines and entries."""

from __future__ import annotations

from datetime import date

from numbergoup.domain.budget import BudgetLine, Category, Entry, Flow, MonthBudget
from numbergoup.domain.goals import GoalProgress, Growth
from numbergoup.domain.money import format_amount
from numbergoup.domain.text import short_date

NO_GOALS = "Set a goal to grow towards: a holiday, a laptop, a rainy-day fund."
NO_PLAN = "Nothing planned yet: add your income and spending under Plan."
NO_ENTRIES = "No money in or out this month yet."


def share_text(progress: GoalProgress) -> str:
    """Return how much of a goal is saved, such as ``41%``."""
    return f"{round(progress.share * 100)}%"


def progress_figures(progress: GoalProgress) -> str:
    """Return how far along a goal is, such as ``1,240.00 of 3,000.00``."""
    return f"{format_amount(progress.saved)} of {format_amount(progress.goal.target)}"


def pace_text(progress: GoalProgress, today: date) -> str:
    """Return what's still to do, such as ``1,760.00 to go · 251.43 a month to Jun 2027``."""
    if progress.reached:
        return "Reached!"
    to_go = f"{format_amount(progress.left)} to go"
    monthly = progress.monthly(today)
    due = progress.goal.due
    if monthly is None or due is None:
        return to_go
    if due < today:
        return f"{to_go} · its day has passed"
    return f"{to_go} · {format_amount(monthly)} a month to reach it by {due:%b %Y}"


def goal_figures(progress: GoalProgress, today: date) -> str:
    """Return a goal's figures and pace on one line, as its card shows them."""
    return f"{progress_figures(progress)}  ·  {pace_text(progress, today)}"


def growth_figures(growth: Growth) -> str:
    """Return the month's money on one line, such as ``In 3,200.00 · Out 2,140.00``."""
    parts = [f"In {format_amount(growth.income)}", f"Out {format_amount(growth.spending)}"]
    if growth.set_aside:
        parts.append(f"To goals {format_amount(growth.set_aside)}")
    return " · ".join(parts)


def left_text(month: MonthBudget) -> str:
    """Return what's left this month, such as ``1,960.00 left`` (or ``40.00 over``)."""
    if month.left < 0:
        return f"{format_amount(-month.left)} over"
    return f"{format_amount(month.left)} left"


def totals_text(month: MonthBudget) -> str:
    """Return the month's income and spending against the plan, on one line."""
    parts = []
    for flow, word in ((Flow.INCOME, "In"), (Flow.SPENDING, "Out")):
        actual, planned = format_amount(month.actual(flow)), format_amount(month.planned(flow))
        parts.append(f"{word} {actual} of {planned}")
    return " · ".join(parts)


def line_figures(line: BudgetLine) -> str:
    """Return a line's figures, such as ``120.00 of 400.00 · 280.00 left``."""
    so_far = f"{format_amount(line.actual)} of {format_amount(line.planned)}"
    if not line.in_plan:
        return f"{format_amount(line.actual)} · not in the plan"
    if line.flow is Flow.INCOME:
        more = -line.left
        tail = f"{format_amount(more)} more" if more > 0 else f"{format_amount(line.left)} to come"
    else:
        tail = f"{format_amount(line.left)} left" if line.left >= 0 else (
            f"{format_amount(-line.left)} over"
        )  # fmt: skip
    return f"{so_far} · {tail}"


def signed_amount(entry: Entry) -> str:
    """Return an entry's amount with its sign, such as ``+3,200.00`` (a minus for spending)."""
    sign = "+" if entry.flow is Flow.INCOME else "−"
    return f"{sign}{format_amount(entry.amount)}"


def entry_text(entry: Entry) -> str:
    """Return how an entry reads, such as ``Sat 5 Dec   -120.50   Groceries · market``."""
    note = f" · {entry.note}" if entry.note else ""
    return f"{short_date(entry.day)}   {signed_amount(entry)}   {entry.category}{note}"


def category_text(category: Category) -> str:
    """Return how a planned category reads, such as ``Groceries · 400.00 a month``."""
    return f"{category.name} · {format_amount(category.amount)} a month"
