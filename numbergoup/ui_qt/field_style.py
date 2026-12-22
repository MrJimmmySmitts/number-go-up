"""The styles for what's typed or picked in, and the windows asking for it (Qt).

The app's stylesheet gives all text a colour, so anything Qt draws on a background of its
own needs that set here too: left out, it's the computer's, light or dark whatever the
theme is (Magical Locks' first tester couldn't read its drop-downs).
"""

from __future__ import annotations

from sketchkit.palette import Palette

from numbergoup.design import CORNER_M, SPACE_M, SPACE_S


def fields_stylesheet(p: Palette) -> str:
    """Return the styles for text fields, drop-downs with their lists, and dialogs.

    ``DropDown`` is arcadeshell's, which draws its own arrow: a plain combo box (the one Qt
    makes to ask for a choice) keeps the system's.
    """
    return f"""
    QDialog {{ background: {p.surface}; }}
    QLineEdit, QPlainTextEdit {{
        background: {p.field}; border: 1px solid {p.border}; border-radius: {CORNER_M}px;
        padding: {SPACE_S}px {SPACE_M}px; color: {p.text};
        selection-background-color: {p.primary}; selection-color: {p.on_primary};
    }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {p.primary}; }}
    QComboBox {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border};
        border-radius: {CORNER_M}px; padding: {SPACE_S}px {SPACE_M}px;
    }}
    QComboBox:hover, QComboBox:focus {{ border: 1px solid {p.primary}; }}
    QComboBox:disabled {{ color: {p.faint}; }}
    QComboBox QLineEdit {{ background: transparent; border: none; padding: 0; }}
    QComboBox QAbstractItemView {{
        background: {p.surface}; color: {p.text}; border: 1px solid {p.border};
        selection-background-color: {p.primary}; selection-color: {p.on_primary};
    }}
    DropDown {{ qproperty-ownArrow: true; }}
    DropDown::drop-down {{ border: none; width: 28px; }}
    """
