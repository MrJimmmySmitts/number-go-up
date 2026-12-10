"""A computer's listening port: one connection at a time, on its own thread.

The sync server (:mod:`numbergoup.sync.server`) and the profile receiver
(:mod:`numbergoup.sync.receiver`) both listen like this, and both hold at most
one :class:`~numbergoup.sync.pairing.OneTimeCode` that a phone must prove it has.
Each says what a connection does in :meth:`Listener._handle`. A connection that
fails is closed and reported, and the next one is served: one bad phone mustn't
stop the port.
"""

from __future__ import annotations

import socket
import threading
from collections.abc import Callable
from typing import Generic, TypeVar

from numbergoup.domain.errors import UserError
from numbergoup.sync.channel import Channel, ProtocolError
from numbergoup.sync.pairing import OneTimeCode

_Code = TypeVar("_Code", bound=OneTimeCode)


class Listener(Generic[_Code]):
    """Listens on a TCP port while it runs, holding at most one code of type ``_Code``."""

    def __init__(
        self,
        address: tuple[str, int],
        *,
        backlog: int,
        thread_name: str,
        failure: str,
        on_failed: Callable[[str], None] | None,
    ) -> None:
        """Listen on ``address`` (port 0 picks a free one) once started.

        ``failure`` starts the report of an unexpected error; ``on_failed`` gets
        the reason any connection failed, on the listener's thread.
        """
        self._address = address
        self._backlog = backlog
        self._thread_name = thread_name
        self._failure = failure
        self._on_failed = on_failed
        self._code: _Code | None = None
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        """Return the port it's listening on."""
        if self._sock is None:
            raise RuntimeError("It isn't listening.")
        return int(self._sock.getsockname()[1])

    @property
    def seconds_left(self) -> float:
        """Return how long the current code has left (0 if there isn't one)."""
        with self._lock:
            return self._code.seconds_left if self._code is not None else 0.0

    def start(self) -> None:
        """Start listening (``OSError`` if the port can't be used)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(self._address)
            sock.listen(self._backlog)
            sock.settimeout(0.25)
        except OSError:
            sock.close()
            raise
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name=self._thread_name, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop listening and wait for the thread to finish."""
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=35)
        if self._sock is not None:
            self._sock.close()

    def _show(self, code: _Code) -> _Code:
        """Make ``code`` the one a phone must have (any earlier one stops working)."""
        with self._lock:
            self._code = code
        return code

    def _hide(self) -> None:
        """Stop accepting any code."""
        with self._lock:
            self._code = None

    def _take_code(self) -> _Code | None:
        """Use the code up; return it if it was still good."""
        with self._lock:
            code, self._code = self._code, None
        return code if code is not None and code.take() else None

    def _handle(self, channel: Channel) -> None:
        """Deal with one connection (overridden)."""
        raise NotImplementedError

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stopping.is_set():
            try:
                client, _address = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            channel = Channel(client, "server")
            try:
                self._handle(channel)
            except (ProtocolError, UserError) as error:  # the phone was told why, if it could be
                self._failed(str(error))
            except Exception as error:  # noqa: BLE001 - one bad phone mustn't stop the port
                self._failed(f"{self._failure}: {error}")
            finally:
                channel.close()

    def _failed(self, reason: str) -> None:
        if self._on_failed is not None:
            self._on_failed(reason)
