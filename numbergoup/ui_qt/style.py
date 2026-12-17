"""The Qt stylesheet, built from the shared palettes so both UIs look the same."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import (
    BODY_LARGE,
    BODY_MEDIUM,
    BODY_SMALL,
    CORNER_L,
    CORNER_M,
    CORNER_S,
    CORNER_XS,
    DISPLAY,
    HEADLINE,
    LABEL_LARGE,
    LABEL_MEDIUM,
    SMALLEST_TEXT,
    SPACE_M,
    SPACE_S,
    TITLE_LARGE,
    TITLE_MEDIUM,
    TITLE_SMALL,
    roles,
)

SANS = '"DM Sans", "Segoe UI", "Helvetica Neue", "DejaVu Sans", sans-serif'
SERIF = '"DM Serif Display", Georgia, "DejaVu Serif", serif'
MONO = 'Consolas, "Cascadia Mono", Menlo, "DejaVu Sans Mono", monospace'


def stylesheet(palette: Palette) -> str:
    """Return the stylesheet for ``palette``.

    Widgets pick styles by object name (``#card``, ``#heading``) and by the
    ``kind`` property on buttons (primary, secondary, choice, danger, link).
    """
    p = palette
    r = roles(palette)
    return f"""
    QWidget {{ font-family: {SANS}; font-size: {BODY_MEDIUM.size}px; color: {p.text}; }}
    QWidget#page {{ background: {p.bg}; }}
    QFrame#card {{
        background: {p.surface}; border: 1px solid {p.border}; border-radius: {CORNER_L}px;
    }}
    QWidget#cardPage {{ background: transparent; }}
    QFrame#banner {{
        background: {r.banner}; border: 1px solid {p.border}; border-bottom: 1px solid {p.primary};
        border-top-left-radius: {CORNER_L}px; border-top-right-radius: {CORNER_L}px;
    }}
    QFrame#banner QLabel#heading {{ font-family: {SERIF}; color: {r.accent_text}; }}
    QFrame#banner[folded="true"] {{ border-radius: {CORNER_L}px; }}
    QLabel#appTitle {{ font-family: {SERIF}; font-size: {DISPLAY.size}px; color: {p.text}; }}
    QLabel#heading {{ font-size: {TITLE_MEDIUM.size}px; font-weight: {TITLE_MEDIUM.weight}; }}
    QLabel#subtitle {{ color: {p.muted}; }}
    QLabel#message {{ color: {p.muted}; font-size: {BODY_SMALL.size}px; }}
    QLabel#message[error="true"] {{ color: {p.red}; }}
    QLabel#recovery {{
        background: {p.primary_soft}; border-radius: 12px; color: {p.text};
        font-family: {MONO}; font-size: {BODY_LARGE.size}px; font-weight: 600;
    }}
    QLineEdit {{
        background: {p.field}; border: 1px solid {p.border}; border-radius: {CORNER_M}px;
        padding: 8px 12px; color: {p.text};
        selection-background-color: {p.primary}; selection-color: {p.on_primary};
    }}
    QLineEdit:focus {{ border: 1px solid {p.primary}; }}
    QPushButton {{
        border-radius: {CORNER_M}px; padding: 8px 16px; font-weight: 600;
        border: 1px solid transparent;
    }}
    QPushButton:focus {{ border: 1px solid {p.primary}; }}
    QPushButton[kind="primary"] {{ background: {p.primary}; color: {p.on_primary}; }}
    QPushButton[kind="primary"]:hover {{ background: {p.primary_hover}; }}
    QPushButton[kind="primary"]:disabled {{ background: {p.track}; color: {p.faint}; }}
    QPushButton[kind="secondary"] {{ background: {p.primary_soft}; color: {r.accent_text}; }}
    QPushButton[kind="secondary"]:hover {{ background: {mix(p.primary_soft, p.primary, 0.12)}; }}
    QPushButton[kind="choice"] {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border}; text-align: left;
        padding: 11px 16px;
    }}
    QPushButton[kind="choice"]:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QPushButton[kind="danger"] {{ background: {r.danger_fill}; color: {r.on_danger}; }}
    QPushButton[kind="danger"]:hover {{ background: {mix(r.danger_fill, "#000000", 0.15)}; }}
    QPushButton[kind="link"] {{
        background: transparent; color: {r.accent_text}; padding: 2px 6px; font-weight: 400;
    }}
    QPushButton[kind="link"]:hover {{ text-decoration: underline; }}
    QPushButton[kind="link"][danger="true"] {{ color: {p.red}; }}
    QCheckBox {{ color: {p.text}; spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px; border-radius: 4px; border: 1px solid {p.border};
        background: {p.field};
    }}
    QCheckBox::indicator:checked {{ background: {p.primary}; border: 1px solid {p.primary}; }}
    QLabel#small {{ color: {p.muted}; font-size: {BODY_SMALL.size}px; }}
    QLabel#faint {{ color: {p.muted}; font-size: {BODY_SMALL.size}px; }}
    QLabel#tiny {{ color: {p.muted}; font-size: {SMALLEST_TEXT}px; font-weight: 700; }}
    QLabel#strong {{ font-weight: 600; }}
    QLabel#cardTitle {{ font-size: 14px; font-weight: 600; }}
    QLabel#status {{ color: {p.muted}; font-size: {BODY_SMALL.size}px; }}
    QLabel#status[error="true"] {{ color: {p.red}; }}
    QLabel#name:hover {{ color: {r.accent_text}; }}
    QFrame#divider {{ background: {p.border}; }}
    QPushButton[kind="ghost"] {{
        background: {p.bg}; color: {p.muted}; border: 1px solid {p.border};
        padding: 6px 12px; font-size: {BODY_SMALL.size}px;
    }}
    QPushButton[kind="ghost"]:hover {{ background: {p.surface}; }}
    QPushButton[kind="ghost"][on="true"] {{ color: {r.accent_text}; }}
    QPushButton[kind="primary"][size="small"] {{
        padding: 4px 12px; font-size: {LABEL_MEDIUM.size}px;
    }}
    QPushButton[kind="picker"] {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border};
        padding: 6px 10px; font-size: {BODY_SMALL.size}px;
    }}
    QPushButton[kind="picker"]:hover {{ background: {p.hover}; }}
    QPushButton[kind="arrow"] {{
        background: transparent; color: {p.muted}; padding: 0 8px;
        font-size: {TITLE_LARGE.size}px; font-weight: 400;
    }}
    QPushButton[kind="arrow"]:hover {{ background: {p.hover}; }}
    QPushButton[kind="secondary"][size="small"] {{
        padding: 4px 12px; font-size: {LABEL_MEDIUM.size}px;
    }}
    QScrollArea, QWidget#galleryInner {{ background: transparent; }}
    QPushButton#gridArrow {{
        background: transparent; color: {r.accent_text}; border: 1px solid {p.border};
        border-radius: 8px; padding: 0 12px; min-height: 24px; font-size: 16px;
        font-weight: 600;
    }}
    QPushButton#gridArrow:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QPushButton#gridArrow:disabled {{ color: {p.faint}; }}
    QPushButton#pageDot {{ background: {p.border}; border: none; border-radius: 4px; padding: 0; }}
    QPushButton#pageDot:hover {{ background: {p.faint}; }}
    QPushButton#slotNotice {{
        background: {p.primary_soft}; color: {p.text}; border: 1px solid {p.border};
        border-radius: 8px; padding: 4px 10px; font-size: {SMALLEST_TEXT}px; text-align: left;
    }}
    QPushButton#slotNotice:hover {{ border: 1px solid {p.primary}; }}
    QPushButton#pageDot[current="true"] {{ background: {p.primary}; }}
    QLabel#pageCount {{ color: {p.muted}; font-size: {SMALLEST_TEXT}px; }}
    QPushButton[kind="date"] {{
        background: transparent; color: {p.text}; font-family: {SERIF};
        font-size: {TITLE_LARGE.size}px;
        font-weight: 400; padding: 2px 12px;
    }}
    QPushButton[kind="date"]:hover {{ background: {p.hover}; }}
    QPushButton[kind="secondary"]:disabled {{ background: {p.track}; color: {p.faint}; }}
    QCalendarWidget QWidget {{ alternate-background-color: {p.field}; }}
    QCalendarWidget QAbstractItemView {{
        background: {p.surface}; color: {p.text}; selection-background-color: {p.primary};
        selection-color: {p.on_primary};
    }}
    QCalendarWidget QToolButton {{ color: {p.text}; background: transparent; font-weight: 600; }}
    QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {p.surface}; }}
    QMenu {{
        background: {p.surface}; color: {p.text}; border: 1px solid {p.border};
        border-radius: 8px; padding: 4px;
    }}
    QMenu::item {{ padding: 8px 24px; border-radius: {CORNER_S}px; }}
    QMenu::item:selected {{ background: {p.primary}; color: {p.on_primary}; }}
    QMenu::separator {{ height: 1px; background: {p.border}; margin: 4px 8px; }}
    QSlider::groove:horizontal {{
        height: 4px; background: {p.border}; border-radius: {CORNER_XS}px;
    }}
    QSlider::sub-page:horizontal {{ background: {p.primary}; border-radius: {CORNER_XS}px; }}
    QSlider::handle:horizontal {{
        width: 12px; height: 12px; margin: -6px 0; border-radius: 8px;
        background: {p.surface}; border: 2px solid {p.primary};
    }}
    QSlider[muted="true"]::sub-page:horizontal {{ background: {p.faint}; }}
    QSlider[muted="true"]::handle:horizontal {{ border: 2px solid {p.faint}; }}
    {square_stylesheet(p)}
    {games_stylesheet(p)}
    {calendar_stylesheet(p)}
    {budget_stylesheet(p)}
    {pressed_stylesheet(p)}
    {tooltip_stylesheet(p)}
    """


def pressed_stylesheet(p: Palette) -> str:
    """Return how buttons look while pressed: a shade deeper than their hover.

    Last in the stylesheet, so a press wins over a hover. Instant, so it is the same
    at every Animations level.
    """
    r = roles(p)
    deeper = mix(p.primary_soft, p.primary, 0.24)
    return f"""
    QPushButton[kind="primary"]:pressed {{ background: {mix(p.primary, "#000000", 0.18)}; }}
    QPushButton[kind="secondary"]:pressed {{ background: {deeper}; }}
    QPushButton[kind="danger"]:pressed {{ background: {mix(r.danger_fill, "#000000", 0.28)}; }}
    QPushButton[kind="choice"]:pressed, QPushButton[kind="picker"]:pressed,
    QPushButton[kind="ghost"]:pressed, QPushButton[kind="arrow"]:pressed,
    QPushButton[kind="date"]:pressed, QPushButton[kind="bar"]:pressed,
    QPushButton#gridArrow:pressed {{ background: {p.primary_soft}; }}
    QPushButton[kind="bar"][accent="true"]:pressed {{
        background: {mix(p.primary, "#000000", 0.18)};
    }}
    QPushButton[kind="link"]:pressed {{ color: {p.primary_hover}; }}
    """


def tooltip_stylesheet(p: Palette) -> str:
    """Return the tooltips' style: the raised surface, a hairline of the highlight round it.

    Tooltips are windows of their own and take the stylesheet of the widget they are
    shown for; :class:`~numbergoup.ui_qt.widgets.tip.ThemedTips` shows each for the
    nearest themed page or window (whose stylesheet, :func:`stylesheet`, includes this),
    so a widget's own colours never leak into its tip.
    """
    edge = mix(p.border, p.primary, 0.65)
    return (
        # Both names: Qt's tooltip label is a QLabel too, and the id outranks the page's
        # label rules, so its padding and size always hold.
        f"QToolTip, QLabel#qtooltip_label {{ background: {p.raised}; color: {p.text};"
        f" border: 1px solid {edge};"
        f" padding: {SPACE_S}px {SPACE_M}px; font-size: {BODY_SMALL.size}px; }}"
    )


def rgba(colour: str, alpha: float) -> str:
    """Return ``#RRGGBB`` as a stylesheet ``rgba()`` with ``alpha`` (0 to 1)."""
    red, green, blue = (int(colour[index : index + 2], 16) for index in (1, 3, 5))
    return f"rgba({red}, {green}, {blue}, {round(alpha * 255)})"


