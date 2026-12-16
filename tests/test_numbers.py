"""Tests for Records' Numbers: words written, when things get done, the all-time totals."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing

from checks import import_quest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.hours import DAY_WALKER, EARLY_BIRD, NIGHT_OWL, hour_text, hours_of
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.words import WordStats, is_real, language_of, stats_of, words_in
from numbergoup.games.cabinets import Cabinet
from numbergoup.pocket.records import number_sections
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.wording import numbers as words

THURSDAY = date(2026, 12, 10)


def word_stats(texts: list[str]) -> WordStats:
    return stats_of((text, words_in(text)) for text in texts)


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute)


class WordTests(unittest.TestCase):
    def test_words_keep_their_apostrophes_and_lose_case_digits_and_marks(self) -> None:
        self.assertEqual(words_in("Don’t STOP, 42 times! well-known"),
                         ["don't", "stop", "times", "well", "known"])  # fmt: skip

    def test_a_real_word(self) -> None:
        for word in ("banana", "queueing", "don't", "café"):
            self.assertTrue(is_real(word), word)
        for word in ("aaaargh", "brrr", "x" * 46, "привет", "nth", ""):
            self.assertFalse(is_real(word), word)

    def test_languages_from_scripts_and_everyday_words(self) -> None:
        self.assertEqual(language_of("I went to the shop and it was shut"), "English")
        self.assertEqual(language_of("Hoy fui al mercado pero estaba cerrado"), "Spanish")
        self.assertEqual(language_of("Le chat est sur la table avec une souris"), "French")
        self.assertEqual(language_of("Ich bin heute nicht da und du"), "German")
        self.assertEqual(
            language_of("こんにちは世界"), "Japanese", "kana makes the kanji Japanese"
        )
        self.assertEqual(language_of("你好世界"), "Chinese")
        self.assertEqual(language_of("Привет мир"), "Cyrillic")
        self.assertEqual(language_of("안녕하세요"), "Korean")
        self.assertIsNone(language_of("die"), "one everyday word is too few to tell")
        self.assertIsNone(language_of("banana banana"))

    def test_word_stats(self) -> None:
        stats = word_stats([
            "The cat and the dog went to the beach",
            "Banana bread, banana smoothie, banana everything. Aaaargh!",
            "Supercalifragilisticexpialidocious",
            "Hoy fui al mercado pero estaba muy cerrado",
        ])  # fmt: skip
        self.assertEqual(stats.total, 25)
        self.assertEqual(stats.favourite, ("banana", 3), "the everyday 'the' doesn't count")
        self.assertEqual(stats.longest, "supercalifragilisticexpialidocious")
        self.assertEqual(stats.most_vowels, "supercalifragilisticexpialidocious")
        self.assertEqual(stats.languages, ("English", "Spanish"))
        self.assertEqual(stats.longest_piece, 9)
        self.assertEqual(word_stats([]).favourite, None)


class HoursTests(unittest.TestCase):
    def test_nothing_yet(self) -> None:
        self.assertEqual(hours_of([]).kind, "")

    def test_early_bird_night_owl_and_day_walker(self) -> None:
        self.assertEqual(hours_of([at(1, 6), at(2, 7), at(3, 12)]).kind, EARLY_BIRD)
        self.assertEqual(hours_of([at(1, 23), at(2, 1), at(3, 12)]).kind, NIGHT_OWL)
        self.assertEqual(hours_of([at(1, 10), at(2, 14), at(3, 16), at(4, 6)]).kind,
                         EARLY_BIRD, "a quarter early is enough")  # fmt: skip
        self.assertEqual(hours_of([at(1, 10), at(2, 14), at(3, 16), at(4, 15), at(5, 6)]).kind,
                         DAY_WALKER)  # fmt: skip
        self.assertEqual(hours_of([at(1, 6), at(2, 23), at(3, 12)]).kind, DAY_WALKER, "a tie")

    def test_the_night_runs_past_midnight(self) -> None:
        hours = hours_of([at(1, 5, 30), at(2, 23, 50), at(3, 1, 15), at(4, 12)])
        self.assertEqual(hours.earliest, at(1, 5, 30))
        self.assertEqual(hours.latest, at(3, 1, 15), "1:15 am is later than 11:50 pm")

    def test_favourite_hour_and_busiest_weekday(self) -> None:
        hours = hours_of([at(10, 9), at(10, 9, 30), at(11, 18), at(17, 9)])
        self.assertEqual(hours.favourite_hour, 9)
        self.assertEqual(hours.busiest_weekday, "Thursday")

    def test_hours_as_said(self) -> None:
        self.assertEqual([hour_text(h) for h in (0, 9, 12, 19)],
                         ["midnight", "9 am", "noon", "7 pm"])  # fmt: skip


class BookNumbersTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.database = Database(Path(self._dir.name) / "book.db")
        self.addCleanup(self.database.close)
        self.book = Book(self.database, clock=lambda: THURSDAY)

    def test_nothing_yet(self) -> None:
        numbers = self.book.numbers.numbers()
        self.assertEqual((numbers.words.total, numbers.hours.tasks), (0, 0))
        sections = number_sections(self.book)
        self.assertEqual(
            [s.heading for s in sections],
            [words.WORDS, words.HOURS, words.IN_THE_APP, words.TOTALS],
        )
        self.assertEqual(sections[0].empty, words.NO_WORDS)
        self.assertEqual(sections[0].lines, ())

    def test_every_kind_of_writing_counts(self) -> None:
        yesterday = THURSDAY - timedelta(days=1)
        self.book.journal.add(THURSDAY, "one two three")
        self.book.journal.add(yesterday, "four five")
        self.book.calendar.add_note(yesterday, "six seven")
        self.book.notes.save(None, "Shopping", ["eggs", "milk"], NoteColour.BLUE)
        state = import_quest(self.book.quest_board, "# Q\n\n- [ ] Step\n")
        self.book.quest_board.set_notes(state.steps[0].id, "ask Sam")
        numbers = self.book.numbers.numbers()
        self.assertEqual(numbers.words.total, 3 + 2 + 2 + 3 + 2)
        self.assertEqual((numbers.best_day_words, numbers.best_day_words_date), (4, yesterday))
        self.assertEqual(numbers.counts["journal"], 2)
        self.assertEqual(numbers.counts["notes"], 1)
        self.assertEqual(numbers.counts["days"], 2)

    def test_an_edit_is_counted_at_once(self) -> None:
        entry = self.book.journal.add(THURSDAY, "short")
        self.assertEqual(self.book.numbers.numbers().words.total, 1)
        self.book.journal.update(entry.id, "a little longer now")
        self.assertEqual(self.book.numbers.numbers().words.total, 4)

    def test_tasks_games_and_damaged_rows(self) -> None:
        self.book.notes.save(None, "Shopping", ["eggs"], NoteColour.BLUE)
        self.book.arcade.finish(Cabinet.SNAKE, 10, "classic", 125.0)
        with self.database.transaction() as connection:
            connection.execute("UPDATE notes SET body = 'not json'")
            connection.execute(
                "INSERT INTO logs (task_id, day, logged_at) VALUES (1, ?, 'not a time')",
                (THURSDAY.isoformat(),),
            )
        numbers = self.book.numbers.numbers()
        self.assertEqual(numbers.counts["games"], 1)
        self.assertEqual(numbers.counts["game_seconds"], 125)
        self.assertEqual(numbers.hours.tasks, 0, "an unreadable time is left out")
        self.assertEqual(numbers.words.total, 1, "a damaged note keeps its title")
        totals = dict(line for line in number_sections(self.book)[-1].lines)
        self.assertEqual(totals["Side quests"], "1 game  ·  2 min played")

    def test_the_tiles_read_well(self) -> None:
        self.book.journal.add(THURSDAY, "Banana banana banana supercalifragilisticexpialidocious")
        lines = dict(number_sections(self.book)[0].lines)
        self.assertEqual(lines["Favourite word"], "banana  ·  used 3 times")
        self.assertEqual(lines["Longest word"],
                         "supercalifragilisticexpialidocious  ·  34 letters")  # fmt: skip
        self.assertEqual(lines["Languages"], "0 written  ·  none yet")
        self.assertEqual(lines["Most in a day"], "4 words  ·  today")
        self.assertEqual(lines["Words written"], "4 words  ·  2 different")


if __name__ == "__main__":
    unittest.main()
