"""Tests for unlinked phones: turned away, listed by name, and let sync again."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.clock import new_device_id
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.settings import UNLINKED_DEVICES, UNLINKED_NAMES, is_shared
from numbergoup.service.book import Book
from numbergoup.service.turned_away import UnlinkedPhone
from numbergoup.storage.database import Database

TODAY = date(2026, 12, 13)


class TurnedAwayTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name) / DATABASE_NAME
        self.book = Book(Database(self.path), clock=lambda: TODAY)
        self.phone = new_device_id()

    def tearDown(self) -> None:
        self.book.close()
        self._dir.cleanup()

    def reopen(self) -> None:
        self.book.close()
        self.book = Book(Database(self.path), clock=lambda: TODAY)

    def test_an_unlinked_phone_is_listed_by_name_and_turned_away(self) -> None:
        self.book.record_sent(self.phone, "Pixel", "")
        self.book.unlink(self.phone, "Pixel")
        self.reopen()
        self.assertEqual(self.book.linked_devices(), [])
        self.assertIn(self.phone, self.book.unlinked_devices())
        self.assertEqual(self.book.unlinked_phones(), [UnlinkedPhone(self.phone, "Pixel")])

    def test_letting_it_sync_again_stops_turning_it_away(self) -> None:
        other = new_device_id()
        self.book.unlink(self.phone, "Pixel")
        self.book.unlink(other, "Tablet")
        self.book.relink(self.phone)
        self.reopen()
        self.assertEqual(self.book.unlinked_devices(), {other})
        self.assertEqual(self.book.unlinked_phones(), [UnlinkedPhone(other, "Tablet")])

    def test_a_list_from_before_names_were_kept_still_works(self) -> None:
        self.book.set_setting(UNLINKED_DEVICES, [self.phone])  # how older versions kept it
        self.assertEqual(self.book.unlinked_phones(), [UnlinkedPhone(self.phone, "")])
        self.book.relink(self.phone)
        self.assertEqual(self.book.unlinked_devices(), set())

    def test_damaged_settings_are_ignored(self) -> None:
        self.book.set_setting(UNLINKED_DEVICES, [self.phone, 7, None, "short"])
        self.book.set_setting(UNLINKED_NAMES, ["not", "a", "map"])
        self.assertEqual(self.book.unlinked_phones(), [UnlinkedPhone(self.phone, "")])

    def test_the_list_stays_on_this_device(self) -> None:
        self.assertFalse(is_shared(UNLINKED_DEVICES))
        self.assertFalse(is_shared(UNLINKED_NAMES))


if __name__ == "__main__":
    unittest.main()
