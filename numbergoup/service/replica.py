"""A :class:`~numbergoup.service.book.Book` as one end of a sync conversation."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numbergoup.service.book import Book
    from numbergoup.sync.changes import Change
    from numbergoup.sync.merge import MergeResult


class BookReplica:
    """An open profile, as :class:`~numbergoup.sync.session.Replica` needs it."""

    def __init__(self, book: Book, profile_id: str, name: str) -> None:
        """Sync ``book`` (profile ``profile_id``) as a device called ``name``."""
        self._book = book
        self._profile_id = profile_id
        self._name = name

    @property
    def profile_id(self) -> str:
        return self._profile_id

    @property
    def device(self) -> str:
        return self._book.device

    @property
    def name(self) -> str:
        return self._name

    def derive_key(self, salt: bytes, info: bytes) -> bytes:
        return self._book.derive_key(salt, info)

    def welcome(self, peer: str) -> bool:
        return peer not in self._book.unlinked_devices()

    def outgoing(self, peer: str) -> tuple[list[Change], str]:
        return self._book.changes_for(peer)

    def incoming(self, changes: list[Change], peer: str) -> MergeResult:
        return self._book.merge(changes, source=peer)

    def confirmed(self, peer: str, name: str, upto: str) -> None:
        self._book.record_sent(peer, name, upto)
