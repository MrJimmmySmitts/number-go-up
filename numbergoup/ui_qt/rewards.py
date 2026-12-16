"""Reward effects (Qt): XP and coin chips that float up from a finished task, and the toast."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette, mix

from numbergoup.design import SMALLEST_TEXT, SPACE_M, SPACE_XL, SPACE_XS
from numbergoup.domain.milestones import Size
from numbergoup.domain.progress import Outcome
from numbergoup.motion import moves
from numbergoup.palette import rarity_colour, tint
from numbergoup.sound import SoundPlayer
from numbergoup.ui_qt import motion
from numbergoup.ui_qt.pictures import show_coins
from numbergoup.ui_qt.widgets.coins import burst_coins
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.sparks import BIG, SMALL, burst
from numbergoup.wording.coin import coin_text
from numbergoup.wording.moments import RARE_LOOT, Showing, moment_of

COMBO_SHOWN = 3
"""The shortest combo whose length floats up with the reward."""
FLASH_MS = 360
FLASH_OPACITY = 0.22
FLOAT_MS = 800
FLOAT_RISE = 36
TOAST_MS = 3200


def celebration(outcome: Outcome, palette: Palette) -> tuple[list[str], list[str], str] | None:
    """Return the toast's headings, lines and fill colour, or ``None`` if nothing to celebrate.

    The words are :func:`~numbergoup.wording.moments.moment_of`'s, shared with the
    phone; Epic and Legendary loot is filled in its rarity's colour.
    """
    moment = moment_of(outcome)
    if not moment.lines:
        return None
    fill = palette.primary
    if outcome.rarity in RARE_LOOT and outcome.task is not None:
        fill = rarity_colour(outcome.rarity, palette)
    return list(moment.headings), list(moment.lines), fill


def float_awards(
    parent: QWidget, origin: QPoint, outcome: Outcome, palette: Palette, combo: int = 0
) -> QWidget:
    """Show the XP and coin earned rising from ``origin`` (in ``parent``'s coordinates).

    A critical's coin says so, the first task of the day is welcomed, and a combo of
    :data:`COMBO_SHOWN` or more tasks shows its length.

    Below Full Animations they don't rise: they show where the task was for the same
    time, then go.
    """
    holder = QWidget(parent)
    holder.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    if outcome.xp:
        row.addWidget(Pill(f"+{outcome.xp} XP", palette.on_primary, palette.primary))
    if outcome.coin:
        coin = f"+{coin_text(outcome.coin)}" + ("  ×2" if outcome.critical else "")
        row.addWidget(Pill(coin, palette.on_primary, palette.amber))
    if combo >= COMBO_SHOWN:
        row.addWidget(Pill(f"combo ×{combo}", palette.primary, tint(palette.primary, palette)))
    if outcome.first_today:
        row.addWidget(Pill("first of the day", palette.primary, tint(palette.primary, palette)))
    if outcome.bonus_percent:
        row.addWidget(
            Pill(f"streak +{outcome.bonus_percent}%", palette.amber, tint(palette.amber, palette))
        )
    holder.adjustSize()
    x = min(origin.x(), max(parent.width() - holder.width() - 8, 0))
    start = QPoint(x, origin.y())
    holder.move(start)
    holder.show()
    holder.raise_()
    if not moves(motion.level()):
        gone = QTimer(holder)  # owned by the chips: never fires after they're gone
        gone.setSingleShot(True)
        gone.timeout.connect(holder.deleteLater)
        gone.start(FLOAT_MS)
        return holder
    rise = QPropertyAnimation(holder, b"pos", holder)  # owned by the chips: gone with them
    rise.setDuration(FLOAT_MS)
    rise.setStartValue(start)
    rise.setEndValue(start - QPoint(0, FLOAT_RISE))
    rise.setEasingCurve(QEasingCurve.Type.OutCubic)
    rise.finished.connect(holder.deleteLater)
    rise.start()
    return holder


class Toast(QFrame):
    """A celebration across a page's top: brief ones go by themselves, lasting ones on a click."""

    def __init__(self, parent: QWidget, *, lasting: bool) -> None:
        """Make an empty toast over ``parent``; a ``lasting`` one waits to be clicked."""
        super().__init__(parent)
        self.lasting = lasting
        self.setObjectName("toast")
        if lasting:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setToolTip("Click to put it away")
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Put a lasting toast away when it's clicked."""
        event.accept()
        self.deleteLater()


def celebrate(parent: QWidget, outcome: Outcome, palette: Palette) -> QWidget | None:
    """Show a toast across the top of ``parent`` for level-ups, records, quests and rare loot.

    A brief moment's toast goes after :data:`TOAST_MS`; a lasting one (a whole quest
    finished) stays until it's clicked.
    """
    content = celebration(outcome, palette)
    if content is None:
        return None
    headings, lines, fill = content
    lasting = moment_of(outcome).showing is Showing.LASTING
    toast = Toast(parent, lasting=lasting)
    toast.setStyleSheet(
        f"QFrame#toast {{ background: {fill}; border-radius: 16px; }}"
        f" QLabel {{ color: {palette.on_primary}; background: transparent; }}"
    )
    box = QVBoxLayout(toast)
    box.setContentsMargins(SPACE_XL, SPACE_M, SPACE_XL, SPACE_M)
    box.setSpacing(SPACE_XS)
    heading = QLabel("  ·  ".join(headings))
    heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
    heading.setStyleSheet(
        f"color: {mix(fill, palette.on_primary, 0.8)}; font-size: {SMALLEST_TEXT}px;"
        " font-weight: 700;"
    )
    box.addWidget(heading)
    for line in lines:
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-weight: 600;")
        show_coins(label, line)
        box.addWidget(label)
    if lasting:
        put_away = QLabel("Click to put it away")
        put_away.setAlignment(Qt.AlignmentFlag.AlignCenter)
        put_away.setStyleSheet(f"font-size: {SMALLEST_TEXT}px;")
        box.addWidget(put_away)
    toast.adjustSize()
    toast.move((parent.width() - toast.width()) // 2, 14)
    toast.show()
    toast.raise_()
    if lasting:
        return toast
    timer = QTimer(toast)  # owned by the toast: gone with it
    timer.setSingleShot(True)
    timer.timeout.connect(toast.deleteLater)
    timer.start(TOAST_MS)
    return toast


def flash(parent: QWidget, colour: str) -> QWidget | None:
    """Wash ``parent`` briefly in ``colour``, fading out: an Epic or bigger moment.

    Only at Full Animations: a flash is movement, so Reduced and Off show none.
    """
    if not moves(motion.level()):
        return None
    veil = QFrame(parent)
    veil.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    veil.setStyleSheet(f"background: {colour}; border: none;")
    veil.setGeometry(parent.rect())
    fade = QGraphicsOpacityEffect(veil)
    veil.setGraphicsEffect(fade)
    veil.show()
    veil.raise_()
    animation = QPropertyAnimation(fade, b"opacity", veil)  # owned by the veil: gone with it
    animation.setDuration(FLASH_MS)
    animation.setStartValue(FLASH_OPACITY)
    animation.setEndValue(0.0)
    animation.setEasingCurve(QEasingCurve.Type.OutQuad)
    animation.finished.connect(veil.deleteLater)
    animation.start()
    return veil


def reward(
    parent: QWidget,
    origin: QPoint,
    outcome: Outcome,
    palette: Palette,
    sounds: SoundPlayer,
    *,
    celebrate_after_ms: int = 0,
    big: bool = False,
) -> None:
    """Play the reward sound, burst sparks and coins, float the XP up, and celebrate the big.

    The sound climbs the combo (:meth:`~numbergoup.sound.SoundPlayer.reward`). The
    sparks, coins and chips start at ``origin``; how many coins is the moment's
    (:func:`~numbergoup.wording.moments.moment_of`). Sparks are the task's rarity colour, a
    bigger burst for a level-up, a critical, a cleared board, a big milestone or when
    ``big`` (a stage or quest finished), and an Epic or Legendary task or a cleared board
    flashes. The celebration waits ``celebrate_after_ms`` (so it doesn't cover the chips at once).
    """
    combo = sounds.reward(outcome)
    colour = palette.primary
    if outcome.task is not None and outcome.rarity is not None:
        colour = rarity_colour(outcome.rarity, palette)
    large = (
        big
        or outcome.character_level_up
        or outcome.board_cleared
        or outcome.critical
        or any(milestone.size >= Size.BIG for milestone in outcome.milestones)
    )
    burst(parent, origin, colour, BIG if large else SMALL)
    burst_coins(parent, origin, moment_of(outcome).coins)
    if outcome.rarity in RARE_LOOT or outcome.board_cleared:
        flash(parent, colour)
    float_awards(parent, origin, outcome, palette, combo)
    if not outcome.celebrated:
        return
    if celebrate_after_ms:
        QTimer.singleShot(celebrate_after_ms, parent, lambda: celebrate(parent, outcome, palette))
    else:
        celebrate(parent, outcome, palette)
