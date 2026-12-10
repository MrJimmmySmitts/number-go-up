"""An editable list of bullets (Qt), shared by the journal and notes.

Enter splits a bullet, Backspace at its start joins it to the one above, Up and
Down move between bullets, and clicking below the last one starts a new one.
Subclasses decide what saving means by overriding :meth:`BulletEditor.commit`,
:meth:`BulletEditor.discard`, :meth:`BulletEditor.edited` and
:meth:`BulletEditor.row_menu`.
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtCore import QPoint, QSize, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QFocusEvent, QKeyEvent, QMouseEvent, QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from sketchkit.palette import Palette

from numbergoup.design import BODY_LARGE, SPACE_S

ADD_A_BULLET = "Add a bullet…"


class BulletText(QTextEdit):
    """A borderless plain-text box that grows to fit its wrapped text."""

    def __init__(self, row: BulletRow) -> None:
        """Create the box for ``row``."""
        super().__init__()
        self._row = row
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setTabChangesFocus(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.document().setDocumentMargin(2)
        self.document().documentLayout().documentSizeChanged.connect(lambda _size: self.fit())

    def fit(self) -> None:
        """Be exactly as tall as the wrapped text."""
        height = int(self.document().size().height()) + 2
        if self.height() != height:
            self.setFixedHeight(height)

    def resizeEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Re-wrap at the new width."""
        super().resizeEvent(event)  # type: ignore[arg-type]
        self.fit()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Prefer one line until laid out."""
        return QSize(200, max(int(self.document().size().height()) + 2, 22))

    # ----- keys -----

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Enter, Backspace, Up and Down work across bullets."""
        key = event.key()
        editor = self._row.editor
        cursor = self.textCursor()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers():
            editor.split(self._row)
            return
        if (
            key == Qt.Key.Key_Backspace
            and not cursor.hasSelection()
            and cursor.position() == 0
            and editor.join_up(self._row)
        ):
            return
        moves = {Qt.Key.Key_Up: (QTextCursor.MoveOperation.Up, -1),
                 Qt.Key.Key_Down: (QTextCursor.MoveOperation.Down, 1)}  # fmt: skip
        if key in moves:
            direction, step = moves[Qt.Key(key)]
            # On the first (or last) line, the arrow moves to the bullet above (or below).
            if not _can_move(cursor, direction) and editor.focus_neighbour(self._row, step):
                return
        super().keyPressEvent(event)
        if event.text():
            editor.edited(self._row)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - Qt's name
        """Leaving a bullet saves it."""
        super().focusOutEvent(event)
        self._row.editor.commit(self._row, finishing=True)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt's name
        """Right-click shows the editor's menu for this bullet."""
        self._row.editor.row_menu(event.globalPos(), self._row)


def _can_move(cursor: QTextCursor, direction: QTextCursor.MoveOperation) -> bool:
    probe = QTextCursor(cursor)
    return probe.movePosition(direction)


class BulletRow(QWidget):
    """One editable bullet: a dot and a text box."""

    def __init__(self, editor: BulletEditor, entry_id: int | None, text: str) -> None:
        """Create the row (the editor places it)."""
        super().__init__()
        self.editor: BulletEditor | _Detached = editor
        self.entry_id = entry_id
        self.saved_text = text
        self.save_timer = QTimer(self)  # owned by the row: never fires after it's gone
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(lambda: self.editor.commit(self))
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        self.dot = QLabel("•")
        self.dot.setFixedWidth(16)
        self.dot.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        colours = editor.colours
        self.dot.setStyleSheet(f"color: {colours.primary}; font-size: {BODY_LARGE.size}px;")
        row.addWidget(self.dot, alignment=Qt.AlignmentFlag.AlignTop)
        self.text = BulletText(self)
        self.text.setStyleSheet(
            f"QTextEdit {{ background: transparent; color: {colours.text};"
            f" font-size: {BODY_LARGE.size}px;"
            f" selection-background-color: {colours.primary_soft};"
            f" selection-color: {colours.text}; }}"
        )
        self.text.setPlainText(text)
        row.addWidget(self.text, 1)

    def value(self) -> str:
        """Return the text as typed."""
        return self.text.toPlainText()

    def set_value(self, text: str) -> None:
        """Replace the text."""
        self.text.setPlainText(text)

    def focus(self, position: int | None = None) -> None:
        """Put the cursor at ``position`` (default: the end)."""
        self.text.setFocus()
        cursor = self.text.textCursor()
        cursor.setPosition(len(self.value()) if position is None else position)
        self.text.setTextCursor(cursor)


class _Adder(QLabel):
    """The muted 'Add a bullet…' line under the last bullet."""

    def __init__(self, editor: BulletEditor, text: str) -> None:
        super().__init__(f"•   {text}")
        self._editor = editor
        self.setStyleSheet(f"color: {editor.colours.muted}; padding: 3px 0 3px 4px;")
        self.setCursor(Qt.CursorShape.IBeamCursor)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        self._editor.add_at_end()
        event.accept()


