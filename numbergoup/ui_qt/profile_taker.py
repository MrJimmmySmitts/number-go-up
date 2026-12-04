"""Taking a profile made on a phone, for the login window's "Add a profile from a phone".

:class:`ProfileTaker` owns a :class:`~numbergoup.sync.receiver.ProfileReceiver`
and a discovery :class:`~numbergoup.sync.discovery.TakingResponder`. They listen
only while the code shows. The profile is saved on the UI thread (through a
:class:`~numbergoup.ui_qt.runner.UiRunner`), and what happens is reported with
Qt signals.
"""

from __future__ import annotations

import contextlib

from PySide6.QtCore import QObject, Qt, Signal

from numbergoup.profiles import ProfileStore
from numbergoup.sync.discovery import DISCOVERY_PORT, TakingResponder, local_address
from numbergoup.sync.pairing import LinkBundle
from numbergoup.sync.receiver import ProfileReceiver
from numbergoup.sync.server import DEFAULT_PORT
from numbergoup.ui_qt.phone_link import computer_name
from numbergoup.ui_qt.runner import UiRunner


class ProfileTaker(QObject):
    """Shows a code and takes the profile a phone gives with it."""

    received = Signal(str, str)
    """A phone gave a profile (its id, and the phone's name)."""
    failed = Signal(str)
    """A phone tried and it failed (why)."""

    _received_from_thread = Signal(str, str)
    _failed_from_thread = Signal(str)

    def __init__(
        self,
        store: ProfileStore,
        *,
        name: str | None = None,
        host: str = "",
        port: int = DEFAULT_PORT,
        find_port: int = DISCOVERY_PORT,
        parent: QObject | None = None,
    ) -> None:
        """Save profiles into ``store``; ``host``, ``port`` and ``find_port`` are for tests."""
        super().__init__(parent)
        self._store = store
        self._name = name or computer_name()
        self._host = host
        self._port = port
        self._find_port = find_port
        self._runner: UiRunner | None = None
        self._receiver: ProfileReceiver | None = None
        self._responder: TakingResponder | None = None
        # Relayed on the UI thread only while listening, so nothing arrives after stop().
        queued = Qt.ConnectionType.QueuedConnection
        self._received_from_thread.connect(self._relay_received, queued)
        self._failed_from_thread.connect(self._relay_failed, queued)

    def _relay_received(self, profile: str, phone: str) -> None:
        if self._receiver is not None:
            self.received.emit(profile, phone)

    def _relay_failed(self, reason: str) -> None:
        if self._receiver is not None:
            self.failed.emit(reason)

    @property
    def running(self) -> bool:
        """Return whether it's listening."""
        return self._receiver is not None

    @property
    def port(self) -> int:
        """Return the port the phone gives on (0 when it isn't listening)."""
        return self._receiver.port if self._receiver is not None else 0

    @property
    def seconds_left(self) -> float:
        """Return how long the code has left (0 if there isn't one)."""
        return self._receiver.seconds_left if self._receiver is not None else 0.0

    def offer(self) -> tuple[str, str, int]:
        """Start listening if needed; return a fresh code, this computer's address and port.

        ``OSError`` if it can't listen.
        """
        self._start()
        assert self._receiver is not None
        return self._receiver.offer().code, self._host or local_address(), self._receiver.port

    def _start(self) -> None:
        if self._receiver is not None:
            return
        runner = UiRunner(self)
        receiver = None
        for port in dict.fromkeys((self._port, 0)):  # the usual port, else any free one
            receiver = ProfileReceiver(
                self._name,
                self._keep,
                host=self._host,
                port=port,
                run=runner,
                on_received=self._on_received,
                on_failed=self._failed_from_thread.emit,
            )
            try:
                receiver.start()
                break
            except OSError:
                receiver = None
                if port == 0:
                    raise
        assert receiver is not None
        self._runner, self._receiver = runner, receiver
        responder = TakingResponder(
            self._name,
            receiver.port,
            host=self._host,
            port=self._find_port,
            taking=lambda: self.seconds_left > 0,
        )
        with contextlib.suppress(OSError):  # the phone can still type the address
            responder.start()
            self._responder = responder

    def _keep(self, bundle: LinkBundle) -> None:
        self._store.add_linked(bundle)

    def _on_received(self, bundle: LinkBundle, phone: str) -> None:
        self._received_from_thread.emit(bundle.profile_id, phone)

    def stop(self) -> None:
        """Stop listening (any code stops working)."""
        if self._runner is not None:
            self._runner.close()
        if self._responder is not None:
            self._responder.stop()
        if self._receiver is not None:
            self._receiver.stop()
        self._runner = self._receiver = self._responder = None
