"""What's said when a missed weekly duty is done late (both UIs)."""

from __future__ import annotations

DO_LATE = "Do it late"
NOT_NOW = "Not now"


def late_question(title: str, late: str) -> tuple[str, str]:
    """Return the heading and question asked before doing ``title`` late (it ``late``).

    ``late`` says when it was due, such as ``was due Monday``.
    """
    return (
        "Do it late?",
        f"{title} {late}. Do it now anyway? It counts for that day, with its full XP and coin.",
    )
