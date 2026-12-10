"""Run a SQL script inside the open transaction, as ``executescript`` won't.

``sqlite3``'s ``executescript`` commits first and then runs each statement in a
commit of its own. Building a new database that way waits on the disk for every
table, index and trigger; :func:`run_script` runs them one by one in the caller's
transaction, so the whole schema is written once, or not at all.
"""

from __future__ import annotations

import sqlite3


def statements(script: str) -> list[str]:
    """Split ``script`` into whole statements.

    It splits at every ``;`` and joins pieces back until SQLite calls them complete,
    so a trigger's body and a ``;`` inside quotes stay in their statement.
    """
    found: list[str] = []
    current = ""
    for piece in script.split(";"):
        current += piece + ";"
        if sqlite3.complete_statement(current):
            if current.strip(" \t\r\n;"):
                found.append(current.strip())
            current = ""
    if current.strip(" \t\r\n;"):
        raise ValueError("The script ends partway through a statement.")
    return found


def run_script(connection: sqlite3.Connection, script: str) -> None:
    """Run every statement in ``script`` on ``connection``, without committing."""
    for statement in statements(script):
        connection.execute(statement)
