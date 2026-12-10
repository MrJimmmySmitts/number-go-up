"""Numbers that count up (Qt): a label runs from its old number to its new one.

Counting is a change of text, not movement, so it runs at Full and (short) at Reduced
Animations, over :data:`~numbergoup.motion.MEDIUM_MS`; with Animations off, or when
the number goes down, the new number shows at once.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QVariantAnimation
from PySide6.QtWidgets import QLabel

from numbergoup.motion import MEDIUM_MS, duration
from numbergoup.ui_qt import motion


class CountUp:
    """Show a number in ``label``, written by ``words``, counting up when it rises."""

    def __init__(self, label: QLabel, words: Callable[[int], str]) -> None:
        """Count in ``label``; ``words`` turns a number into the text shown."""
        self._label = label
        self._words = words
        self.value: int | None = None
        self._animation = QVariantAnimation(label)  # owned by the label: stops with it
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._write)

    def show(self, value: int) -> None:
        """Show ``value``, counting up to it from the last number shown if it's higher."""
        start, self.value = self.value, value
        self._animation.stop()
        ms = duration(MEDIUM_MS, motion.level())
        if start is None or value <= start or ms == 0:
            self._label.setText(self._words(value))
            return
        self._animation.setStartValue(start)
        self._animation.setEndValue(value)
        self._animation.setDuration(ms)
        self._animation.start()

    def _write(self, value: object) -> None:
        self._label.setText(self._words(round(float(value))))  # type: ignore[arg-type]
