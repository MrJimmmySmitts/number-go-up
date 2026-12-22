"""Which stored settings belong to the profile, and which to one device.

Shared settings sync between linked devices. Everything else (theme, sound,
window sizes, filters and other screen preferences) stays on the device that
set it, so a phone's choices don't change the desktop's.
"""

from __future__ import annotations

CHARACTER_NAME = "character.name"
UNLINKED_DEVICES = "sync.unlinked"  # device ids this copy turns away (stays on this device)
UNLINKED_NAMES = "sync.unlinked.names"  # their names, by device id, to list them (stays here)
CHALLENGE_REROLL = "challenges.reroll"  # today's reroll count, so both devices deal the same set
SUGGESTION_REROLL = "suggestions.reroll"  # the same, for the suggestions once the dailies are done
ROUTINE_SURVEY = "routine.survey"  # "due" on a new profile until the survey is finished or skipped
TOUR_SHOWN = "tour.shown"  # the spotlight tour has run after the survey (stays on this device)
LOCKS_TOUR_SHOWN = "tour.locks"  # Magical Locks' tour of its modes has run (stays on this device)
LICENCE_KEY = "licence.key"  # the full version's key, so one key unlocks every linked device
MAIN_QUEST = "quest.main"  # the uid of the quest whose next step shows on the daily board
COUNTING = "usage.counting"  # whether what's done in the app is counted (off on one, off on all)

SHARED_SETTINGS = frozenset(
    {CHARACTER_NAME, CHALLENGE_REROLL, SUGGESTION_REROLL, LICENCE_KEY, MAIN_QUEST, COUNTING}
)


def is_shared(key: str) -> bool:
    """Return whether the setting ``key`` syncs between devices."""
    return key in SHARED_SETTINGS
