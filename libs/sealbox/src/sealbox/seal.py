"""Sealing data with AES-256-GCM, bound to a context, in an app's own format.

A sealed blob is ``magic + nonce + ciphertext-with-tag``. The :class:`Format`
says the magic bytes that mark an app's blobs (they're also bound in, so a blob
from one app won't open in another). Each seal also binds a *context* (such as
``data:<profile id>``) as associated data, so a blob can't be swapped between
owners or roles without failing to open.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

NONCE_SIZE = 12
TAG_SIZE = 16
KEY_SIZE = 32


@dataclass(frozen=True)
class Format:
    """An app's sealed format: what marks its blobs, and how it derives recovery keys.

    Choose these once and never change them: data sealed under one format
    only opens under the same one.
    """

    name: str  # for messages: "This isn't a <name> encrypted file."
    magic: bytes  # the bytes every blob starts with (a version byte at the end helps)
    recovery_info: bytes  # the HKDF label a recovery code's key is derived under


class DecryptionError(Exception):
    """A sealed blob couldn't be opened: wrong key, wrong context, or damaged."""


def seal(key: bytes, plaintext: bytes, context: bytes, fmt: Format) -> bytes:
    """Encrypt and authenticate ``plaintext``, bound to ``context``."""
    nonce = os.urandom(NONCE_SIZE)
    return fmt.magic + nonce + AESGCM(key).encrypt(nonce, plaintext, fmt.magic + context)


def unseal(key: bytes, blob: bytes, context: bytes, fmt: Format) -> bytes:
    """Decrypt a blob made by :func:`seal`, or raise :class:`DecryptionError`."""
    header = len(fmt.magic) + NONCE_SIZE
    if len(blob) < header + TAG_SIZE or not blob.startswith(fmt.magic):
        raise DecryptionError(f"This isn't a {fmt.name} encrypted file.")
    nonce = blob[len(fmt.magic) : header]
    try:
        return AESGCM(key).decrypt(nonce, blob[header:], fmt.magic + context)
    except InvalidTag as error:
        raise DecryptionError("The key doesn't fit, or the file is damaged.") from error


class Sealer:
    """Seals and opens one owner's data with its data key."""

    def __init__(self, key: bytes, context: bytes, fmt: Format) -> None:
        """Use ``key`` for blobs bound to ``context``, in ``fmt``."""
        if len(key) != KEY_SIZE:
            raise ValueError("Data keys are 32 bytes.")
        self._key = key
        self._context = context
        self._format = fmt

    def seal(self, plaintext: bytes) -> bytes:
        """Encrypt ``plaintext``."""
        return seal(self._key, plaintext, self._context, self._format)

    def unseal(self, blob: bytes) -> bytes:
        """Decrypt ``blob``."""
        return unseal(self._key, blob, self._context, self._format)

    def derive(self, salt: bytes, info: bytes) -> bytes:
        """Return a new key derived from the data key, for one ``info`` purpose.

        The data key itself never leaves this object; a derived key can't be
        turned back into it.
        """
        return derive_key(self._key, salt, b"data key: " + info)


def derive_key(secret: bytes, salt: bytes, info: bytes) -> bytes:
    """Derive a 256-bit key from ``secret`` with HKDF-SHA256."""
    return HKDF(hashes.SHA256(), KEY_SIZE, salt=salt, info=info).derive(secret)
