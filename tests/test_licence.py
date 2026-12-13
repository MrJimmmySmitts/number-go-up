"""Tests for the licence: checking keys, what they unlock, and keys arriving by sync."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sealbox.licence import KeyStyle, Licence, LicenceError, make_key, new_signing_key

from numbergoup import licensing
from numbergoup.domain.errors import UserError
from numbergoup.domain.quest_craft import Draft
from numbergoup.domain.settings import LICENCE_KEY
from numbergoup.licensing import FULL, STYLE, Feature, check_key, unlocks
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_LICENCE
from numbergoup.storage.database import Database
from numbergoup.sync.changes import SETTING, Change

PRIVATE, PUBLIC = new_signing_key()
ISSUED = date(2026, 12, 10)


def key(edition: str = FULL, serial: int = 7, private: bytes = PRIVATE) -> str:
    return make_key(private, Licence(edition, serial, ISSUED), STYLE)


class CheckKeyTests(unittest.TestCase):
    def test_a_genuine_key_unlocks_everything(self) -> None:
        licence = check_key(key(), PUBLIC)
        self.assertEqual((licence.edition, licence.serial), (FULL, 7))
        self.assertEqual(unlocks(licence), frozenset(Feature))

    def test_no_licence_or_an_unknown_edition_unlocks_nothing(self) -> None:
        self.assertEqual(unlocks(None), frozenset())
        self.assertEqual(unlocks(check_key(key("deluxe"), PUBLIC)), frozenset())

    def test_hostile_keys_are_refused(self) -> None:
        forger, _ = new_signing_key()
        for text in [
            "",
            None,
            "NGU1-" + "A" * 1000,
            key(private=forger),
            key()[:-3],
            "NGU1-'; DROP TABLE settings; --",
            make_key(PRIVATE, Licence(FULL, 1, ISSUED), KeyStyle("NGU1", "another-app")),
        ]:
            with self.subTest(text=str(text)[:30]), self.assertRaises(LicenceError):
                check_key(text, PUBLIC)

    def test_a_blocked_serial_is_refused(self) -> None:
        with (
            mock.patch.object(licensing, "BLOCKED_SERIALS", frozenset({7})),
            self.assertRaisesRegex(LicenceError, "shared publicly"),
        ):
            check_key(key(serial=7), PUBLIC)
        self.assertEqual(check_key(key(serial=8), PUBLIC).serial, 8)

    def test_a_build_without_a_public_key_refuses_every_key(self) -> None:
        with (
            mock.patch.object(licensing, "public_key", return_value=None),
            self.assertRaisesRegex(LicenceError, "can't check"),
        ):
            check_key(key())

    def test_this_builds_public_key_is_well_formed_if_present(self) -> None:
        found = licensing.public_key()
        self.assertTrue(found is None or len(found) == 32)


class LicenceServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        patcher = mock.patch.object(licensing, "public_key", return_value=PUBLIC)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.book = self.open("computer.db")
        self.topics: list[str] = []
        self.book.subscribe(self.topics.append)

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name))

    def test_free_until_a_key_is_entered(self) -> None:
        self.assertIsNone(self.book.licence.current())
        self.assertEqual(self.book.licence.locked(), frozenset(Feature))
        self.assertFalse(self.book.licence.has(Feature.QUEST_BOARD))
        licence = self.book.licence.enter("  " + key().lower() + "\n")
        self.assertEqual(licence.serial, 7)
        self.assertTrue(all(self.book.licence.has(feature) for feature in Feature))
        self.assertEqual(self.book.licence.locked(), frozenset())
        self.assertIn(TOPIC_LICENCE, self.topics)

    def test_a_bad_key_is_refused_with_a_reason_and_keeps_nothing(self) -> None:
        forger, _ = new_signing_key()
        for text, reason in [
            (key(private=forger), "isn't genuine"),
            ("hello", "isn't a licence key"),
            (key("deluxe"), "doesn't know"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(UserError, reason):
                self.book.licence.enter(text)
        self.assertEqual(self.book.setting(LICENCE_KEY, ""), "")
        self.assertEqual(self.topics, [])

    def test_removing_the_key_locks_again_and_deletes_nothing(self) -> None:
        self.book.licence.enter(key())
        self.book.quest_board.craft(Draft("Launch the cart"))
        self.book.licence.remove()
        self.assertEqual(self.book.licence.locked(), frozenset(Feature))
        titles = [state.quest.title for state in self.book.quest_board.board()]
        self.assertEqual(titles, ["Launch the cart"])

    def test_a_key_entered_on_the_computer_unlocks_the_phone(self) -> None:
        self.book.licence.enter(key())
        phone = self.open("phone.db")
        phone_topics: list[str] = []
        phone.subscribe(phone_topics.append)
        try:
            phone.merge(self.book.changes_since())
            self.assertTrue(phone.licence.has(Feature.GAMES))
            self.assertIn(TOPIC_LICENCE, phone_topics)
            self.book.licence.remove()
            phone.merge(self.book.changes_since())
            self.assertFalse(phone.licence.has(Feature.GAMES))
        finally:
            phone.close()

    def test_a_forged_key_arriving_by_sync_unlocks_nothing(self) -> None:
        forger, _ = new_signing_key()
        for value in [key(private=forger), "x" * 300, "NGU1-'; DROP TABLE settings; --"]:
            with self.subTest(value=value[:20]):
                change = Change(SETTING, LICENCE_KEY, "9999-01-01T00:00:00Z", {"value": value})
                self.book.merge([change])
                self.assertIsNone(self.book.licence.current())
                self.assertEqual(self.book.licence.locked(), frozenset(Feature))


if __name__ == "__main__":
    unittest.main()
