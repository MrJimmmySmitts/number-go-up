"""Reward effects (Qt): XP and coin chips that float up from a finished task, and the toast."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from sketchkit.palette import Palette, mix

from numbergoup.design import SMALLEST_TEXT, SPACE_M, SPACE_XL, SPACE_XS
from numbergoup.domain.progress import Outcome, character_title
from numbergoup.domain.rarity import Rarity
from numbergoup.motion import moves
from numbergoup.palette import rarity_colour, tint
from numbergoup.sound import SoundPlayer
from numbergoup.ui_qt import motion
from numbergoup.ui_qt.widgets.pill import Pill
from numbergoup.ui_qt.widgets.sparks import BIG, SMALL, burst
from numbergoup.wording.coin import coin_text

FLOAT_MS = 800
FLOAT_RISE = 36
TOAST_MS = 3200


def celebration(outcome: Outcome, palette: Palette) -> tuple[list[str], list[str], str] | None:
    """Return the toast's headings, lines and fill colour, or ``None`` if nothing to celebrate."""
    headings: list[str] = []
    lines: list[str] = []
    if outcome.character_level_up:
        level = outcome.character_level_up
        lines.append(f"You are now level {level}  ·  {character_title(level)}")
    if lines:
        headings.append("LEVEL UP")
    if outcome.new_records:
        headings.append("NEW RECORD")
        lines += outcome.new_records
    fill = palette.primary
    if outcome.rarity in (Rarity.EPIC, Rarity.LEGENDARY) and outcome.task is not None:
        fill = rarity_colour(outcome.rarity, palette)
        headings.insert(0, outcome.rarity.label.upper())
        lines.insert(0, outcome.task.title)
    if not lines:
        return None
    return headings, lines, fill


def float_awards(parent: QWidget, origin: QPoint, outcome: Outcome, palette: Palette) -> QWidget:
    """Show the XP and coin earned rising from ``origin`` (in ``parent``'s coordinates).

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
        row.addWidget(Pill(f"+{coin_text(outcome.coin)}", palette.on_primary, palette.amber))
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


def celebrate(parent: QWidget, outcome: Outcome, palette: Palette) -> QWidget | None:
    """Show a toast across the top of ``parent`` for level-ups, records and rare loot."""
    content = celebration(outcome, palette)
    if content is None:
        return None
    headings, lines, fill = content
    toast = QFrame(parent)
    toast.setObjectName("toast")
    toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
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
        label = QLabel(line)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-weight: 600;")
        box.addWidget(label)
    toast.adjustSize()
    toast.move((parent.width() - toast.width()) // 2, 14)
    toast.show()
    toast.raise_()
    timer = QTimer(toast)  # owned by the toast: gone with it
    timer.setSingleShot(True)
    timer.timeout.connect(toast.deleteLater)
    timer.start(TOAST_MS)
    return toast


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
    """Play the reward sound, burst sparks and float the XP up, and celebrate anything big.

    The sparks and chips start at ``origin``. Sparks are the task's rarity colour, a
    bigger burst for a level-up or when ``big`` (a stage or quest finished). The
    celebration waits ``celebrate_after_ms`` (so it doesn't cover the chips at once).
    """
    sounds.play("level_up" if outcome.celebrated else "complete")
    colour = palette.primary
    if outcome.task is not None and outcome.rarity is not None:
        colour = rarity_colour(outcome.rarity, palette)
    burst(parent, origin, colour, BIG if big or outcome.character_level_up else SMALL)
    float_awards(parent, origin, outcome, palette)
    if not outcome.celebrated:
        return
    if celebrate_after_ms:
        QTimer.singleShot(celebrate_after_ms, parent, lambda: celebrate(parent, outcome, palette))
    else:
        celebrate(parent, outcome, palette)
