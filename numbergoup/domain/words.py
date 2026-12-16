"""Numbers about the words you've written: how many, the favourite, the longest, the languages.

Worked out from what you wrote (the journal, notes, the calendar's day notes, your notes on
quest steps, money notes) whenever Records asks: nothing new is kept, so it syncs as the
words do. A word is a run of letters, with an apostrophe inside it kept (``don't``);
words are compared without case.

A *real* word, for the longest and the most vowels, is in the Latin alphabet, has a
vowel, has no letter three times running (``aaaargh`` isn't one) and is at most
:data:`LONGEST_REAL` letters: a guess, with no dictionary to hand. The languages are
guessed too (:func:`language_of`): from each bit of writing's script, and in the Latin
alphabet from its everyday words.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
LONGEST_REAL = 45
"""The most letters a real word has (pneumonoultramicroscopicsilicovolcanoconiosis)."""
FAVOURITE_LETTERS = 3
"""The fewest letters a favourite word has."""
VOWELS = frozenset("aeiouyàáâãäåæèéêëìíîïòóôõöøùúûüýÿœ")

COMMON_WORDS: dict[str, frozenset[str]] = {
    "English": frozenset(
        [
            "the",
            "and",
            "with",
            "was",
            "this",
            "have",
            "you",
            "are",
            "what",
            "for",
        ]
    ),
    "Spanish": frozenset(
        [
            "el",
            "los",
            "las",
            "pero",
            "muy",
            "está",
            "también",
            "porque",
            "hoy",
            "y",
        ]
    ),
    "French": frozenset(["le", "les", "est", "une", "avec", "pour", "je", "nous", "mais", "très"]),
    "German": frozenset(["der", "die", "das", "und", "ist", "nicht", "ich", "mit", "ein", "auch"]),
    "Italian": frozenset(["il", "gli", "che", "non", "sono", "della", "anche", "oggi", "molto"]),
    "Portuguese": frozenset(["não", "uma", "com", "você", "hoje", "muito", "os", "ao"]),
    "Dutch": frozenset(["het", "een", "niet", "ik", "van", "dat", "ook", "vandaag", "zijn"]),
}
"""Everyday words that tell the Latin alphabet's languages apart, a few each."""
LATIN_HITS = 2
"""How many of a language's everyday words a bit of writing needs to count as it."""

SCRIPTS = (
    ("HIRAGANA", "Japanese"),
    ("KATAKANA", "Japanese"),
    ("HANGUL", "Korean"),
    ("CJK", "Chinese"),
    ("CYRILLIC", "Cyrillic"),
    ("GREEK", "Greek"),
    ("ARABIC", "Arabic"),
    ("HEBREW", "Hebrew"),
    ("DEVANAGARI", "Hindi"),
    ("THAI", "Thai"),
)
"""Scripts that name their language (or their family) by themselves, the first found first."""

SKIPPED = frozenset().union(*COMMON_WORDS.values()) | frozenset(
    [
        "a",
        "an",
        "i",
        "to",
        "of",
        "in",
        "it",
        "on",
        "my",
        "is",
        "be",
        "so",
        "as",
        "at",
        "but",
        "me",
        "we",
        "he",
        "she",
        "they",
        "or",
        "not",
        "do",
        "just",
        "got",
        "get",
        "had",
        "has",
        "from",
        "all",
        "out",
        "up",
        "about",
        "our",
        "your",
        "his",
        "her",
        "its",
        "them",
        "then",
        "than",
        "too",
        "can",
        "will",
        "would",
        "there",
        "were",
        "been",
        "into",
        "over",
        "some",
        "more",
        "very",
        "like",
        "that",
    ]
)
"""Words too everyday to be anyone's favourite."""


def words_in(text: str) -> list[str]:
    """Return the words in ``text``, without case."""
    return [word.casefold().replace("’", "'") for word in WORD.findall(text)]


def count_words(texts: Iterable[str]) -> int:
    """Return how many words ``texts`` have between them (as :func:`words_in` finds them)."""
    return sum(len(WORD.findall(text)) for text in texts)


def is_latin(word: str) -> bool:
    """Return whether every letter of ``word`` is in the Latin alphabet."""
    return all(
        not char.isalpha() or unicodedata.name(char, "").startswith("LATIN") for char in word
    )


def vowels_in(word: str) -> int:
    """Return how many vowels ``word`` has (``y`` counts)."""
    return sum(char in VOWELS for char in word)


def is_real(word: str) -> bool:
    """Return whether ``word`` looks like a real word: see the module's notes."""
    letters = word.replace("'", "")
    return (
        0 < len(letters) <= LONGEST_REAL
        and letters.isalpha()
        and is_latin(letters)
        and vowels_in(letters) > 0
        and re.search(r"(.)\1\1", letters) is None
    )


def language_of(text: str, words: Iterable[str] | None = None) -> str | None:
    """Return the language ``text`` looks to be in, or ``None`` if it can't be told.

    ``words`` are its words, if they've been found already (:func:`words_in`).
    """
    for char in "" if text.isascii() else text:
        if not char.isascii() and char.isalpha():
            name = unicodedata.name(char, "")
            found = next((lang for script, lang in SCRIPTS if name.startswith(script)), None)
            if found is not None:
                return "Japanese" if found == "Chinese" and _has_kana(text) else found
    found_words = set(words_in(text) if words is None else words)
    hits = sorted(
        ((len(found_words & common), lang) for lang, common in COMMON_WORDS.items()),
        reverse=True,
    )
    best, runner_up = hits[0], hits[1]
    return best[1] if best[0] >= LATIN_HITS and best[0] > runner_up[0] else None


def _has_kana(text: str) -> bool:
    return any(unicodedata.name(c, "").startswith(("HIRAGANA", "KATAKANA")) for c in text)


@dataclass(frozen=True)
class WordStats:
    """Numbers about a body of writing."""

    total: int = 0
    distinct: int = 0
    favourite: tuple[str, int] | None = None
    """The word used most (of :data:`FAVOURITE_LETTERS` letters or more, not everyday)."""
    longest: str = ""
    """The longest real word."""
    most_vowels: str = ""
    """The real word with the most vowels."""
    languages: tuple[str, ...] = field(default=())
    """The languages written in, the most written first."""
    longest_piece: int = 0
    """The most words in one bit of writing (a bullet, a note)."""


def stats_of(pieces: Iterable[tuple[str, list[str]]]) -> WordStats:
    """Work out the numbers about ``pieces`` of writing, each with its words already found."""
    counts: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    longest_piece = 0
    for text, words in pieces:
        counts.update(words)
        longest_piece = max(longest_piece, len(words))
        language = language_of(text, words)
        if language is not None:
            languages[language] += 1
    real = sorted(word for word in counts if is_real(word))
    liked = [
        (word, n)
        for word, n in counts.items()
        if word not in SKIPPED and len(word) >= FAVOURITE_LETTERS
    ]
    return WordStats(
        total=sum(counts.values()),
        distinct=len(counts),
        favourite=min(liked, key=lambda item: (-item[1], item[0]), default=None),
        longest=max(real, key=len, default=""),
        most_vowels=max(real, key=vowels_in, default=""),
        languages=tuple(lang for lang, _n in languages.most_common()),
        longest_piece=longest_piece,
    )