def budget_stylesheet(p: Palette) -> str:
    """Return the styles for the budget (goal cards, growth, plan bars) and the Quest Board."""
    r = roles(p)
    return f"""
    QProgressBar#budget {{
        background: {p.track}; border: none; border-radius: {CORNER_XS}px; max-height: 8px;
    }}
    QProgressBar#budget::chunk {{ background: {p.primary}; border-radius: {CORNER_XS}px; }}
    QProgressBar#budget[flow="income"]::chunk {{ background: {p.green}; }}
    QProgressBar#budget[over="true"]::chunk {{ background: {p.red}; }}
    QLabel#budgetLeft {{ color: {p.text}; font-size: {TITLE_LARGE.size}px; font-weight: 700; }}
    QLabel#budgetLeft[over="true"] {{ color: {p.red}; }}
    QFrame#goalCard, QFrame#growthStrip, QFrame#questRow {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: 12px;
    }}
    QFrame#goalCard[reached="true"], QFrame#questRow[reached="true"] {{
        border: 1px solid {p.green};
    }}
    QFrame#questRow:hover {{ border: 1px solid {p.primary}; }}
    QLabel#stageHeading {{
        color: {p.muted}; font-size: {SMALLEST_TEXT}px; font-weight: 700; padding-top: 8px;
    }}
    QFrame#questStep {{ background: {p.raised}; border-radius: {CORNER_M}px; }}
    QLabel#stepTitle {{ font-size: {BODY_MEDIUM.size}px; }}
    QLabel#stepTitle[done="true"] {{ color: {p.muted}; text-decoration: line-through; }}
    QLabel#goalName {{ font-size: {TITLE_SMALL.size}px; font-weight: {TITLE_SMALL.weight}; }}
    QLabel#goalShare {{ color: {r.accent_text}; font-weight: 700; }}
    QProgressBar#goal {{
        background: {p.track}; border: none; border-radius: 4px; max-height: 8px;
    }}
    QProgressBar#goal::chunk {{ background: {p.primary}; border-radius: 4px; }}
    QProgressBar#goal[reached="true"]::chunk {{ background: {p.green}; }}
    """


