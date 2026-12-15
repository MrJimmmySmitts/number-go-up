"""The routine survey: suggesting tasks for each question, and adding the answers.

Each answer becomes a task straight away, scheduled the way its question says
(see :mod:`numbergoup.domain.routine`). Only new tasks are added: an answer
you already have a task for is left as it is, so the survey can be run as often
as you like. A default task you once deleted comes back with its history. A monthly
or yearly answer is due from tomorrow, so one on today's date is first due next
month or next year.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import TYPE_CHECKING

from numbergoup.catalogue import (
    CATALOGUE,
    CatalogueItem,
    catalogue_item,
    catalogue_uid,
    guess_category,
)
from numbergoup.domain.dated import fits
from numbergoup.domain.errors import UserError
from numbergoup.domain.routine import (
    DEFAULT_WEEKDAY,
    QUESTIONS,
    Plan,
    Question,
    default_dated,
    question,
)
from numbergoup.domain.schedule import EVERY_DAY
from numbergoup.domain.settings import ROUTINE_SURVEY
from numbergoup.domain.skills import DEFAULT_SKILL, suggest_skills
from numbergoup.domain.tasks import Task, TaskKind
from numbergoup.domain.text import clean_text, now_on
from numbergoup.service.hub import TOPIC_TASKS, Hub
from numbergoup.storage.settings import SettingsStore
from numbergoup.storage.tasks import TaskStore

if TYPE_CHECKING:
    from numbergoup.storage.database import Database

DUE = "due"
DONE = "done"


@dataclass(frozen=True)
class Idea:
    """A default task suggested for a question."""

    item: CatalogueItem
    taken: bool
    """Whether you already have a task called this."""

    @property
    def title(self) -> str:
        """Return the task's title."""
        return self.item.title


@dataclass(frozen=True)
class Answer:
    """One answer to a question: a task to add."""

    title: str
    weekdays: int = 0
    """For a weekly question, the days it's due (0: its usual day, or Saturday)."""
    dated: tuple[int, int] = (0, 0)
    """For a monthly or yearly question, ``(month_day, month)`` (``(0, 0)``: its usual
    date, or today's)."""


@dataclass(frozen=True)
class Added:
    """What answering a question did."""

    added: tuple[Task, ...] = ()
    already: tuple[str, ...] = ()
    """Answers you already had a task for, so were left as they were."""

    def __add__(self, other: Added) -> Added:
        """Return both results together."""
        return Added(self.added + other.added, self.already + other.already)

    def summary(self) -> str:
        """Describe it in a sentence, such as ``Added 3 tasks (1 you already had).``."""
        count = len(self.added)
        text = f"Added {count} task{'' if count == 1 else 's'}" if count else "No new tasks"
        if self.already:
            had = len(self.already)
            text += f" ({had} you already had)" if count else f": you already had {had}"
        return text + "."


def mark_survey_due(database: Database) -> None:
    """Have a newly made profile start with the survey when it opens."""
    SettingsStore(database).set_setting(ROUTINE_SURVEY, DUE)


