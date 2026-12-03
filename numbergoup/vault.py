"""Encryption: password and recovery keys, and sealing data with AES-256-GCM.

Each profile has a random 256-bit *data key* that encrypts its database and
backups. The data key is stored twice, each copy sealed with AES-256-GCM:

* under a key derived from the password with scrypt, and
* under a key derived from the recovery code with HKDF (the code is random and
  long, so it doesn't need a slow derivation).

Changing the password only re-seals the data key; the data isn't re-encrypted.
A sealed blob is ``MAGIC + nonce + ciphertext-with-tag``. Each seal binds a
*context* (such as ``data:<profile id>``) as associated data, so a blob can't
be swapped between profiles or roles without failing to open.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import secrets
import unicodedata
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAGIC = b"NGU\x01"
NONCE_SIZE = 12
TAG_SIZE = 16
KEY_SIZE = 32
SALT_SIZE = 16
RECOVERY_BYTES = 20  # 160 bits -> 32 base32 characters
RECOVERY_GROUP = 4
KEYFILE_FORMAT = 1
_RECOVERY_INFO = b"numbergoup recovery key v1"
_RECOVERY_LOOKALIKES = str.maketrans("018", "OIB")
_BASE32 = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")


class DecryptionError(Exception):
    """A sealed blob couldn't be opened: wrong key, wrong context, or damaged."""


@dataclass(frozen=True)
class ScryptCost:
    """scrypt work factors. The default takes ~128 MB and a fraction of a second."""

    n: int = 2**17
    r: int = 8
    p: int = 1

    @property
    def maxmem(self) -> int:
        """Return a memory limit comfortably above what these factors need."""
        return 256 * self.r * (self.n + self.p)


def seal(key: bytes, plaintext: bytes, context: bytes) -> bytes:
    """Encrypt and authenticate ``plaintext``, bound to ``context``."""
    nonce = os.urandom(NONCE_SIZE)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, plaintext, MAGIC + context)


def unseal(key: bytes, blob: bytes, context: bytes) -> bytes:
    """Decrypt a blob made by :func:`seal`, or raise :class:`DecryptionError`."""
    header = len(MAGIC) + NONCE_SIZE
    if len(blob) < header + TAG_SIZE or not blob.startswith(MAGIC):
        raise DecryptionError("This isn't a Number Go Up encrypted file.")
    nonce = blob[len(MAGIC) : header]
    try:
        return AESGCM(key).decrypt(nonce, blob[header:], MAGIC + context)
    except InvalidTag as error:
        raise DecryptionError("The key doesn't fit, or the file is damaged.") from error


class Sealer:
    """Seals and opens one profile's data with its data key."""

    def __init__(self, key: bytes, context: bytes) -> None:
        """Use ``key`` for blobs bound to ``context``."""
        if len(key) != KEY_SIZE:
            raise ValueError("Data keys are 32 bytes.")
        self._key = key
        self._context = context

    def seal(self, plaintext: bytes) -> bytes:
        """Encrypt ``plaintext``."""
        return seal(self._key, plaintext, self._context)

    def unseal(self, blob: bytes) -> bytes:
        """Decrypt ``blob``."""
        return unseal(self._key, blob, self._context)

    def derive(self, salt: bytes, info: bytes) -> bytes:
        """Return a new key derived from the data key, for one ``info`` purpose.

        The data key itself never leaves this object; a derived key can't be
        turned back into it.
        """
        return derive_key(self._key, salt, b"data key: " + info)


def derive_key(secret: bytes, salt: bytes, info: bytes) -> bytes:
    """Derive a 256-bit key from ``secret`` with HKDF-SHA256."""
    return HKDF(hashes.SHA256(), KEY_SIZE, salt=salt, info=info).derive(secret)


def password_key(password: str, salt: bytes, cost: ScryptCost) -> bytes:
    """Stretch ``password`` into a 256-bit key with scrypt."""
    normalised = unicodedata.normalize("NFKC", password).encode("utf-8")
    return hashlib.scrypt(
        normalised, salt=salt, n=cost.n, r=cost.r, p=cost.p, maxmem=cost.maxmem, dklen=KEY_SIZE
    )


def new_recovery_code() -> str:
    """Return a fresh recovery code like ``ABCD-EFGH-...`` (8 groups of 4)."""
    raw = base64.b32encode(secrets.token_bytes(RECOVERY_BYTES)).decode("ascii")
    return "-".join(raw[i : i + RECOVERY_GROUP] for i in range(0, len(raw), RECOVERY_GROUP))


