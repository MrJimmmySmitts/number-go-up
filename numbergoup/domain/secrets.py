"""Secrets: things done that the app never mentions until they're found (no toolkit).

Each :class:`Secret` is a check over :class:`Facts`, gathered from what syncs (the
writing, when tasks were done and journal bullets written, what's done in the app), so
both devices find the same ones. Once found a secret stays found (it's kept, see
:mod:`numbergoup.storage.secrets`), even if what found it is later deleted. Until then,
Records shows only ``???``: what a secret is for is part of the surprise.
"""

from __future__ import annotations

import re
import string
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime

from numbergoup.domain.usage import CLICKS, KEYS, MINUTES
from numbergoup.domain.words import is_real, language_of


@dataclass(frozen=True)
class Piece:
    """One bit of your own writing: the day it's filed under (if it has one), and its words."""

    day: date | None
    text: str
    words: tuple[str, ...]


@dataclass(frozen=True)
class Facts:
    """What secrets are checked against."""

    pieces: tuple[Piece, ...] = ()
    journal_times: tuple[datetime, ...] = ()
    """When each journal bullet was written (each device's own clock)."""
    logged: tuple[datetime, ...] = ()
    """When each task was done."""
    usage_days: Mapping[date, Mapping[str, int]] = field(default_factory=dict)
    devices: int = 0
    """How many devices have counted what's done in the app (so used the profile)."""
    xp: int = 0

    def word_counts(self) -> Counter[str]:
        """Return how often each word was written, in everything."""
        return Counter(word for piece in self.pieces for word in piece.words)


@dataclass(frozen=True)
class Secret:
    """One secret: its key (kept when found), its name, what found it, and its check."""

    key: str
    name: str
    told: str
    """What was done, said when it's found: "You wrote banana 10 times."."""
    check: Callable[[Facts], bool]
    writing: bool = False
    """Whether it's checked against the writing (only :attr:`Facts.pieces`): the slow ones,
    checked again only when the writing has changed."""


HELLO = re.compile(r"\bhello\W{0,3}world\b", re.IGNORECASE)
ANSWER = re.compile(r"(?<![\d.])42(?![\d.])")
LETTERS = frozenset(string.ascii_lowercase)
LONG_WORD = 20
SHOUTED_WORDS = 3
ECHO_WORDS = 3
"""An echo is a thing said again, not a word: "banana" ten times is another secret."""
EMOJI = re.compile("[\U0001f300-\U0001faff\u2600-\u27bf]")
"""Pictures and symbols: emoji, and the older signs (sun, hearts, ticks)."""


def _said(word: str, times: int) -> Callable[[Facts], bool]:
    return lambda facts: facts.word_counts()[word] >= times


def _palindrome(facts: Facts) -> bool:
    return any(
        len(word) >= 5 and word == word[::-1] and is_real(word)
        for piece in facts.pieces
        for word in piece.words
    )


def _pangram(facts: Facts) -> bool:
    return any(set(piece.text.casefold()) >= LETTERS for piece in facts.pieces)


def _shouted(facts: Facts) -> bool:
    return any(
        len(piece.words) >= SHOUTED_WORDS and piece.text == piece.text.upper()
        for piece in facts.pieces
        if any(letter.isalpha() for letter in piece.text)
    )


def _languages(facts: Facts) -> bool:
    found = {language_of(piece.text, piece.words) for piece in facts.pieces}
    return len(found - {None}) >= 3


def _long_word(facts: Facts) -> bool:
    return any(
        len(word) >= LONG_WORD and is_real(word) for piece in facts.pieces for word in piece.words
    )


def _emoji(facts: Facts) -> bool:
    return any(EMOJI.search(piece.text) for piece in facts.pieces)


def _matches(pattern: re.Pattern[str]) -> Callable[[Facts], bool]:
    return lambda facts: any(pattern.search(piece.text) for piece in facts.pieces)


def _in_a_day(counter: str, least: int) -> Callable[[Facts], bool]:
    return lambda facts: any(day.get(counter, 0) >= least for day in facts.usage_days.values())


def _done_at(test: Callable[[datetime], bool], times: int = 1) -> Callable[[Facts], bool]:
    return lambda facts: sum(1 for when in facts.logged if test(when)) >= times


def _weekend(facts: Facts) -> bool:
    days = Counter(when.date() for when in facts.logged if when.weekday() >= 5)
    return any(count >= 10 for count in days.values())


def _halloween(facts: Facts) -> bool:
    return any(
        piece.day and (piece.day.month, piece.day.day) == (10, 31) for piece in facts.pieces
    )


def _novel(facts: Facts) -> bool:
    return sum(len(piece.words) for piece in facts.pieces) >= 50_000


