"""Small checks the tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

import tempfile
import unittest
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, TypeVar
from unittest import mock

from sealbox.licence import Licence, make_key, new_signing_key

from numbergoup import licensing

if TYPE_CHECKING:
    from numbergoup.service.book import Book
    from numbergoup.service.quest_board import QuestBoardService, QuestState

TEST_PRIVATE, TEST_PUBLIC = new_signing_key()
"""A signing key made for these tests: keys it signs open only while :func:`unlock` holds."""

T = TypeVar("T")


def present(value: T | None) -> T:
    """Return ``value``, failing the test if it's ``None``.

    Windows build their parts lazily, so their attributes are typed ``X | None``. A test that
    reaches for one says so with ``present(...)``, and fails clearly if the part isn't there.
    """
    if value is None:
        raise AssertionError("expected a value, got None")
    return value


def of_type(value: object, kind: type[T]) -> T:
    """Return ``value``, failing the test unless it's a ``kind``."""
    if not isinstance(value, kind):
        raise AssertionError(  # noqa: TRY004 - a failed check, not a caller's mistake
            f"expected a {kind.__name__}, got {type(value).__name__}"
        )
    return value


def add_default_tasks(book: Book) -> None:
    """Give a profile every default task, as profiles made before the routine survey had.

    They're unscheduled and only the starters are pinned, so tests can schedule what they
    need. Each has its fixed uid, so two devices filled this way match.
    """
    from numbergoup.catalogue import CATALOGUE  # after the tests set sys.path
    from numbergoup.domain.routine import NOW_AND_THEN
    from numbergoup.service.routine import Answer

    book.routine.answer(NOW_AND_THEN.key, [Answer(item.title) for item in CATALOGUE])
    for state in book.tasks.states():
        if any(item.starter and item.title == state.task.title for item in CATALOGUE):
            book.tasks.set_starred(state.task.id, True)


def unlock(book: Book) -> Callable[[], None]:
    """Unlock the full version for ``book``'s profile with a test key.

    Keys are checked against the test key until the returned function is called
    (give it to ``addCleanup``).
    """
    patcher = mock.patch.object(licensing, "public_key", return_value=TEST_PUBLIC)
    patcher.start()
    licence = Licence(licensing.FULL, 1, date(2026, 12, 10))
    book.licence.enter(make_key(TEST_PRIVATE, licence, licensing.STYLE))
    return patcher.stop


def import_quest(board: QuestBoardService, text: str) -> QuestState:
    """Import the quest file ``text`` describes, through a file as the app does."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "quest.quest.md"
        path.write_text(text, encoding="utf-8")
        return board.import_file(path)


def in_the_daytime(test: unittest.TestCase) -> None:
    """Stamp what ``test`` writes at noon, whatever the real hour.

    The journal stamps its bullets with the real time, so run after midnight a test
    would find Midnight Oil (and the other secrets of the hour) besides its own.
    """
    noon = mock.patch("numbergoup.storage.journal.now_text", return_value="2026-12-17T12:00:00")
    noon.start()
    test.addCleanup(noon.stop)
