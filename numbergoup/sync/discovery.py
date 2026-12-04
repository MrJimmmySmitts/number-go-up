"""Finding the desktop on the local network: a UDP broadcast and its answer.

The phone broadcasts "who has profile X?"; a desktop with that profile open
answers with the port it syncs on, and the answer's source is its address.
To pair, a phone that only has the typed code broadcasts "who's pairing?"; a
desktop showing a code answers with its profile id and port. To give a
computer a profile made on the phone, it broadcasts "who'll take a profile?";
a computer showing a code for that answers with its name and port. Nothing
secret is sent either way: the real check is the handshake that follows.
"""

from __future__ import annotations

import json
import re
import socket
import threading
from collections.abc import Callable
from typing import TypeVar

DISCOVERY_PORT = 47475
BROADCAST = "255.255.255.255"
_VERSION = 1
_MAX_PACKET = 512
_ID = re.compile(r"[0-9a-f]{16}")
_T = TypeVar("_T")


def _packet(**fields: object) -> bytes:
    return json.dumps({"ngu": _VERSION, **fields}, separators=(",", ":")).encode("utf-8")


def _read(data: bytes) -> dict[str, object]:
    try:
        message = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(message, dict) or message.get("ngu") != _VERSION:
        return {}
    return message


def local_address() -> str:
    """Return this computer's address on the local network (for the invite)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # picks the route; nothing is sent
        return str(probe.getsockname()[0])
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


class _Answerer:
    """Listens for broadcasts on its own thread and answers the ones it knows."""

    def __init__(self, host: str, port: int) -> None:
        """Listen on ``host``:``port`` (``port`` 0 picks a free one)."""
        self._address = (host, port)
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    @property
    def port(self) -> int:
        """Return the UDP port it's listening on."""
        if self._sock is None:
            raise RuntimeError("The responder isn't running.")
        return int(self._sock.getsockname()[1])

    def start(self) -> None:
        """Start answering (``OSError`` if the port can't be used)."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(self._address)
            sock.settimeout(0.25)
        except OSError:
            sock.close()
            raise
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name="numbergoup-find", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop answering."""
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        if self._sock is not None:
            self._sock.close()

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stopping.is_set():
            try:
                data, sender = self._sock.recvfrom(_MAX_PACKET)
            except TimeoutError:
                continue
            except OSError:
                if self._stopping.is_set():
                    return
                continue  # Windows reports an earlier reply that bounced; carry on
            answer = self.answer(_read(data))
            if answer is None:
                continue
            try:
                self._sock.sendto(answer, sender)
            except OSError:
                continue

    def answer(self, question: dict[str, object]) -> bytes | None:
        """Return the answer to ``question``, or ``None`` to stay quiet."""
        raise NotImplementedError


class Responder(_Answerer):
    """The desktop's side while a profile is open: answers phones asking for it."""

    def __init__(
        self,
        profile_id: str,
        sync_port: int,
        *,
        host: str = "",
        port: int = DISCOVERY_PORT,
        pairing: Callable[[], bool] = lambda: False,
    ) -> None:
        """Answer for ``profile_id``, pointing at ``sync_port``.

        ``pairing`` says whether a pairing code is showing; only then does it
        answer phones looking for a computer to pair with.
        """
        super().__init__(host, port)
        self._profile = profile_id
        self._pairing = pairing
        self._sync_port = sync_port

    def answer(self, question: dict[str, object]) -> bytes | None:
        """Answer a phone looking for this profile, or (while a code shows) to pair."""
        if question.get("find") == self._profile:
            return _packet(profile=self._profile, port=self._sync_port)
        if question.get("pair") is True and self._pairing():
            return _packet(pairing=self._profile, port=self._sync_port)
        return None


class TakingResponder(_Answerer):
    """The computer's side while it shows a code to take a phone's profile."""

    def __init__(
        self,
        name: str,
        take_port: int,
        *,
        host: str = "",
        port: int = DISCOVERY_PORT,
        taking: Callable[[], bool] = lambda: True,
    ) -> None:
        """Answer as ``name``, pointing at ``take_port``, while ``taking`` says a code shows."""
        super().__init__(host, port)
        self._name = name
        self._take_port = take_port
        self._taking = taking

    def answer(self, question: dict[str, object]) -> bytes | None:
        """Answer a phone looking for a computer to give its profile to."""
        if question.get("give") is True and self._taking():
            return _packet(taking=self._name, port=self._take_port)
        return None


def _ask(
    question: bytes,
    accept: Callable[[str, dict[str, object]], _T | None],
    targets: tuple[str, ...],
    port: int,
    timeout: float,
) -> _T | None:
    """Broadcast ``question``; return the first answer ``accept`` makes something of."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout)
        for target in targets:
            sock.sendto(question, (target, port))
        while True:  # other computers may answer too: wait for one that fits
            data, (host, _sender_port) = sock.recvfrom(_MAX_PACKET)
            found = accept(str(host), _read(data))
            if found is not None:
                return found
    except OSError:  # includes the timeout
        return None
    finally:
        sock.close()


def find_pairing(
    *,
    targets: tuple[str, ...] = (BROADCAST,),
    port: int = DISCOVERY_PORT,
    timeout: float = 2.0,
) -> tuple[str, int, str] | None:
    """Ask for a computer showing a pairing code; return its address, port and profile id."""

    def accept(host: str, answer: dict[str, object]) -> tuple[str, int, str] | None:
        profile, sync_port = answer.get("pairing"), answer.get("port")
        if isinstance(profile, str) and _ID.fullmatch(profile) and isinstance(sync_port, int):
            return host, sync_port, profile
        return None

    return _ask(_packet(pair=True), accept, targets, port, timeout)


def find_taker(
    *,
    targets: tuple[str, ...] = (BROADCAST,),
    port: int = DISCOVERY_PORT,
    timeout: float = 2.0,
) -> tuple[str, int, str] | None:
    """Ask for a computer showing a code to take a profile; return its address, port, name."""

    def accept(host: str, answer: dict[str, object]) -> tuple[str, int, str] | None:
        name, take_port = answer.get("taking"), answer.get("port")
        if isinstance(name, str) and isinstance(take_port, int):
            return host, take_port, name
        return None

    return _ask(_packet(give=True), accept, targets, port, timeout)


def find(
    profile_id: str,
    *,
    targets: tuple[str, ...] = (BROADCAST,),
    port: int = DISCOVERY_PORT,
    timeout: float = 2.0,
) -> tuple[str, int] | None:
    """Ask the network for a desktop with ``profile_id`` open; return its address and port."""
    if not _ID.fullmatch(profile_id):
        raise ValueError("That isn't a profile id.")

    def accept(host: str, answer: dict[str, object]) -> tuple[str, int] | None:
        sync_port = answer.get("port")
        if answer.get("profile") == profile_id and isinstance(sync_port, int):
            return host, sync_port
        return None

    return _ask(_packet(find=profile_id), accept, targets, port, timeout)
