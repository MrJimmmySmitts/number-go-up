"""Tests for secrets: each one's check, finding them once, keeping them, syncing them."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

from checks import in_the_daytime

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.progress import Outcome
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.rewards import secret_reward
from numbergoup.domain.secrets import BY_KEY, SECRETS, Facts, Piece, met
from numbergoup.domain.skills import Skill
from numbergoup.domain.usage import CLICKS, KEYS, MINUTES
from numbergoup.domain.words import words_in
from numbergoup.pocket.records import secret_sections
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.storage.schema import SCHEMA_VERSION
from numbergoup.sync.changes import Change
from numbergoup.wording.moments import Coins, Showing, moment_of
from numbergoup.wording.secrets import UNKNOWN, found_text, secret_tiles

THURSDAY = date(2026, 12, 17)
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "schema_v19.sql"


def wrote(*texts: str, day: date | None = THURSDAY) -> Facts:
    return Facts(pieces=tuple(Piece(day, text, tuple(words_in(text))) for text in texts))


def done(*times: datetime) -> Facts:
    return Facts(logged=times)


def at(month: int, day: int, hour: int = 12, minute: int = 0, year: int = 2026) -> datetime:
    return datetime(year, month, day, hour, minute)


class SecretCheckTests(unittest.TestCase):
    """Each secret is met by what it says, and not by what's nearly it."""

    def check(self, key: str, meets: Facts, misses: Facts) -> None:
        self.assertIn(key, met(meets), key)
        self.assertNotIn(key, met(misses), key)

    def test_every_secret_has_its_own_key_and_words(self) -> None:
        self.assertEqual(len(BY_KEY), len(SECRETS))
        for secret in SECRETS:
            self.assertTrue(secret.name and secret.told.endswith("."), secret.key)
            self.assertLessEqual(len(secret.key), 40, "the table's limit")
        self.assertEqual(met(Facts()), frozenset(), "nothing done, nothing found")

    def test_writing(self) -> None:
        self.check("banana", wrote("banana " * 6, "Banana! " * 4), wrote("banana " * 9, "bananas"))
        self.check("palindrome", wrote("a racecar went by"), wrote("a race car, a deed"))
        self.check("pangram", wrote("The quick brown fox jumps over the lazy dog"),
                   wrote("The quick brown fox jumps over the dog"))  # fmt: skip
        self.check("shouting", wrote("WHERE ARE MY KEYS"), wrote("WHERE ARE my keys", "OK GO"))
        self.check("polyglot", wrote("I went to the shop and it was closed",
                                     "Je suis allé au marché avec le chien",
                                     "Ich bin mit dem Hund in die Stadt gegangen"),
                   wrote("I went to the shop and it was closed",
                         "Je suis allé au marché avec le chien"))  # fmt: skip
        self.check("sesquipedalian", wrote("incomprehensibilities abound"),
                   wrote("incomprehensible", "a" * 25))  # fmt: skip
        self.check("hello_world", wrote("Hello, World!"), wrote("hello there, world"))
        self.check("emoji", wrote("great day 🎉"), wrote("great day :)"))
        self.check("deep_thought", wrote("the answer is 42"), wrote("421 steps, 4.2 km, 142"))
        self.check("philosopher", wrote("why? " * 10), wrote("why " * 9, "whyever"))
        self.check("novelist", wrote("word " * 50_000), wrote("word " * 49_999))

    def test_days_and_echoes(self) -> None:
        self.check("halloween", wrote("boo", day=date(2026, 10, 31)), wrote("boo", day=None))
        dog = ("walk", "the", "dog")
        apart = (Piece(THURSDAY, "walk the dog", dog), Piece(THURSDAY, "banana", ("banana",)),
                 Piece(THURSDAY, "banana", ("banana",)),
                 Piece(THURSDAY - timedelta(days=1), "walk the dog", dog),
                 Piece(None, "walk the dog", dog), Piece(None, "walk the dog", dog))  # fmt: skip
        self.check("echo", wrote("Walk the dog", "walk the dog "), Facts(pieces=apart))

    def test_when_tasks_are_done(self) -> None:
        self.check("night_shift", done(at(5, 1, 3, 59)), done(at(5, 1, 2, 59), at(5, 1, 4)))
        self.check("larks", done(*(at(5, n, 6, 30) for n in range(1, 6))),
                   done(*(at(5, n, 6, 30) for n in range(1, 5)), at(5, 9, 3)))  # fmt: skip
        self.check("weekend", done(*(at(12, 19, hour) for hour in range(10))),
                   done(*(at(12, 18, hour) for hour in range(10))))  # Sat, Fri  # fmt: skip
        self.check("leap", done(at(2, 29, year=2028)), done(at(2, 28), at(3, 1)))
        self.check("new_year", done(at(1, 1)), done(at(12, 31)))
        self.check("palindrome_day", done(at(3, 2, year=2030)), done(at(12, 2)))  # 20300302
        self.check("pi_day", done(at(3, 14, 13, 59)), done(at(3, 14, 13, 58), at(3, 14, 1, 59)))
        self.check("midnight_oil", Facts(journal_times=(at(5, 1, 3, 30),)),
                   Facts(journal_times=(at(5, 1, 4),)))  # fmt: skip

    def test_the_app_and_the_character(self) -> None:
        def day(counter: str, count: int) -> Facts:
            return Facts(usage_days={THURSDAY: {counter: count}})

        self.check("click_happy", day(CLICKS, 500), day(CLICKS, 499))
        self.check("keyboard_warrior", day(KEYS, 5_000), day(KEYS, 4_999))
        self.check("marathon", day(MINUTES, 42), day(MINUTES, 41))
        self.check("double_life", Facts(devices=2), Facts(devices=1))
        self.check("lucky_sevens", Facts(xp=7_777), Facts(xp=7_776))


class DiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / DATABASE_NAME
        self.book = Book(Database(self.path), clock=lambda: THURSDAY, local_now=in_the_daytime)
        self.addCleanup(lambda: self.book.close())

    def test_a_secret_is_found_once_and_announced(self) -> None:
        for _ in range(9):
            self.book.journal.add(THURSDAY, "banana")
        self.assertIsNone(self.book.secrets.discover())
        self.book.journal.add(THURSDAY, "banana")
        found = self.book.secrets.discover()
        assert found is not None
        self.assertEqual(found.secrets, ("Banana Republic: You wrote banana 10 times.",))
        self.assertTrue(found.celebrated)
        self.assertIsNone(self.book.secrets.discover(), "once")
        self.book.journal.add(THURSDAY, "another")
        self.assertIsNone(self.book.secrets.discover(), "still once")
        self.assertEqual(self.book.secrets.found(), {BY_KEY["banana"]: THURSDAY})

    def test_a_writing_secret_isn_t_announced_again_while_the_writing_stays_the_same(
        self,
    ) -> None:
        # The minute's look and the clicks change the counts, not the writing: once found,
        # the palindrome must stay quiet until (and after) the writing changes.
        self.book.journal.add(THURSDAY, "we saw a racecar")
        found = self.book.secrets.discover()
        assert found is not None
        self.assertEqual(found.secrets, ("Was It a Rat I Saw: You wrote a palindrome.",))
        for minute in range(3):
            self.book.usage.count(MINUTES)
            self.assertIsNone(self.book.secrets.discover(), f"minute {minute}")
        self.book.usage.count(CLICKS)
        self.assertIsNone(self.book.secrets.discover(), "a click")
        self.book.journal.add(THURSDAY, "and more")
        self.assertIsNone(self.book.secrets.discover(), "new writing")
        self.assertEqual(self.book.progress.rewards.paid(), [secret_reward("palindrome")])

    def test_finding_one_tells_records_at_once(self) -> None:
        topics: list[str] = []
        self.book.subscribe(topics.append)
        for _ in range(10):
            self.book.journal.add(THURSDAY, "banana")
        topics.clear()
        self.book.secrets.discover()
        self.assertEqual(topics, ["secrets", "tasks"], "and the XP and coin it paid")
        self.book.secrets.discover()
        self.assertEqual(topics, ["secrets", "tasks"], "nothing new, nothing said")

    def test_found_stays_found(self) -> None:
        bullets = [self.book.journal.add(THURSDAY, "banana") for _ in range(10)]
        self.book.secrets.discover()
        for bullet in bullets:
            self.book.journal.delete(bullet.id)
        self.book.close()
        self.book = Book(Database(self.path), clock=lambda: THURSDAY, local_now=in_the_daytime)
        self.assertIn(BY_KEY["banana"], self.book.secrets.found())

    def test_tasks_xp_and_the_app_count_too(self) -> None:
        task = self.book.tasks.add("Stretch", Rarity.COMMON, (Skill.STRENGTH,))
        with mock.patch("numbergoup.service.secrets.TallyStore.logged_times",
                        return_value=[at(3, 14, 13, 59)]):  # fmt: skip
            self.book.tasks.log(task.id)
            found = self.book.secrets.discover()
        assert found is not None
        self.assertEqual(found.secrets, ("Pi Day: You finished a task at 1:59 pm on 14 March.",))
        self.book.usage.count(MINUTES, 42)
        found = self.book.secrets.discover()
        assert found is not None
        self.assertIn("Marathon", found.secrets[0])

    def test_a_task_finished_at_half_past_three_finds_night_shift(self) -> None:
        night = Path(self._dir.name) / "night"
        night.mkdir()
        book = Book(
            Database(night / DATABASE_NAME),
            clock=lambda: THURSDAY,
            local_now=lambda: datetime(2026, 12, 17, 3, 30),
        )
        self.addCleanup(book.close)
        task = book.tasks.add("Feed the baby", Rarity.COMMON, (Skill.WISDOM,))
        book.tasks.log(task.id)
        found = book.secrets.discover()
        assert found is not None
        self.assertEqual(
            found.secrets, ("Night Shift: You finished a task between 3 and 4 in the morning.",)
        )

    def test_a_secret_pops_up_and_stays(self) -> None:
        moment = moment_of(Outcome(0, 0, 0, None, [], secrets=("Echo: You wrote it twice.",)))
        self.assertEqual(moment.headings, ("SECRET FOUND",))
        self.assertEqual(moment.lines, ("Echo: You wrote it twice.",))
        self.assertEqual((moment.showing, moment.coins), (Showing.LASTING, Coins.SHOWER))

    def test_records_shows_question_marks_until_found(self) -> None:
        tiles = secret_tiles({}, THURSDAY)
        self.assertEqual(len(tiles), len(SECRETS))
        self.assertTrue(all(tile.title == UNKNOWN for tile in tiles))
        for _ in range(10):
            self.book.journal.add(THURSDAY, "banana")
        self.book.secrets.discover()
        [section] = secret_sections(self.book)
        self.assertEqual(section.heading, found_text(1))
        self.assertIn(f"1 OF {len(SECRETS)}", section.heading)
        self.assertEqual(section.lines[0], ("Banana Republic",
                                            "You wrote banana 10 times.  ·  today"))  # fmt: skip
        self.assertTrue(all(line == (UNKNOWN, "Not found yet") for line in section.lines[1:]))


class SecretSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        root = Path(self._dir.name)
        self.books = []
        for name in ("desktop", "phone"):
            (root / name).mkdir()
            book = Book(
                Database(root / name / DATABASE_NAME),
                clock=lambda: THURSDAY,
                local_now=in_the_daytime,
            )
            self.addCleanup(book.close)
            self.books.append(book)

    def test_one_found_elsewhere_comes_in_found_and_isn_t_announced_again(self) -> None:
        desktop, phone = self.books
        for _ in range(10):
            desktop.journal.add(THURSDAY, "banana")
        self.assertIsNotNone(desktop.secrets.discover())
        phone.merge(desktop.changes_since())
        self.assertIn(BY_KEY["banana"], phone.secrets.found())
        self.assertIsNone(phone.secrets.discover(), "it was found on the desktop")

    def test_found_on_both_is_one_secret(self) -> None:
        desktop, phone = self.books
        for book in self.books:
            for _ in range(10):
                book.journal.add(THURSDAY, "banana")
            book.secrets.discover()
        phone.merge(desktop.changes_since())
        desktop.merge(phone.changes_since())
        for book in self.books:
            self.assertEqual([secret.key for secret in book.secrets.found()], ["banana"])

    def test_two_devices_find_double_life(self) -> None:
        desktop, phone = self.books
        desktop.usage.count(CLICKS)
        desktop.usage.save()  # (within the minute)
        phone.usage.count(CLICKS)
        desktop.merge(phone.changes_since())
        found = desktop.secrets.discover()
        assert found is not None
        self.assertIn("Double Life", found.secrets[0])

    def test_forged_and_unknown_secrets_are_refused_or_harmless(self) -> None:
        desktop, phone = self.books
        stamp = "9" * 13 + "-0000-" + phone.device
        row = {"key": "banana", "found_on": THURSDAY.isoformat(), "created_at": "x",
               "updated_at": "x"}  # fmt: skip
        forged = [
            Change("secret", "secret-pi_day", stamp, row),  # not named after its key
            Change("secret", "secret-banana", stamp, {**row, "found_on": "someday"}),
            Change("secret", "secret-" + "k" * 50, stamp, {**row, "key": "k" * 50}),
            Change(
                "secret",
                "secret-'; DROP TABLE secrets; --",
                stamp,
                {**row, "key": "'; DROP TABLE secrets; --"},
            ),
        ]
        result = desktop.merge(forged)
        self.assertEqual(result.rejected, 3)
        self.assertEqual(desktop.secrets.found(), {}, "an unknown key is never shown")
        self.assertIsNone(desktop.secrets.discover())


