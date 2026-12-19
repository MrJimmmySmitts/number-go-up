"""Bullets as one editable outline (Qt), for notes and the journal.

The whole note (or journal day) is one text document, a paragraph for each bullet, so a
selection runs across bullets as in any text box: dragging, Shift and the arrows, or
Ctrl+A select what's highlighted, and that is exactly what Ctrl+C copies. Tab puts the bullets
selected (and those under them) one level under the bullet above; Shift+Tab, or
Backspace at a bullet's start, brings them back out. Each paragraph keeps its level in
its block format, and the dots are drawn in the margin by level.

Copied bullets carry their levels: as a Markdown list for other apps, and exactly for
pasting back into a note or the journal (:mod:`numbergoup.domain.outline_text`).
They're made in Python, which Qt can't free once Python has stopped, and the clipboard
holds its data until the very end; so as Python exits, copied bullets still on the
clipboard are put back as plain text (:func:`hand_back_clipboard`), which stays there.
"""

from __future__ import annotations

import atexit
import json
from collections.abc import Iterable

from PySide6.QtCore import QMimeData, QPointF, QRect, Qt, QTimer
from PySide6.QtGui import (
    QAction,
    QContextMenuEvent,
    QGuiApplication,
    QKeyEvent,
    QPainter,
    QPaintEvent,
    QTextBlock,
    QTextBlockFormat,
    QTextCursor,
    QTextFormat,
)
from PySide6.QtWidgets import QFrame, QMenu, QTextEdit, QWidget
from sketchkit.palette import Palette

from numbergoup.design import BODY_LARGE, SPACE_XL
from numbergoup.domain.constants import MAX_BULLET_LENGTH, MAX_BULLET_LEVEL, MAX_NOTE_BULLETS
from numbergoup.domain.outline import BULLET_DOTS, branch_end, tidy_levels
from numbergoup.domain.outline_text import as_markdown, read_outline

OUTLINE_MIME = "application/x-numbergoup-bullets"
"""The clipboard type that carries copied bullets exactly: JSON ``[[level, text], ...]``."""

GUTTER = SPACE_XL
"""The room for the dot before a top bullet."""

INDENT = SPACE_XL
"""How much further in each level starts."""

_LEVEL = QTextFormat.Property.UserProperty + 1  # a block's level, in its format


def hand_back_clipboard() -> None:
    """Swap copied bullets still on the clipboard for the same text, made by Qt.

    Run as Python exits (it's registered at import): the clipboard's data is freed only
    when the application is, after Python has stopped, and data made in Python then
    crashes the process (seen with the offscreen platform, as in CI). Text set by
    ``setText`` is Qt's own, and the bullets' data goes now, while Python can free it.
    """
    if QGuiApplication.instance() is None:
        return
    clipboard = QGuiApplication.clipboard()
    data = clipboard.mimeData()
    if data is not None and data.hasFormat(OUTLINE_MIME):
        clipboard.setText(data.text())


atexit.register(hand_back_clipboard)  # after PySide's own exit work, so it runs first


def level_format(level: int) -> QTextBlockFormat:
    """Return the block format of a bullet at ``level``."""
    block_format = QTextBlockFormat()
    block_format.setLeftMargin(GUTTER + INDENT * level)
    block_format.setProperty(_LEVEL, level)
    return block_format


def level_of(block: QTextBlock) -> int:
    """Return the level of the bullet in ``block`` (0 if it has none)."""
    value = block.blockFormat().property(_LEVEL)
    return value if isinstance(value, int) else 0