def calendar_stylesheet(p: Palette) -> str:
    """Return the styles for the calendar: Coming up, the month's day cells, the day's side."""
    r = roles(p)
    return f"""
    QLabel#upcomingDay {{
        color: {p.muted}; font-size: {SMALLEST_TEXT}px; font-weight: 700;
        padding: 6px 0 0 2px;
    }}
    QLabel#upcomingDay[today="true"] {{ color: {r.accent_text}; }}
    QFrame#upcomingLine, QFrame#eventRow {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: {CORNER_M}px;
    }}
    QFrame#upcomingLine:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QLabel#upcomingMark {{
        color: {r.accent_text}; font-size: {BODY_SMALL.size}px; font-weight: 700;
    }}
    QFrame#upcomingLine[note="true"] QLabel#upcomingMark {{ color: {p.faint}; }}
    QFrame#upcomingLine[note="true"] QLabel#upcomingText {{ color: {p.muted}; }}
    QFrame#dayCell {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: {CORNER_M}px;
    }}
    QFrame#dayCell:hover {{ border: 1px solid {p.primary}; }}
    QFrame#dayCell[other="true"] {{ background: transparent; }}
    QFrame#dayCell[other="true"] QLabel#dayNumber {{ color: {p.faint}; }}
    QFrame#dayCell[picked="true"] {{
        background: {p.primary_soft}; border: 2px solid {p.primary};
    }}
    QLabel#dayNumber {{ font-size: {BODY_MEDIUM.size}px; font-weight: 600; padding: 0 2px; }}
    QLabel#dayNumber[today="true"] {{
        background: {p.primary}; color: {p.on_primary}; border-radius: {CORNER_S}px;
        padding: 0 6px;
    }}
    QLabel#cellEvent {{ color: {p.text}; font-size: {SMALLEST_TEXT}px; }}
    QLabel#cellNote {{ color: {p.muted}; font-size: {SMALLEST_TEXT}px; }}
    QLabel#noteRow {{ color: {p.text}; padding: 2px 4px; }}
    """


