"""The phone's key store for Remember me: the Android Keystore, through Flet.

:class:`FletDeviceKeys` is :mod:`sealbox.device`'s :class:`~sealbox.device.DeviceKeys`
for the phone. Flet's secure storage (``flet-secure-storage``, Flutter's
``flutter_secure_storage``) encrypts each value with a key the Android Keystore
holds for this app, so the secret can't be read by another app or copied off
the phone in a backup.

Flet's storage is asynchronous and answers on the page's event loop, so these
calls wait for it from another thread: run them in the background, never from
a tap's handler (which runs on that loop, and would wait for itself).
"""

from __future__ import annotations

import asyncio
import base64
import binascii
from collections.abc import Awaitable, Callable
from typing import Any

import flet as ft
from flet_secure_storage import SecureStorage
from sealbox.device import MAX_SECRET, DeviceKeyError, check_name, check_secret

PREFIX = "numbergoup.remember."
"""Before each name, so Remember me's entries never meet anything else stored."""
WAIT_SECONDS = 10.0


class FletDeviceKeys:
    """Secrets in the phone's secure storage (the Android Keystore), base64 by name."""

    def __init__(self, page: ft.Page) -> None:
        """Use ``page``'s secure storage (make this while Flet is handling the page)."""
        self._page = page
        self._storage = SecureStorage()  # kept: Flet drops services nothing refers to

    def save(self, name: str, secret: bytes) -> None:
        """Store ``secret`` under ``name``."""
        text = base64.b64encode(check_secret(secret)).decode("ascii")
        self._wait(self._storage.set, PREFIX + check_name(name), text)

    def load(self, name: str) -> bytes | None:
        """Return the secret stored under ``name`` (``None`` if there's none).

        What comes back is checked: anything not base64 text of the right size
        raises :class:`~sealbox.device.DeviceKeyError`.
        """
        text = self._wait(self._storage.get, PREFIX + check_name(name))
        return None if text is None else decode(text)

    def forget(self, name: str) -> None:
        """Remove ``name``'s secret."""
        self._wait(self._storage.remove, PREFIX + check_name(name))

    def _wait(self, method: Callable[..., Awaitable[Any]], *args: object) -> Any:
        """Run ``method`` on the page's loop and wait for it (from another thread)."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass  # not on a loop: free to wait
        else:
            raise DeviceKeyError("The phone's key store is used in the background only.")
        try:
            return self._page.run_task(method, *args).result(timeout=WAIT_SECONDS)
        except Exception as error:
            raise DeviceKeyError(f"The phone's key store couldn't be used: {error}") from error


def decode(text: object) -> bytes:
    """Return the secret in stored ``text`` (base64), refusing anything else."""
    if not isinstance(text, str) or not 0 < len(text) <= 2 * MAX_SECRET:
        raise DeviceKeyError("The kept secret is the wrong size.")
    try:
        secret = base64.b64decode(text.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error) as error:
        raise DeviceKeyError("The kept secret is damaged.") from error
    if not 0 < len(secret) <= MAX_SECRET:
        raise DeviceKeyError("The kept secret is the wrong size.")
    return secret
