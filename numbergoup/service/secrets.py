"""Finding secrets: checking what's been done against every secret not found yet.

:meth:`SecretsService.discover` is asked after changes and now and then. It checks the
secrets not found yet against the :class:`~numbergoup.domain.secrets.Facts` (the writing's
only once the writing has changed: they're the slow part), keeps any newly met as found,
and returns them to announce.
Each one found pays its one-off reward (:mod:`numbergoup.domain.rewards`). A secret found
on another device comes in by syncing, already found and paid for, and isn't announced.
"""

from __future__ import annotations

from datetime import date

from numbergoup.domain.progress import Outcome
from numbergoup.domain.rewards import secret_reward
from numbergoup.domain.secrets import BY_KEY, SECRETS, Facts, Piece, Secret, met
from numbergoup.domain.words import words_in
from numbergoup.service.hub import TOPIC_SECRETS, TOPIC_TASKS, Hub
from numbergoup.service.rewards import RewardService
from numbergoup.service.usage import UsageService
from numbergoup.storage.logs import LogStore
from numbergoup.storage.secrets import SecretStore
from numbergoup.storage.tallies import TallyStore
from numbergoup.storage.usage import UsageStore


class SecretsService:
    """Finds secrets, and says which have been found."""

    def __init__(self, hub: Hub, usage: UsageService) -> None:
        """Work with ``hub``'s database, and ``usage``'s counts of what's done in the app."""
        self._hub = hub
        self._usage = usage
        self._store = SecretStore(hub.database)
        self._tallies = TallyStore(hub.database)
        self._usage_rows = UsageStore(hub.database)
        self._logs = LogStore(hub.database)
        self._rewards = RewardService(hub)
        self._writing: tuple[tuple[object, ...], frozenset[str]] | None = None
        self._checked: object = None  # the marks last checked at

    def found(self) -> dict[Secret, date]:
        """Return each secret found, with the day it was found, in Records' order."""
        kept = self._store.found()
        return {BY_KEY[key]: day for key, day in sorted(kept.items(), key=_order) if key in BY_KEY}

    def discover(self) -> Outcome | None:
        """Find any secret newly met, keep it found, and return it to announce (else ``None``)."""
        writing = self._tallies.writing_mark()
        marks = (writing, self._tallies.done_mark(), tuple(sorted(self._usage.totals().items())))
        if marks == self._checked:
            return None
        self._checked = marks
        kept = set(self._store.found())
        waiting = [secret for secret in SECRETS if secret.key not in kept]
        new = self._writing_met(writing, [s for s in waiting if s.writing])
        new |= met(self._facts(), [secret for secret in waiting if not secret.writing])
        if not new:
            return None
        self._store.add(sorted(new), self._hub.today())
        found = [secret for secret in SECRETS if secret.key in new]
        xp, coin = self._rewards.pay(secret_reward(secret.key) for secret in found)
        self._hub.notify(TOPIC_SECRETS)  # Records shows it at once, behind its pop-up
        if xp or coin:
            self._hub.notify(TOPIC_TASKS)  # the XP and coin they paid
        said = tuple(f"{s.name}: {s.told}" for s in found)
        return Outcome(xp, coin, 0, None, [], secrets=said)

    def _writing_met(self, writing: tuple[object, ...], secrets: list[Secret]) -> frozenset[str]:
        """Return which of ``secrets`` (the writing's) are met: worked out once per writing.

        What's kept for the writing may name a secret found since, which is no longer
        among ``secrets``: only those asked about are returned, or it'd be found again.
        """
        if self._writing is None or self._writing[0] != writing:
            pieces = tuple(
                Piece(day, text, tuple(words_in(text))) for day, text in self._tallies.writing()
            )
            self._writing = (writing, met(Facts(pieces=pieces), secrets))
        return self._writing[1] & {secret.key for secret in secrets}

    def _facts(self) -> Facts:
        """Return the facts the other secrets are checked against (all quick to read)."""
        return Facts(
            journal_times=tuple(self._tallies.journal_times()),
            logged=tuple(self._tallies.logged_times()),
            usage_days=self._usage.days(),
            devices=self._usage_rows.devices(),
            xp=sum(self._logs.skill_xp().values()),
        )


_PLACES = {key: place for place, key in enumerate(BY_KEY)}


def _order(item: tuple[str, object]) -> int:
    return _PLACES.get(item[0], len(_PLACES))
