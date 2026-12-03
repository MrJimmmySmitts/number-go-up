"""Tests for the Observatory and the Taproom's blessings: rules, services and syncing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup.domain.errors import UserError
from numbergoup.domain.skills import Skill
from numbergoup.games import taproom
from numbergoup.games.ledger import Entry
from numbergoup.games.observatory import (
    CHART,
    EDGE,
    FIELD_GAP,
    FIELD_STARS,
    GAME,
    LINE_GAP,
    Constellation,
    Observatory,
    Tracing,
    blessing_hours,
    blessing_rate,
    build,
    line,
    sky_for,
    why_not_chart,
)
from numbergoup.games.taproom import Tier
from numbergoup.service.book import Book
from numbergoup.service.hub import TOPIC_TAPROOM
from numbergoup.service.observatory import NOT_DONE
from numbergoup.storage.database import Database

START = datetime(2026, 12, 3, 8, 0, tzinfo=UTC)


def at(hours: float) -> datetime:
    return START + timedelta(hours=hours)


def chart(hours: float, key: object = "tankard", uid: str = "") -> Entry:
    return Entry(GAME, CHART, at(hours), {"constellation": key}, uid)


def traced(constellation: Constellation) -> Tracing:
    tracing = Tracing(constellation)
    for a, b in constellation.lines:
        tracing.join(b, a)  # either way round
    return tracing


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return float(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)


class ConstellationTests(unittest.TestCase):
    def test_every_figure_is_sound(self) -> None:
        for constellation in Constellation:
            with self.subTest(constellation.key):
                stars = len(constellation.stars)
                ends = {star for pair in constellation.lines for star in pair}
                self.assertEqual(ends, set(range(stars)), "every star is used, none missing")
                lines = {line(a, b) for a, b in constellation.lines}
                self.assertEqual(len(lines), len(constellation.lines), "no line twice")
                self.assertTrue(all(a != b for a, b in lines))
        self.assertEqual(
            [c.spirit for c in Constellation], sorted(c.spirit for c in Constellation)
        )
        self.assertIs(Constellation.from_key("fox"), Constellation.FOX)
        self.assertIsNone(Constellation.from_key("teapot"))

    def test_blessings(self) -> None:
        self.assertEqual(Constellation.TANKARD.blessing, "+0.5 coin an hour")
        self.assertEqual(Constellation.LANTERN.blessing, "takings pile up for 1 more hour")
        self.assertEqual(Constellation.SHIP.blessing, "takings pile up for 2 more hours")
        some = (Constellation.TANKARD, Constellation.LANTERN, Constellation.FOX)
        self.assertEqual((blessing_rate(some), blessing_hours(some)), (1.5, 1))
        everything = tuple(Constellation)
        self.assertEqual((blessing_rate(everything), blessing_hours(everything)), (5.5, 6))

    def test_the_sky_hides_each_figure_among_stray_stars(self) -> None:
        for constellation in Constellation:
            with self.subTest(constellation.key):
                sky = sky_for(constellation)
                figure = constellation.stars
                self.assertEqual(sky[: len(figure)], figure)
                self.assertEqual(len(sky), len(figure) + FIELD_STARS)
                self.assertEqual(sky, sky_for(constellation), "the same sky every time")
                for star in sky[len(figure) :]:
                    self.assertTrue(all(EDGE <= v <= 1 - EDGE for v in star))
                    self.assertTrue(all(distance(star, s) >= FIELD_GAP for s in figure))
        self.assertGreaterEqual(LINE_GAP, 0.0)


class TracingTests(unittest.TestCase):
    def test_lines_that_belong_stay_and_others_dont(self) -> None:
        tracing = Tracing(Constellation.HARP)
        self.assertEqual(len(tracing.needed), 5)
        self.assertFalse(tracing.join(0, 2), "not one of the Harp's lines")
        self.assertFalse(tracing.join(0, 9), "a stray star")
        self.assertTrue(tracing.join(1, 0))
        self.assertTrue(tracing.join(0, 1), "drawing it again does no harm")
        self.assertEqual(tracing.drawn, {(0, 1)})
        self.assertFalse(tracing.done)
        for a, b in Constellation.HARP.lines:
            tracing.join(a, b)
        self.assertTrue(tracing.done)
        self.assertTrue(traced(Constellation.DRAGON).done)


class RuleTests(unittest.TestCase):
    def test_the_first_chart_of_each_counts(self) -> None:
        observatory = build(
            [
                chart(1.5, "fox", "b"),
                chart(1, "tankard", "a"),
                chart(30, "tankard", "c"),  # charted again elsewhere: the first counts
                chart(2, "teapot"),  # unknown
                Entry(GAME, "gaze", at(3), {"constellation": "owl"}),  # unknown action
                Entry("library", CHART, at(4), {"constellation": "owl"}),  # another game
            ]
        )
        self.assertEqual(list(observatory.charted), [Constellation.TANKARD, Constellation.FOX])
        self.assertEqual(observatory.charted[Constellation.TANKARD], at(1))
        self.assertEqual((observatory.rate, observatory.hours), (1.5, 0))
        self.assertEqual(observatory.charted_on(at(1).astimezone().date()), 2)
        self.assertEqual(Observatory().charted_on(START.date()), 0)

    def test_why_a_constellation_cant_be_charted(self) -> None:
        today = START.astimezone().date()
        empty = Observatory()
        self.assertIsNone(why_not_chart(empty, Constellation.TANKARD, 1, today))
        self.assertIn("Spirit level 7", why_not_chart(empty, Constellation.FOX, 6, today) or "")
        one = build([chart(0)])
        self.assertIn("already", why_not_chart(one, Constellation.TANKARD, 1, today) or "")
        tonight = why_not_chart(one, Constellation.LANTERN, 1, today) or ""
        self.assertIn("tomorrow", tonight)
        tomorrow = today + timedelta(days=1)
        self.assertIsNone(why_not_chart(one, Constellation.LANTERN, 1, tomorrow))


class BlessingRuleTests(unittest.TestCase):
    def test_blessings_raise_the_rate_and_the_cap(self) -> None:
        plain = taproom.takings_rate(Tier.INN)
        blessed = taproom.takings_rate(Tier.INN, (), 1.5)
        self.assertAlmostEqual(blessed - plain, 1.5 * Tier.INN.multiplier)
        self.assertEqual(taproom.build([]).waiting(at(0), 1.0, 3), 0, "nothing founded yet")
        self.assertIsNone(taproom.build([]).full_at(3))
        opened = taproom.Taproom(START, 0, 0, None)
        late = at(100)
        self.assertEqual(opened.waiting(late, 1.0), taproom.CAP_HOURS)
        self.assertEqual(opened.waiting(late, 1.0, 3), taproom.CAP_HOURS + 3)
        self.assertEqual(opened.full_at(2), at(taproom.CAP_HOURS + 2))


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.now = START
        self.book = self.open("a.db")
        self.addCleanup(self.book.close)

    def open(self, name: str) -> Book:
        return Book(Database(Path(self._dir.name) / name), now=lambda: self.now)

    def test_the_observatory_is_open_from_the_start(self) -> None:
        self.book.observatory.chart(traced(Constellation.TANKARD))
        self.assertEqual(self.book.observatory.state().charted, 1)

    def test_spirit_reveals_the_sky(self) -> None:
        state = self.book.observatory.state()
        spirit = self.book.progress.skills()[Skill.SPIRIT].level
        self.assertEqual(state.spirit_level, spirit)
        for item in state.constellations:
            self.assertEqual(item.hidden is None, spirit >= item.constellation.spirit)
        self.assertIn("Spirit level 15", state.constellations[-1].hidden or "")
        with self.assertRaisesRegex(UserError, "Spirit level 15"):
            self.book.observatory.trace(Constellation.DRAGON)
        tracing = self.book.observatory.trace(Constellation.TANKARD)
        self.assertEqual((tracing.constellation, tracing.drawn), (Constellation.TANKARD, set()))

    def test_one_finished_constellation_is_charted_a_night(self) -> None:
        topics: list[str] = []
        self.book.subscribe(topics.append)
        before = self.book.taproom.state()
        half = Tracing(Constellation.TANKARD)
        half.join(0, 1)
        with self.assertRaisesRegex(UserError, NOT_DONE):
            self.book.observatory.chart(half)
        charted = self.book.observatory.chart(traced(Constellation.TANKARD))
        self.assertIs(charted, Constellation.TANKARD)
        self.assertEqual(topics, [TOPIC_TAPROOM])
        state = self.book.observatory.state()
        self.assertEqual((state.charted, state.charted_tonight), (1, True))
        with self.assertRaisesRegex(UserError, "already"):
            self.book.observatory.chart(traced(Constellation.TANKARD))
        with self.assertRaisesRegex(UserError, "tomorrow"):
            self.book.observatory.chart(traced(Constellation.LANTERN))
        after = self.book.taproom.state()
        self.assertEqual(after.blessing_rate, 0.5)
        self.assertAlmostEqual(
            after.rate, before.rate + 0.5 * after.tier.multiplier * (1 + after.kitchen_bonus)
        )
        self.now += timedelta(days=1)
        self.assertFalse(self.book.observatory.state().charted_tonight)
        self.book.observatory.chart(traced(Constellation.LANTERN))
        later = self.book.taproom.state()
        self.assertEqual((later.blessing_hours, later.cap_hours), (1, after.cap_hours + 1))
        self.assertEqual(later.cap, int(later.cap_hours * later.rate))

    def test_blessed_hours_let_more_takings_wait(self) -> None:
        self.book.taproom.state()  # the Taproom opens, and its takings start filling
        self.book.observatory.chart(traced(Constellation.LANTERN))
        self.now += timedelta(hours=100)
        state = self.book.taproom.state()
        self.assertEqual(state.waiting, state.cap)
        self.assertEqual(state.cap, int((taproom.CAP_HOURS + 1) * state.rate))
        self.book.taproom.collect()
        self.assertEqual(self.book.taproom.state().waiting, 0)

    def test_the_star_chart_syncs(self) -> None:
        phone = self.open("b.db")
        self.addCleanup(phone.close)
        self.book.observatory.chart(traced(Constellation.TANKARD))
        phone.merge(self.book.changes_since())
        self.assertEqual(phone.taproom.state().blessing_rate, 0.5)
        self.now += timedelta(days=1)
        phone.observatory.chart(traced(Constellation.LANTERN))
        self.book.merge(phone.changes_since())
        self.assertEqual(self.book.observatory.state().charted, 2)
        self.assertEqual(self.book.taproom.state().blessing_hours, 1)


if __name__ == "__main__":
    unittest.main()