def games_stylesheet(p: Palette) -> str:
    """Return the styles for the games: the Side Quests' cards, the pages and their choices."""
    r = roles(p)
    return f"""
    QLabel#pageTitle {{ font-family: {SERIF}; font-size: {DISPLAY.size}px; color: {p.text}; }}
    QFrame#roomCard {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: 16px;
    }}
    QFrame#roomCard[built="true"] {{ border: 1px solid {p.green}; }}
    QFrame#roomCard[built="true"]:hover, QFrame#roomCard[built="true"]:focus {{
        background: {p.primary_soft}; border: 2px solid {p.primary};
    }}
    QLabel#roomIcon {{ font-size: 24px; border-radius: 12px; }}
    QLabel#built {{ color: {p.green}; font-weight: 600; }}
    QProgressBar#growth {{
        background: {p.track}; border: none; border-radius: 4px; max-height: 8px;
    }}
    QProgressBar#growth::chunk {{ background: {p.green}; border-radius: 4px; }}
    QFrame#plotCard {{
        background: {p.raised}; border: 1px solid {p.border}; border-radius: {CORNER_M}px;
    }}
    QFrame#plotCard[ready="true"] {{ border: 2px solid {p.green}; }}
    QFrame#plotCard[locked="true"] {{ background: transparent; border: 1px dashed {p.border}; }}
    QLabel#plotIcon {{ font-size: {DISPLAY.size}px; }}
    QPushButton[kind="choice"] {{
        background: {p.field}; color: {p.text}; border: 1px solid {p.border}; padding: 7px 14px;
    }}
    QPushButton[kind="choice"]:hover {{ border: 1px solid {p.primary}; }}
    QPushButton[kind="choice"]:checked {{
        background: {p.primary_soft}; color: {r.accent_text}; border: 2px solid {p.primary};
        font-weight: 600; padding: 6px 13px; /* the thicker border, inside the same box */
    }}
    QPushButton[kind="choice"]:disabled {{ color: {p.faint}; border: 1px dashed {p.border}; }}
    QLabel#strikePip {{ border-radius: {CORNER_S}px; background: {p.track}; }}
    QLabel#strikePip[score="miss"] {{ background: {p.red}; }}
    QLabel#strikePip[score="hit"] {{ background: {p.amber}; }}
    QLabel#strikePip[score="sweet"] {{ background: {p.green}; }}
    QPushButton#slideTile {{
        background: {p.raised}; color: {p.text}; border: 1px solid {p.border};
        border-radius: 12px; font-family: {SERIF}; font-size: {HEADLINE.size}px;
    }}
    QPushButton#slideTile:enabled:hover {{ border: 2px solid {p.primary}; }}
    QPushButton#slideTile:disabled {{ color: {p.text}; }}
    QPushButton#slideTile[home="true"] {{ border: 2px solid {p.green}; }}
    QPushButton#slideTile[gap="true"] {{ background: {p.track}; border: none; }}
    """


