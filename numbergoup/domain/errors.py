"""Errors meant to be shown to the user."""

from __future__ import annotations


class UserError(Exception):
    """A problem the user can fix; its message is shown in the status bar."""