class RoutineService:
    """The routine survey's questions, suggestions and answers."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``."""
        self._hub = hub
        self._store = TaskStore(hub.database)

    # ----- the survey on a new profile -----

    @property
    def due(self) -> bool:
        """Return whether the survey should be shown (a new profile, not yet done)."""
        return self._hub.setting(ROUTINE_SURVEY, DONE) == DUE

    def finish(self) -> None:
        """Note that the survey has been answered."""
        self._hub.set_setting(ROUTINE_SURVEY, DONE)

    def skip(self) -> Added:
        """Leave the survey for now.

        If you have no tasks yet, you're given the starter set, so there's
        something to do; it can be run again any time.
        """
        added = Added()
        if not self._titles():
            for asked in QUESTIONS:
                starters = [
                    Answer(item.title)
                    for item in CATALOGUE
                    if item.starter and item.question == asked.key
                ]
                if starters:
                    added += self.answer(asked.key, starters)
        self.finish()
        return added

    # ----- questions and suggestions -----

    @property
    def questions(self) -> tuple[Question, ...]:
        """Return the questions, in the order they're asked."""
        return QUESTIONS

    def ideas(self, key: str) -> list[Idea]:
        """Return the default tasks suggested for question ``key``."""
        titles = self._titles()
        return [
            Idea(item, item.title.casefold() in titles)
            for item in CATALOGUE
            if item.question == key
        ]

    def usual(self, key: str, title: str) -> Answer:
        """Return answer ``title`` to question ``key`` on its usual day or date.

        That's a default task's own, else Saturday for a weekly question and today's
        date for a monthly or yearly one (first due a month or a year from today).
        """
        return _schedule(question(key), Answer(title), self._hub.today())

    def has(self, title: str) -> bool:
        """Return whether you already have a task called ``title`` (any case or spacing)."""
        return " ".join(title.split()).casefold() in self._titles()

    # ----- answering -----

    def answer(self, key: str, answers: Iterable[Answer]) -> Added:
        """Add a task for each answer to question ``key`` that you don't have yet.

        A default task keeps its own rarity, stats and category; anything else
        gets the question's rarity and stats and a category guessed from its
        title. Either way the question decides the schedule.

        Raises:
            UserError: If an answer is empty or too long (nothing is added then).
        """
        asked = question(key)
        today = self._hub.today()
        wanted: dict[str, Answer] = {}
        for each in answers:
            title = clean_text(each.title, "A task")
            if title.casefold() not in wanted:
                wanted[title.casefold()] = _schedule(asked, replace(each, title=title), today)
        titles = self._titles()
        added: list[Task] = []
        already: list[str] = []
        with self._hub.database.transaction():  # one save for the whole answer
            for folded, each in wanted.items():
                if folded in titles:
                    already.append(each.title)
                    continue
                added.append(self._add(asked, each))
        if added:
            self._hub.notify(TOPIC_TASKS)
        return Added(tuple(added), tuple(already))

    def adopt(self, title: str) -> Task:
        """Make default task ``title`` one of yours, unpinned and unscheduled; return it.

        It's how a suggestion that was done joins your tasks: off Daily tasks, so it can
        come up as a challenge.

        Raises:
            UserError: If it isn't a default task, or you already have it.
        """
        item = catalogue_item(title)
        if item is None:
            raise UserError("That isn't one of the suggestions.")
        if self.has(item.title):
            raise UserError("That's already one of your tasks.")
        task = self._default_task(item, pinned=False, when=Answer(item.title))
        self._hub.notify(TOPIC_TASKS)
        return task

    def _default_task(self, item: CatalogueItem, *, pinned: bool, when: Answer) -> Task:
        """Add default task ``item``, scheduled ``when`` says (a deleted copy comes back).

        A deleted copy comes back with its history.
        """
        uid = catalogue_uid(item.title) or ""
        restored = self._store.deleted_task_id(uid) if uid else None
        if restored is not None:
            self._store.restore_task(restored)
            task = self._store.task(restored)
            assert task is not None
            task.starred = pinned
            task.weekdays = when.weekdays
            task.month_day, task.month = when.dated
            task.due_from = self._due_from(when)
            self._store.save_task(task)
            return task
        return self._store.insert_task(
            item.title,
            item.rarity,
            item.skills,
            item.category,
            pinned,
            weekdays=when.weekdays,
            dated=when.dated,
            uid=uid,
            created_at=now_on(self._hub.today()),
            due_from=self._due_from(when),
        )

    def _add(self, asked: Question, answer: Answer) -> Task:
        item = catalogue_item(answer.title)
        if item is not None:
            return self._default_task(item, pinned=asked.pinned, when=answer)
        return self._store.insert_task(
            answer.title,
            asked.rarity,
            suggest_skills(answer.title) or (DEFAULT_SKILL,),
            guess_category(answer.title),
            asked.pinned,
            weekdays=answer.weekdays,
            dated=answer.dated,
            created_at=now_on(self._hub.today()),
            due_from=self._due_from(answer),
        )

    def _due_from(self, answer: Answer) -> date | None:
        """Return the day a monthly or yearly answer is due from: tomorrow (else ``None``)."""
        return self._hub.today() + timedelta(days=1) if answer.dated[0] else None

    def _titles(self) -> set[str]:
        """Return your tasks' titles, folded (the journal's left out)."""
        return {
            " ".join(task.title.split()).casefold()
            for task in self._store.tasks()
            if task.kind is TaskKind.NORMAL
        }


def _schedule(asked: Question, answer: Answer, today: date) -> Answer:
    """Return ``answer`` with only the schedule its question has, filled in if it's missing.

    Raises:
        UserError: If the day or date doesn't fit the question.
    """
    item = catalogue_item(answer.title)
    if asked.plan is Plan.EVERY_DAY:
        return Answer(answer.title, EVERY_DAY)
    if asked.plan is Plan.WEEKLY:
        days = answer.weekdays & EVERY_DAY
        if days == EVERY_DAY:
            raise UserError("A weekly task can't be due every day.")
        day = item.weekday if item is not None and item.weekday else DEFAULT_WEEKDAY
        return Answer(answer.title, days or day)
    if asked.plan in (Plan.MONTHLY, Plan.YEARLY):
        yearly = asked.plan is Plan.YEARLY
        usual = item.dated if item is not None else (0, 0)
        if not usual[0] or bool(usual[1]) != yearly:  # none, or a monthly day for a yearly task
            usual = default_dated(asked.plan, today)
        dated = answer.dated if answer.dated != (0, 0) else usual
        if bool(dated[1]) != yearly or not fits(*dated):
            raise UserError("Pick a day the month has.")
        return Answer(answer.title, dated=dated)
    return Answer(answer.title)