def square_stylesheet(p: Palette) -> str:
    """Return the styles for the Town Square's title bar (with its coin) and Unlock Mode."""
    r = roles(p)
    return f"""
    QFrame#titleBar {{
        background: {p.surface}; border: 1px solid {p.border}; border-radius: {CORNER_L}px;
    }}
    QLabel#kicker {{ color: {r.accent_text}; font-size: {BODY_SMALL.size}px; font-weight: 700; }}
    QLabel#squareTitle {{ font-family: {SERIF}; font-size: {DISPLAY.size}px; color: {p.text}; }}
    QLabel#titleCoin {{ font-family: {SERIF}; font-size: {HEADLINE.size}px; color: {p.amber}; }}
    QLabel#titleInfo {{ color: {p.muted}; font-size: {BODY_MEDIUM.size}px; }}
    QPushButton[kind="bar"] {{
        background: {p.bg}; color: {p.text}; border: 1px solid {p.border};
        padding: 12px 20px; font-size: {LABEL_LARGE.size}px;
    }}
    QPushButton[kind="bar"]:hover {{ background: {p.hover}; border: 1px solid {p.primary}; }}
    QPushButton[kind="bar"][on="true"] {{
        background: {p.primary_soft}; color: {r.accent_text}; border: 1px solid {p.primary};
    }}
    QPushButton[kind="bar"]::menu-indicator {{ image: none; width: 0; }}
    QPushButton[kind="bar"][accent="true"] {{
        background: {p.primary}; color: {p.on_primary}; border: 1px solid {p.primary};
    }}
    QPushButton[kind="bar"][accent="true"]:hover {{ background: {p.primary_hover}; }}
    QMenu QLabel#small {{ padding: 0 0 0 2px; }}
    QFrame#unlockOverlay {{
        background: {rgba(p.surface, 0.86)}; border: 2px dashed {p.primary};
        border-radius: {CORNER_L}px;
    }}
    QLabel#unlockHandle {{ color: {r.accent_text}; font-size: {HEADLINE.size}px; }}
    QLabel#unlockName {{ font-size: {TITLE_MEDIUM.size}px; font-weight: 600; }}
    QLabel#resizeGrip {{ color: {r.accent_text}; }}
    """


def set_kind(widget: QWidget, **properties: object) -> None:
    """Set style properties (such as ``kind="primary"``) and re-apply the stylesheet."""
    for name, value in properties.items():
        widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
