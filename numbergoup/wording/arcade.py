"""What the arcade games say: times, and how a finished game went (shared by both UIs)."""

from __future__ import annotations

from numbergoup.games.arcade.scores import Scores
from numbergoup.games.cabinets import Cabinet
from numbergoup.service.arcade import Finished


def clock_text(seconds: float) -> str:
    """Return a time played, such as ``1:05``."""
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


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