def _echo(facts: Facts) -> bool:
    said = Counter(
        (piece.day, piece.text.strip().casefold())
        for piece in facts.pieces
        if piece.day and len(piece.words) >= ECHO_WORDS
    )
    return any(count >= 2 for count in said.values())


def _palindrome_day(when: datetime) -> bool:
    digits = when.strftime("%Y%m%d")
    return digits == digits[::-1]


SECRETS: tuple[Secret, ...] = (
    Secret(
        "banana",
        "Banana Republic",
        "You wrote banana 10 times.",
        _said("banana", 10),
        writing=True,
    ),
    Secret(
        "night_shift",
        "Night Shift",
        "You finished a task between 3 and 4 in the morning.",
        _done_at(lambda when: when.hour == 3),
    ),
    Secret(
        "larks",
        "Up with the Larks",
        "You finished 5 tasks between 4 and 7 in the morning.",
        _done_at(lambda when: 4 <= when.hour < 7, 5),
    ),
    Secret(
        "palindrome", "Was It a Rat I Saw", "You wrote a palindrome.", _palindrome, writing=True
    ),
    Secret(
        "pangram",
        "The Quick Brown Fox",
        "You used every letter in one go.",
        _pangram,
        writing=True,
    ),
    Secret(
        "shouting", "INSIDE VOICE", "You wrote a whole bullet in capitals.", _shouted, writing=True
    ),
    Secret("polyglot", "Polyglot", "You wrote in three languages.", _languages, writing=True),
    Secret(
        "sesquipedalian",
        "Sesquipedalian",
        "You wrote a real word of 20 letters or more.",
        _long_word,
        writing=True,
    ),
    Secret(
        "hello_world", "Hello, World", 'You wrote "hello world".', _matches(HELLO), writing=True
    ),
    Secret("emoji", "Picture This", "You wrote an emoji.", _emoji, writing=True),
    Secret(
        "deep_thought", "Deep Thought", "You wrote 42, the answer.", _matches(ANSWER), writing=True
    ),
    Secret(
        "click_happy", "Click Happy", "You clicked 500 times in a day.", _in_a_day(CLICKS, 500)
    ),
    Secret(
        "keyboard_warrior",
        "Keyboard Warrior",
        "You pressed 5,000 keys in a day.",
        _in_a_day(KEYS, 5_000),
    ),
    Secret(
        "marathon", "Marathon", "The app was open 42 minutes in a day.", _in_a_day(MINUTES, 42)
    ),
    Secret(
        "double_life",
        "Double Life",
        "You used this profile on two devices.",
        lambda facts: facts.devices >= 2,
    ),
    Secret(
        "lucky_sevens",
        "Lucky Sevens",
        "You reached 7,777 XP.",
        lambda facts: facts.xp >= 7_777,
    ),
    Secret("weekend", "Weekend Warrior", "You finished 10 tasks on a weekend day.", _weekend),
    Secret(
        "leap",
        "Leap of Faith",
        "You finished a task on 29 February.",
        _done_at(lambda when: (when.month, when.day) == (2, 29)),
    ),
    Secret(
        "new_year",
        "New Year, New Me",
        "You finished a task on 1 January.",
        _done_at(lambda when: (when.month, when.day) == (1, 1)),
    ),
    Secret(
        "halloween", "Spooky Season", "You wrote something on Halloween.", _halloween, writing=True
    ),
    Secret("novelist", "Novelist", "You wrote 50,000 words.", _novel, writing=True),
    Secret(
        "midnight_oil",
        "Midnight Oil",
        "You wrote in the journal between midnight and 4 am.",
        lambda facts: any(when.hour < 4 for when in facts.journal_times),
    ),
    Secret(
        "philosopher", "Philosopher", 'You asked "why" 10 times.', _said("why", 10), writing=True
    ),
    Secret("echo", "Echo", "You wrote the same thing twice in a day.", _echo, writing=True),
    Secret(
        "palindrome_day",
        "Palindrome Day",
        "You finished a task on a date that reads the same backwards.",
        _done_at(_palindrome_day),
    ),
    Secret(
        "pi_day",
        "Pi Day",
        "You finished a task at 1:59 pm on 14 March.",
        _done_at(lambda when: (when.month, when.day, when.hour, when.minute) == (3, 14, 13, 59)),
    ),
)
"""Every secret, in the order Records lists them."""

BY_KEY = {secret.key: secret for secret in SECRETS}


def met(facts: Facts, secrets: Iterable[Secret] = SECRETS) -> frozenset[str]:
    """Return the keys of those of ``secrets`` (every one, unless said) that ``facts`` meet."""
    return frozenset(secret.key for secret in secrets if secret.check(facts))
