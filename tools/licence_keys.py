"""The seller's licence keys: the signing key, and batches of keys to sell.

Two commands, both asking for the signing key's password (never on the command line):

``task licence:signing-key``
    Makes the signing key once, locked under a password, in your home folder
    (``numbergoup-licence-signing.pem``), and writes its public half into the app
    (``numbergoup/data/licence-public.key``) to commit. Keep the signing key and
    its password safe and backed up, like the Android keystore: keys can't be made
    without it, and anyone who has it can make them.

``task licence:keys -- 100``
    Makes 100 keys for the full edition, one per line, in
    ``numbergoup-licence-keys-<first>-<last>.txt`` in your home folder, ready to
    upload to the store. Each key's serial number, edition and day go in a ledger
    beside it (``numbergoup-licence-ledger.csv``), so serials never repeat and a
    key shared publicly can be found and blocked (``BLOCKED_SERIALS``).

Nothing secret is ever written inside this repository: both commands refuse to.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sealbox.licence import (  # noqa: E402 - after the path is set
    Licence,
    LicenceError,
    lock_signing_key,
    make_key,
    new_signing_key,
    public_key_of,
    unlock_signing_key,
)

from numbergoup.licensing import FULL, PUBLIC_KEY_FILE, STYLE, check_key  # noqa: E402

HOME = Path.home()
SIGNING_KEY = HOME / "numbergoup-licence-signing.pem"
LEDGER = HOME / "numbergoup-licence-ledger.csv"
PUBLIC_KEY = ROOT / "numbergoup" / "data" / PUBLIC_KEY_FILE
MIN_PASSWORD = 12
MAX_BATCH = 10_000


class ToolError(Exception):
    """Something the seller has to fix, said plainly."""


def outside_repository(path: Path) -> Path:
    """Return ``path`` (resolved) if it's outside this repository; refuse it otherwise."""
    resolved = path.resolve()
    if resolved.is_relative_to(ROOT.resolve()):
        raise ToolError(f"{path} is inside the repository: keep secrets out of it.")
    return resolved


def make_signing_key(target: Path, public: Path, password: str) -> bytes:
    """Make the signing key, locked under ``password``, at ``target``; write its public half.

    Returns the public key. Refuses to replace a signing key already there (keys sold
    under it would stop working).
    """
    target = outside_repository(target)
    if target.exists():
        raise ToolError(f"{target} is there already: the keys sold depend on it.")
    if len(password) < MIN_PASSWORD:
        raise ToolError(f"Use a password of at least {MIN_PASSWORD} characters.")
    private, public_key = new_signing_key()
    target.write_bytes(lock_signing_key(private, password))
    public.write_text(public_key.hex() + "\n", encoding="ascii", newline="\n")
    return public_key


def next_serial(ledger: Path) -> int:
    """Return the serial after the last one in ``ledger`` (1 if there's none)."""
    if not ledger.exists():
        return 1
    with ledger.open(newline="", encoding="utf-8") as rows:
        serials = [int(row["serial"]) for row in csv.DictReader(rows)]
    return max(serials, default=0) + 1


def make_keys(
    signing_key: Path,
    password: str,
    count: int,
    folder: Path,
    *,
    edition: str = FULL,
    today: date | None = None,
) -> Path:
    """Make ``count`` keys for ``edition`` in a file in ``folder``; note them in its ledger.

    Each key is checked as the app checks it before it's written. Returns the file.
    """
    if not 0 < count <= MAX_BATCH:
        raise ToolError(f"Make from 1 to {MAX_BATCH} keys at a time.")
    folder = outside_repository(folder)
    try:
        private = unlock_signing_key(outside_repository(signing_key).read_bytes(), password)
    except FileNotFoundError as error:
        raise ToolError(f"There's no signing key at {signing_key}.") from error
    except LicenceError as error:
        raise ToolError(str(error)) from error
    ledger = folder / LEDGER.name
    first = next_serial(ledger)
    issued = today or date.today()
    keys = []
    for serial in range(first, first + count):
        key = make_key(private, Licence(edition, serial, issued), STYLE)
        check_key(key, public_key_of(private))
        keys.append(key)
    target = folder / f"numbergoup-licence-keys-{first}-{first + count - 1}.txt"
    target.write_text("\n".join(keys) + "\n", encoding="ascii", newline="\n")
    new_ledger = not ledger.exists()
    with ledger.open("a", newline="", encoding="utf-8") as rows:
        writer = csv.writer(rows)
        if new_ledger:
            writer.writerow(["serial", "edition", "issued", "file"])
        for serial in range(first, first + count):
            writer.writerow([serial, edition, issued.isoformat(), target.name])
    return target


def ask_password(*, twice: bool) -> str:
    """Ask for the signing key's password without showing it (twice for a new one)."""
    password = getpass.getpass("Signing key password: ")
    if twice and getpass.getpass("Same password again: ") != password:
        raise ToolError("The passwords don't match.")
    return password


def main(argv: list[str] | None = None) -> int:
    """Run the command named on the command line."""
    parser = argparse.ArgumentParser(description="The seller's licence keys.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("signing-key", help="make the signing key (once)")
    keys = commands.add_parser("keys", help="make a batch of keys to sell")
    keys.add_argument("count", type=int, help="how many keys")
    keys.add_argument("--edition", default=FULL, help="the edition (default: full)")
    args = parser.parse_args(argv)
    try:
        if args.command == "signing-key":
            make_signing_key(SIGNING_KEY, PUBLIC_KEY, ask_password(twice=True))
            print(f"Made {SIGNING_KEY}: back it up, with its password.")
            print(f"Wrote {PUBLIC_KEY.relative_to(ROOT)}: commit it.")
        else:
            password = ask_password(twice=False)
            target = make_keys(SIGNING_KEY, password, args.count, HOME, edition=args.edition)
            print(f"Wrote {args.count} keys to {target} (noted in {LEDGER.name}).")
    except (ToolError, OSError, ValueError) as error:
        print(f"licence_keys: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
