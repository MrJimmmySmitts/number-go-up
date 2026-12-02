"""Finding the desktop on the local network: a UDP broadcast and its answer.

The phone broadcasts "who has profile X?"; a desktop with that profile open
answers with the port it syncs on, and the answer's source is its address.
Nothing secret is sent: the real check is the handshake that follows.
"""

from __future__ import annotations

import json
import re
import socket
import threading

DISCOVERY_PORT = 47475
BROADCAST = "255.255.255.255"
_VERSION = 1
_MAX_PACKET = 512
_ID = re.compile(r"[0-9a-f]{16}")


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


class Responder:
    """The desktop's side: answers broadcasts asking for its open profile."""

    def __init__(
        self, profile_id: str, sync_port: int, *, host: str = "", port: int = DISCOVERY_PORT
    ) -> None:
        """Answer for ``profile_id``, pointing at ``sync_port``."""
        self._profile = profile_id
        self._sync_port = sync_port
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
            if _read(data).get("find") == self._profile:
                try:
                    self._sock.sendto(_packet(profile=self._profile, port=self._sync_port), sender)
                except OSError:
                    continue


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
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(timeout)
        for target in targets:
            sock.sendto(_packet(find=profile_id), (target, port))
        while True:
            data, (host, _sender_port) = sock.recvfrom(_MAX_PACKET)
            answer = _read(data)
            sync_port = answer.get("port")
            if answer.get("profile") == profile_id and isinstance(sync_port, int):
                return str(host), sync_port
    except OSError:  # includes the timeout
        return None
    finally:
        sock.close()