class BulletEditor(QScrollArea):
    """A scrolling column of bullets."""

    def __init__(self, colours: Palette, parent: QWidget | None = None) -> None:
        """Create an empty editor in ``colours``."""
        super().__init__(parent)
        self.colours = colours
        self.rows: list[BulletRow] = []
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self._inner = QWidget()
        self._inner.setObjectName("galleryInner")  # transparent, like the galleries
        self._column = QVBoxLayout(self._inner)
        self._column.setContentsMargins(0, 0, SPACE_S, 0)
        self._column.setSpacing(0)
        self._column.addStretch(1)
        self.setWidget(self._inner)
        self._adder: _Adder | None = None

    # ----- hooks for subclasses -----

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Save ``row``; ``finishing`` means the user has left it."""

    def discard(self, row: BulletRow) -> None:
        """Forget a row the user has removed."""

    def edited(self, row: BulletRow) -> None:
        """React to typing in ``row``."""

    def row_menu(self, position: QPoint, row: BulletRow) -> None:
        """Show a right-click menu for ``row`` at the screen point ``position``."""

    # ----- building -----

    def fill(self, rows: Iterable[tuple[int | None, str]], adder_text: str) -> None:
        """Replace every row, then add the muted 'add a bullet' line."""
        for row in self.rows:
            self._drop(row)
        self.rows = []
        if self._adder is not None:
            self._column.removeWidget(self._adder)
            self._adder.deleteLater()
        for entry_id, text in rows:
            row = BulletRow(self, entry_id, text)
            self.rows.append(row)
            self._column.insertWidget(self._column.count() - 1, row)
        self._adder = _Adder(self, adder_text)
        self._column.insertWidget(self._column.count() - 1, self._adder)

    def values(self) -> list[str]:
        """Return every row's text, in order."""
        return [row.value() for row in self.rows]

    def insert_after(self, anchor: BulletRow | None, text: str = "") -> BulletRow:
        """Create a row straight after ``anchor`` (or at the end)."""
        row = BulletRow(self, None, text)
        if anchor is None:
            self.rows.append(row)
            index = self._column.indexOf(self._adder) if self._adder is not None else -1
            self._column.insertWidget(index if index >= 0 else self._column.count() - 1, row)
        else:
            self.rows.insert(self.rows.index(anchor) + 1, row)
            self._column.insertWidget(self._column.indexOf(anchor) + 1, row)
        if self._adder is not None:
            self._adder.setText(f"•   {ADD_A_BULLET}")
        return row

    def add_at_end(self) -> None:
        """Start a new bullet at the bottom (or reuse an empty one there)."""
        if self.rows and not self.rows[-1].value().strip():
            target = self.rows[-1]
        else:
            target = self.insert_after(None)
        target.focus()
        QTimer.singleShot(0, self, lambda: self.ensureWidgetVisible(target))

    def remove(self, row: BulletRow) -> None:
        """Take a row off screen (it's dropped without being saved)."""
        if row in self.rows:
            self.rows.remove(row)
        self._drop(row)

    def _drop(self, row: BulletRow) -> None:
        row.save_timer.stop()
        row.editor = _DETACHED  # its focus-out mustn't save into this editor any more
        self._column.removeWidget(row)
        row.hide()
        row.deleteLater()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """A click on the empty space below the bullets starts a new one."""
        self.add_at_end()
        event.accept()

    # ----- moving between bullets (called by BulletText) -----

    def split(self, row: BulletRow) -> None:
        """Enter: cut the bullet at the cursor into this one and a new one below."""
        position = row.text.textCursor().position()
        text = row.value()
        before, after = text[:position], text[position:]
        if not before.strip() and not after.strip():
            return
        row.set_value(before.rstrip())
        self.commit(row)
        new_row = self.insert_after(row, after.lstrip())
        if after.strip():
            self.commit(new_row)
        new_row.focus(0)
        QTimer.singleShot(0, self, lambda: self.ensureWidgetVisible(new_row))

    def join_up(self, row: BulletRow) -> bool:
        """Backspace at a bullet's start: join it onto the one above. Returns whether it did."""
        index = self.rows.index(row) if row in self.rows else -1
        if index <= 0:
            return False
        previous = self.rows[index - 1]
        join_at = len(previous.value())
        if row.value():
            joiner = " " if previous.value() else ""
            previous.set_value(previous.value() + joiner + row.value())
            self.commit(previous)
        self.discard(row)
        self.remove(row)
        previous.focus(join_at)
        return True

    def focus_neighbour(self, row: BulletRow, step: int) -> bool:
        """Move to the bullet above (``-1``) or below (``1``). Returns whether there was one."""
        index = self.rows.index(row) if row in self.rows else -1
        target = index + step
        if index < 0 or not 0 <= target < len(self.rows):
            return False
        self.rows[target].focus(None if step < 0 else 0)
        return True


class _Detached:
    """Stands in for the editor of a row that has been removed: does nothing."""

    def commit(self, row: BulletRow, *, finishing: bool = False) -> None:
        """Ignore."""

    def edited(self, row: BulletRow) -> None:
        """Ignore."""

    def row_menu(self, position: QPoint, row: BulletRow) -> None:
        """Ignore."""

    def split(self, row: BulletRow) -> None:
        """Ignore."""

    def join_up(self, row: BulletRow) -> bool:
        """Ignore."""
        del row
        return False

    def focus_neighbour(self, row: BulletRow, step: int) -> bool:
        """Ignore."""
        del row, step
        return False


_DETACHED = _Detached()
