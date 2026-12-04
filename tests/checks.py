"""Small checks the tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

if TYPE_CHECKING:
    from numbergoup.service.book import Book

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