class OutlineEditor(QTextEdit):
    """Bullets, each a paragraph at a level, edited as one text."""

    def __init__(self, colours: Palette, parent: QWidget | None = None) -> None:
        """Create an empty outline in ``colours``."""
        super().__init__(parent)
        self.colours = colours
        self.setAcceptRichText(False)
        self.setTabChangesFocus(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.setStyleSheet(
            f"QTextEdit {{ background: transparent; color: {colours.text};"
            f" font-size: {BODY_LARGE.size}px;"
            f" selection-background-color: {colours.primary_soft};"
            f" selection-color: {colours.text}; }}"
        )
        self._tidy_due = False
        self._hint = ""
        self.document().contentsChanged.connect(self._tidy_soon)
        self.set_outline(())

    # ----- the bullets -----

    def set_outline(self, outline: Iterable[tuple[int, str]]) -> None:
        """Show these bullets (level, text), with nothing to undo and no change signalled."""
        blocked = self.blockSignals(True)
        try:
            self.setUndoRedoEnabled(False)
            self.clear()
            cursor = QTextCursor(self.document())
            for index, (level, text) in enumerate(outline):
                if index:
                    cursor.insertBlock()
                cursor.setBlockFormat(level_format(level))
                cursor.insertText(text)
            if self.document().isEmpty():
                cursor.setBlockFormat(level_format(0))
            self.setUndoRedoEnabled(True)
        finally:
            self.blockSignals(blocked)

    def outline(self) -> list[tuple[int, str]]:
        """Return every bullet (level, text), in order, empty ones included."""
        return [(level_of(block), block.text()) for block in self._blocks()]

    def start_bullet_at_end(self) -> None:
        """Put the cursor in a new top bullet at the end (or in the last one, if empty)."""
        self.setFocus()
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        if cursor.block().text().strip():
            cursor.insertBlock(level_format(0))
        self.setTextCursor(cursor)

    def delete_bullet(self, block: QTextBlock) -> None:
        """Remove the bullet in ``block`` (the last one left is only emptied)."""
        cursor = QTextCursor(block)
        cursor.beginEditBlock()
        if self.document().blockCount() == 1:
            cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
            cursor.removeSelectedText()
            cursor.setBlockFormat(level_format(0))
        elif block.next().isValid():
            cursor.movePosition(
                QTextCursor.MoveOperation.NextBlock, QTextCursor.MoveMode.KeepAnchor
            )
            cursor.removeSelectedText()
        else:  # the last: take the break before it with it
            cursor.setPosition(block.position() - 1)
            end = block.position() + block.length() - 1
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()
        cursor.endEditBlock()

    def shift(self, step: int) -> None:
        """Indent (``1``) or outdent (``-1``) the bullets selected, and those under them."""
        first, last = self._selected_blocks()
        levels = [level_of(block) for block in self._blocks()]
        start = first.blockNumber()
        end = branch_end(levels, last.blockNumber())  # the bullets under it move with it
        moved = levels[:start] + [level + step for level in levels[start:end]] + levels[end:]
        self._apply_levels(tidy_levels(moved))

    # ----- keys -----

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt's name
        """Tab and Shift+Tab change levels; Enter and Backspace work as in an outline."""
        key = event.key()
        cursor = self.textCursor()
        at_start = not cursor.hasSelection() and cursor.positionInBlock() == 0
        level = level_of(cursor.block())
        if key == Qt.Key.Key_Tab and not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.shift(1)
            return
        if key == Qt.Key.Key_Backtab:
            self.shift(-1)
            return
        if key == Qt.Key.Key_Backspace and at_start and level > 0:
            self.shift(-1)  # out a level before joining onto the bullet above
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not cursor.block().text().strip() and level > 0 and not cursor.hasSelection():
                self.shift(-1)  # Enter on an empty bullet brings it out a level
                return
            if self.document().blockCount() >= MAX_NOTE_BULLETS:
                return
            cursor.insertBlock()  # never a line break inside a bullet (Shift+Enter)
            self.ensureCursorVisible()
            return
        super().keyPressEvent(event)

    # ----- copying and pasting -----

    def createMimeDataFromSelection(self) -> QMimeData:  # noqa: N802 - Qt's name
        """Copy the selection: as text (a Markdown list across bullets) and as bullets."""
        selected = self._selected_outline()
        data = QMimeData()
        data.setText(selected[0][1] if len(selected) == 1 else as_markdown(selected))
        data.setData(OUTLINE_MIME, json.dumps(selected).encode())
        return data

    def insertFromMimeData(self, source: QMimeData) -> None:  # noqa: N802 - Qt's name
        """Paste bullets with their levels, under the bullet the cursor is in."""
        pasted = _bullets_in(source)
        if pasted is None:
            text = source.text()
            if "\n" not in text.strip():
                self.textCursor().insertText(text.strip("\r\n"))  # one line: into the bullet
                return
            pasted = read_outline(text)
        if not pasted:
            return
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.removeSelectedText()
        base = level_of(cursor.block()) - pasted[0][0]
        for index, (level, text) in enumerate(pasted):
            if index:
                cursor.insertBlock(level_format(min(max(level + base, 0), MAX_BULLET_LEVEL)))
            cursor.insertText(text)
        cursor.endEditBlock()
        self.setTextCursor(cursor)

    # ----- the menu -----

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt's name
        """Offer cut, copy, paste, select all, then what can be done to the bullet clicked."""
        block = self.cursorForPosition(event.pos()).block()
        menu = QMenu(self)
        selected = self.textCursor().hasSelection()
        for label, command, enabled in (
            ("Cut", self.cut, selected),
            ("Copy", self.copy, selected),
            ("Paste", self.paste, self.canPaste()),
            ("Select all", self.selectAll, True),
        ):
            action = QAction(label, menu)
            action.setEnabled(enabled)
            action.triggered.connect(lambda _checked=False, run=command: run())
            menu.addAction(action)
        menu.addSeparator()
        self.bullet_actions(menu, block)
        menu.exec(event.globalPos())

    def bullet_actions(self, menu: QMenu, block: QTextBlock) -> None:
        """Add to the right-click ``menu`` what can be done to the bullet in ``block``."""
        delete = QAction("Delete bullet", menu)
        delete.triggered.connect(lambda _checked=False: self.delete_bullet(block))
        menu.addAction(delete)

    # ----- drawing -----

    def setPlaceholderText(self, text: str) -> None:  # noqa: N802 - Qt's name
        """Show ``text`` while the outline is empty, where a top bullet's text starts.

        Qt would draw it at the document's margin, in the gutter before the bullet's dot,
        so the editor draws it itself (:meth:`hint_rect`).
        """
        self._hint = text
        self.viewport().update()

    def placeholderText(self) -> str:  # noqa: N802 - Qt's name
        """Return the text shown while the outline is empty."""
        return self._hint

    def hint_rect(self) -> QRect | None:
        """Return where the hint is drawn, in the viewport, or None while it isn't."""
        if not self._hint or not self.document().isEmpty():
            return None
        margin = int(self.document().documentMargin())
        return self.viewport().rect().adjusted(margin + GUTTER, margin, -margin, -margin)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the text (or the hint), then each bullet's dot in the margin before it."""
        super().paintEvent(event)
        painter = QPainter(self.viewport())
        hint = self.hint_rect()
        if hint is not None:
            painter.setPen(self.palette().placeholderText().color())
            flags = Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
            painter.drawText(hint, flags, self._hint)
        painter.setPen(self.colours.primary)
        painter.setFont(self.font())
        top = -self.verticalScrollBar().value()
        visible = event.rect()
        margin = self.document().documentMargin()
        for block in self._blocks():
            layout = block.layout()
            if layout.lineCount() == 0:
                continue
            line = layout.lineAt(0)
            y = top + layout.position().y() + line.y()
            if y > visible.bottom() or y + line.height() < visible.top():
                continue
            level = level_of(block)
            x = margin + INDENT * level + GUTTER / 4
            painter.drawText(QPointF(x, y + line.ascent()), BULLET_DOTS[level % len(BULLET_DOTS)])
        painter.end()

    # ----- helpers -----

    def _blocks(self) -> Iterable[QTextBlock]:
        block = self.document().firstBlock()
        while block.isValid():
            yield block
            block = block.next()

    def _selected_blocks(self) -> tuple[QTextBlock, QTextBlock]:
        cursor = self.textCursor()
        document = self.document()
        return (
            document.findBlock(cursor.selectionStart()),
            document.findBlock(cursor.selectionEnd()),
        )

    def _selected_outline(self) -> list[tuple[int, str]]:
        cursor = self.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        first, last = self._selected_blocks()
        selected = []
        block = first
        while block.isValid():
            begin = max(start - block.position(), 0)
            finish = min(end - block.position(), len(block.text()))
            selected.append((level_of(block), block.text()[begin:finish]))
            if block == last:
                break
            block = block.next()
        if len(selected) > 1 and not selected[-1][1]:
            selected.pop()  # a selection ending at a bullet's start doesn't take that bullet
        return selected

    def _apply_levels(self, levels: tuple[int, ...]) -> None:
        cursor = QTextCursor(self.document())
        cursor.beginEditBlock()
        for block, level in zip(self._blocks(), levels, strict=False):
            if level_of(block) != level:
                cursor.setPosition(block.position())
                cursor.setBlockFormat(level_format(level))
        cursor.endEditBlock()

    def _tidy_soon(self) -> None:
        """After an edit (a join, a cut, a paste), keep every level possible."""
        if not self._tidy_due:
            self._tidy_due = True
            QTimer.singleShot(0, self, self._tidy)

    def _tidy(self) -> None:
        self._tidy_due = False
        levels = [level_of(block) for block in self._blocks()]
        tidied = tidy_levels(levels)
        if tuple(levels) != tidied:
            self._apply_levels(tidied)


def _bullets_in(source: QMimeData) -> list[tuple[int, str]] | None:
    """Return the bullets copied from a note, or ``None`` if ``source`` has none (or bad)."""
    if not source.hasFormat(OUTLINE_MIME):
        return None
    try:
        raw = json.loads(bytes(source.data(OUTLINE_MIME).data()).decode())
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(raw, list) or len(raw) > MAX_NOTE_BULLETS:
        return None
    bullets = []
    for item in raw:
        if (
            not isinstance(item, list)
            or len(item) != 2
            or not isinstance(item[0], int)
            or not isinstance(item[1], str)
            or len(item[1]) > MAX_BULLET_LENGTH
        ):
            return None
        bullets.append((item[0], " ".join(item[1].split())))
    return bullets