def normalise_recovery_code(text: str) -> str:
    """Return the code's 32 characters, forgiving case, spaces, dashes and 0/1/8.

    Raises ``ValueError`` if what's left can't be a recovery code.
    """
    cleaned = "".join(ch for ch in text.upper() if ch.isalnum()).translate(_RECOVERY_LOOKALIKES)
    if len(cleaned) != RECOVERY_BYTES * 8 // 5 or not set(cleaned) <= _BASE32:
        raise ValueError("A recovery key is 32 letters and numbers, like ABCD-EFGH-...")
    return cleaned


def recovery_key(code: str, salt: bytes) -> bytes:
    """Derive a 256-bit key from a recovery code."""
    material = normalise_recovery_code(code).encode("ascii")
    return HKDF(hashes.SHA256(), KEY_SIZE, salt=salt, info=_RECOVERY_INFO).derive(material)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(text: Any) -> bytes:
    if not isinstance(text, str):
        raise TypeError("expected base64 text")
    return base64.b64decode(text, validate=True)


@dataclass(frozen=True)
class KeyFile:
    """A profile's data key, sealed under its password and under its recovery code."""

    profile_id: str
    cost: ScryptCost
    password_salt: bytes
    password_sealed: bytes
    recovery_salt: bytes
    recovery_sealed: bytes

    @classmethod
    def create(
        cls, profile_id: str, password: str, cost: ScryptCost
    ) -> tuple[KeyFile, bytes, str]:
        """Make a new data key. Returns the key file, the data key and the recovery code."""
        data_key = secrets.token_bytes(KEY_SIZE)
        code = new_recovery_code()
        recovery_salt = secrets.token_bytes(SALT_SIZE)
        sealed = seal(
            recovery_key(code, recovery_salt), data_key, _context("recovery", profile_id)
        )
        base = cls(profile_id, cost, b"", b"", recovery_salt, sealed)
        return base.with_password(data_key, password), data_key, code

    def with_password(self, data_key: bytes, password: str) -> KeyFile:
        """Return a copy where ``password`` (with a fresh salt) unlocks ``data_key``."""
        salt = secrets.token_bytes(SALT_SIZE)
        sealed = seal(
            password_key(password, salt, self.cost),
            data_key,
            _context("password", self.profile_id),
        )
        return KeyFile(
            self.profile_id, self.cost, salt, sealed, self.recovery_salt, self.recovery_sealed
        )

    def open_with_password(self, password: str) -> bytes:
        """Return the data key, or raise :class:`DecryptionError` if the password is wrong."""
        key = password_key(password, self.password_salt, self.cost)
        return unseal(key, self.password_sealed, _context("password", self.profile_id))

    def open_with_recovery(self, code: str) -> bytes:
        """Return the data key, or raise :class:`DecryptionError` if the code is wrong.

        Raises ``ValueError`` if ``code`` isn't shaped like a recovery code.
        """
        key = recovery_key(code, self.recovery_salt)
        return unseal(key, self.recovery_sealed, _context("recovery", self.profile_id))

    def to_json(self) -> str:
        """Serialise for ``keys.json``."""
        return json.dumps(
            {
                "format": KEYFILE_FORMAT,
                "profile": self.profile_id,
                "kdf": {"name": "scrypt", "n": self.cost.n, "r": self.cost.r, "p": self.cost.p},
                "password_salt": _b64(self.password_salt),
                "password_key": _b64(self.password_sealed),
                "recovery_salt": _b64(self.recovery_salt),
                "recovery_key": _b64(self.recovery_sealed),
            },
            indent=2,
        )

    @classmethod
    def from_json(cls, text: str) -> KeyFile:
        """Read ``keys.json``; raises ``ValueError`` if it's damaged or unsupported."""
        try:
            raw = json.loads(text)
            if raw["format"] != KEYFILE_FORMAT or raw["kdf"]["name"] != "scrypt":
                raise ValueError("This key file was made by a newer version.")
            kdf = raw["kdf"]
            cost = ScryptCost(int(kdf["n"]), int(kdf["r"]), int(kdf["p"]))
            # A tampered file mustn't be able to demand gigabytes of memory.
            if not (2**10 <= cost.n <= 2**20 and cost.n & (cost.n - 1) == 0) or not (
                1 <= cost.r <= 16 and 1 <= cost.p <= 4
            ):
                raise ValueError("The key file's settings are out of range.")
            return cls(
                str(raw["profile"]),
                cost,
                _unb64(raw["password_salt"]),
                _unb64(raw["password_key"]),
                _unb64(raw["recovery_salt"]),
                _unb64(raw["recovery_key"]),
            )
        except (KeyError, TypeError, binascii.Error, json.JSONDecodeError) as error:
            raise ValueError("The key file is damaged.") from error


def _context(role: str, profile_id: str) -> bytes:
    return f"{role}:{profile_id}".encode()


def data_context(profile_id: str) -> bytes:
    """Return the context a profile's database and backups are sealed under."""
    return _context("data", profile_id)