class UpgradeTests(unittest.TestCase):
    def test_a_schema_19_profile_opens_and_finds_what_it_had_done(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / DATABASE_NAME
            raw = sqlite3.connect(path)
            raw.executescript(FIXTURE.read_text(encoding="utf-8"))
            raw.close()
            database = Database(path)
            book = Book(database, clock=lambda: THURSDAY, local_now=in_the_daytime)
            try:
                version = database.connection.execute("PRAGMA user_version").fetchone()[0]
                self.assertEqual(version, SCHEMA_VERSION)
                found = book.secrets.discover()
                assert found is not None
                self.assertIn("Banana Republic", found.secrets[0])
                self.assertEqual(book.usage.totals()[CLICKS], 3)
            finally:
                book.close()


class PhoneTests(unittest.TestCase):
    def test_a_change_s_secret_waits_for_the_tap_then_is_announced(self) -> None:
        from numbergoup.ui_mobile.views.app_parts.counting import PhoneCounter

        companion = mock.MagicMock()
        found = Outcome(0, 0, 0, None, [], secrets=("Echo: You wrote it twice.",))
        companion.take_found.return_value = [found]
        announced: list[object] = []
        PhoneCounter(companion, announced.append).announce_found()
        self.assertEqual(announced, [found])


class DesktopTests(unittest.TestCase):
    def test_a_change_looks_for_secrets_a_moment_later(self) -> None:
        try:
            from PySide6.QtTest import QTest
            from PySide6.QtWidgets import QWidget
            from qt_fakes import qt_app

            from numbergoup.ui_qt.main_window.counting import LOOK_AFTER_MS, UsageCounter
        except ImportError:  # (no Qt here)
            self.skipTest("PySide6 isn't installed")
        qt_app()  # the shared one: one made here is destroyed at once, with its screens
        window = QWidget()
        self.addCleanup(window.deleteLater)
        found = Outcome(0, 0, 0, None, [], secrets=("Echo: You wrote it twice.",))
        shown: list[Outcome] = []
        discover = mock.MagicMock(return_value=found)
        counter = UsageCounter(window, mock.MagicMock(), lambda *a: shown.append(a[2]), discover)
        window.show()
        counter.changed()
        counter.changed()  # a burst of changes is looked at once
        QTest.qWait(LOOK_AFTER_MS + 300)
        self.assertEqual(discover.call_count, 1)
        self.assertEqual(shown, [found])
        window.close()

    def test_a_palindrome_pops_up_once_however_often_it_s_looked_for(self) -> None:
        try:
            from PySide6.QtTest import QTest
            from PySide6.QtWidgets import QWidget
            from qt_fakes import qt_app

            from numbergoup.ui_qt.main_window.counting import LOOK_AFTER_MS, UsageCounter
        except ImportError:  # (no Qt here)
            self.skipTest("PySide6 isn't installed")
        qt_app()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        book = Book(
            Database(Path(folder.name) / DATABASE_NAME),
            clock=lambda: THURSDAY,
            local_now=in_the_daytime,
        )
        self.addCleanup(book.close)
        window = QWidget()
        self.addCleanup(window.deleteLater)
        shown: list[Outcome] = []
        counter = UsageCounter(
            window, book.usage, lambda *a: shown.append(a[2]), book.secrets.discover
        )
        window.show()
        book.journal.add(THURSDAY, "we saw a racecar")
        for _ in range(3):  # the change, then the minutes and clicks after it
            counter.changed()
            QTest.qWait(LOOK_AFTER_MS + 100)
            book.usage.count(MINUTES)
        self.assertEqual([outcome.secrets for outcome in shown],
                         [("Was It a Rat I Saw: You wrote a palindrome.",)])  # fmt: skip
        window.close()


if __name__ == "__main__":
    unittest.main()
