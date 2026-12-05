"""The profile's phones: syncing with them and the "Link a phone" window (see ui_qt.phone_link)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from numbergoup.domain.errors import UserError
from numbergoup.ui_qt.main_window.window_slot import WindowSlot
from numbergoup.ui_qt.windows.link_window import LinkWindow

if TYPE_CHECKING:
    from numbergoup.sync.session import SyncResult
    from numbergoup.ui_qt.host import LinkHost
    from numbergoup.ui_qt.phone_link import PhoneLink


class Phones:
    """Listens for the profile's phones, says how each sync went, and opens "Link a phone"."""

    def __init__(self, link: PhoneLink | None, host: LinkHost) -> None:
        """``link`` is ``None`` for a profile that can't be linked (it isn't encrypted)."""
        self._link = link
        self._host = host
        self._window = WindowSlot(lambda: LinkWindow(host))

    @property
    def link(self) -> PhoneLink:
        """Return the profile's link to its phones."""
        if self._link is None:
            raise UserError("This profile can't be linked to a phone.")
        return self._link

    @property
    def can_link(self) -> bool:
        """Return whether this profile can be linked to a phone."""
        return self._link is not None

    @property
    def window(self) -> LinkWindow | None:
        """Return the "Link a phone" window, if it's open."""
        return self._window.window

    def start(self) -> None:
        """Listen for phones straight away if this profile already has some."""
        link = self._link
        if link is None:
            return
        link.synced.connect(self.on_synced)
        link.failed.connect(self.on_sync_failed)
        if link.devices():
            try:
                link.start()
            except OSError as error:
                self._host.say(
                    f"Phones can't sync: this computer couldn't listen for them ({error})."
                )

    def on_synced(self, result: SyncResult) -> None:
        """Say how a sync went."""
        name = result.peer_name or "your phone"
        if not (result.received or result.sent):
            self._host.say(f"Synced with {name}: nothing new.")
            return
        message = f"Synced with {name}: {result.received} in, {result.sent} out."
        if result.rejected:
            message += f" {result.rejected} couldn't be used."
        self._host.say(message)

    def on_sync_failed(self, reason: str) -> None:
        """Say a sync failed (unless the "Link a phone" window is showing its own)."""
        if self.window is None:
            self._host.say(f"A phone couldn't sync: {reason}", error=True)

    def open_window(self) -> None:
        """Show the "Link a phone" window."""
        if self._link is not None:
            self._window.open()

    def forget_window(self) -> None:
        """Forget the "Link a phone" window once it has closed."""
        self._window.forget()

    def restyle(self) -> None:
        """Redraw the "Link a phone" window in the new theme."""
        if self.window is not None:
            self.window.restyle()

    def stop(self) -> None:
        """Close the window and stop listening (before the database closes)."""
        if self.window is not None:
            self.window.close()
        if self._link is not None:
            self._link.stop()
