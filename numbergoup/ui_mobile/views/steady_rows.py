"""A scrolling list's rows, kept when the screen is redrawn.

A screen redraws by building its controls afresh. Put straight into a
``ListView``, every row is a new control, and Flet sends the phone all of them
(choosing Weeklies on the Town Square sent 9.5 KB). Here the list's rows are
kept, one for each place in the list, and a redraw changes only what is inside
each, so Flet sends only what changed (under 0.5 KB).

The list keeping its place on a tap is the app's doing: it holds each screen in
a container of its own (see ``app_parts.screens``).
"""

from __future__ import annotations

from collections.abc import Sequence

import flet as ft


class SteadyRows:
    """The rows of ``view``, kept across redraws; :meth:`show` fills them."""

    def __init__(self, view: ft.ListView) -> None:
        """Keep ``view``'s rows from now on (it should start empty)."""
        self.view = view

    def show(self, controls: Sequence[ft.Control]) -> None:
        """Show ``controls`` in the list, one in each kept row, in order.

        Rows are added when there are more controls than before and dropped from
        the end when there are fewer, so everything above stays where it was.
        """
        rows = self.view.controls
        while len(rows) < len(controls):
            rows.append(ft.Container())
        del rows[len(controls) :]
        for row, control in zip(rows, controls, strict=True):
            if not isinstance(row, ft.Container):  # (someone else filled the list)
                raise TypeError("SteadyRows needs a list only it fills")
            if row.content is not control:
                row.content = control
