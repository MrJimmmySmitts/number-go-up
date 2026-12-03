"""Small checks the tests share. Not a test module itself (no ``test_`` prefix)."""

from __future__ import annotations

from typing import TypeVar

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
