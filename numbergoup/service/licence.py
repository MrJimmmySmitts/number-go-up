"""The profile's licence: which parts of the full version are unlocked.

The key is a shared setting (:data:`~numbergoup.domain.settings.LICENCE_KEY`), so
a key entered on one device unlocks every device linked to the profile. Each
device checks it for itself, so a damaged or forged key arriving by sync
unlocks nothing.

Locking never hides what's there: a locked part shows what it holds, and only
adding or changing is held back (the screens do that). Nothing here deletes data.
"""

from __future__ import annotations

from sealbox.licence import Licence, LicenceError

from numbergoup.domain.errors import UserError
from numbergoup.domain.settings import LICENCE_KEY
from numbergoup.licensing import Feature, check_key, unlocks
from numbergoup.service.hub import TOPIC_LICENCE, Hub


class LicenceService:
    """The profile's licence key, and what it unlocks."""

    def __init__(self, hub: Hub) -> None:
        """Work with ``hub``'s settings (keys are checked against this build's public key)."""
        self._hub = hub

    def current(self) -> Licence | None:
        """Return the stored key's licence, or ``None`` if there's none or it isn't genuine."""
        stored = self._hub.setting(LICENCE_KEY, "")
        if not stored:
            return None
        try:
            return check_key(stored)
        except LicenceError:
            return None

    def has(self, feature: Feature) -> bool:
        """Return whether ``feature`` is unlocked."""
        return feature in unlocks(self.current())

    def locked(self) -> frozenset[Feature]:
        """Return the features still locked."""
        return frozenset(Feature) - unlocks(self.current())

    def enter(self, text: str) -> Licence:
        """Check the key ``text`` and keep it for the profile.

        Raises:
            UserError: The key isn't genuine, is damaged, or unlocks nothing here.
        """
        try:
            licence = check_key(text)
        except LicenceError as error:
            raise UserError(str(error)) from error
        if not unlocks(licence):
            raise UserError("That key is for an edition this version doesn't know: update it.")
        self._hub.set_setting(LICENCE_KEY, " ".join(text.split()))
        self._hub.notify(TOPIC_LICENCE)
        return licence

    def remove(self) -> None:
        """Forget the key (on every linked device, once they sync)."""
        self._hub.set_setting(LICENCE_KEY, "")
        self._hub.notify(TOPIC_LICENCE)
