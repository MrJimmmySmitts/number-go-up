"""What the arcade games say: their icons, how a game went, and its record (both UIs)."""

from __future__ import annotations

from arcadeshell.records import clock_text

from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.pictures import MAGICAL_LOCK
from numbergoup.service.arcade import Finished

GAME_ICONS = {
    Cabinet.SNAKE: "🧭",
    Cabinet.MINES: "🔐",
    Cabinet.BRICKS: "⚒️",
    Cabinet.PINBALL: "⚔️",
    Cabinet.SHED: "🪴",
    Cabinet.STORE: "🔮",
    Cabinet.TOWER: "🏰",
    Cabinet.FORTUNE: "🃏",
}
"""Each game's icon as a character, where a picture can't go (a game's own title bar)."""
GAME_PICTURES = {Cabinet.MINES: MAGICAL_LOCK}
"""The games with a picture of their own (:mod:`numbergoup.pictures`), shown for the icon."""


def finished_text(done: Finished) -> str:
    """Return what's said when a game ends."""
    if done.cabinet.timed:
        if not done.won:
            return "Game over. Better luck next time."
        if done.new_best:
            return f"Cleared in {clock_text(done.seconds)}: a new best time!"
        best = clock_text(done.fastest_before or 0)
        return f"Cleared in {clock_text(done.seconds)}. Your best is {best}."
    if done.new_best:
        return f"New best: {done.score:,}!"
    return f"Game over: {done.score:,}. Your best is {done.best_before:,}."


def record_note(scores: Scores, cabinet: Cabinet) -> str:
    """Return a game's record so far, for its card (the wins of a game against the clock)."""
    plays = scores.plays(cabinet)
    if not plays:
        return "Not played yet"
    if cabinet.timed:
        return f"{scores.wins(cabinet):,} won  ·  {plays:,} played"
    return f"Best {scores.best(cabinet):,}  ·  {plays:,} played"
