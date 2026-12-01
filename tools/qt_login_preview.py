"""Try the Qt (PySide6) login prototype, safely away from your real data.

Usage:
    python tools/qt_login_preview.py [--dark] [--seed] [--data FOLDER] [--shots FOLDER]

By default it uses a new temporary data folder, so your real profiles are never
touched. ``--seed`` puts an old unencrypted database there first, to show the
first-run import. ``--data`` uses (and keeps) a folder of your choosing.
``--shots`` walks through every screen, saves a PNG of each, and exits.

Unlocking a profile just says so and returns to the picker: only the login
screen exists in Qt so far.
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit, QMessageBox, QPushButton

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.palette import DARK, LIGHT
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.ui_qt.login import LoginWindow

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--dark", action="store_true", help="use the dark palette")
parser.add_argument("--seed", action="store_true", help="add old unencrypted data to import")
parser.add_argument("--data", type=Path, help="data folder to use (default: a new temp folder)")
parser.add_argument("--shots", type=Path, help="save a screenshot of each screen, then exit")
args = parser.parse_args()

folder = args.data or Path(tempfile.mkdtemp(prefix="ngu-qt-preview-"))
if args.seed and not (folder / DATABASE_NAME).exists():
    old = Book(Database(folder / DATABASE_NAME))
    old.journal.add(old.today(), "Written before profiles existed")
    old.close()
store = ProfileStore(folder)
plain = store.unencrypted_database() if not store.profiles() else None
app = QApplication(sys.argv)
window = LoginWindow(store, import_from=plain, palette=DARK if args.dark else LIGHT)


def opened(database: Database) -> None:
    book = Book(database)
    entries = len(book.journal.entries_on(book.today()))
    notice = f"\n\n{database.notice}" if database.notice else ""
    database.close()
    if not args.shots:
        QMessageBox.information(
            window,
            "Unlocked",
            f"Unlocked. Today's journal has {entries} bullet(s).{notice}\n\n"
            "The main window isn't built in Qt yet, so this goes back to the picker.",
        )
    window.show_picker("Unlocked and closed again (preview).")


window.opened.connect(opened)

if args.shots:
    shots = args.shots
    shots.mkdir(parents=True, exist_ok=True)
    theme = "dark" if args.dark else "light"
    window.resize(560, 680)
    window.show()

    def snap(name: str) -> None:
        app.processEvents()
        window.grab().save(str(shots / f"qt-login-{name}-{theme}.png"))

    def fields() -> list[QLineEdit]:
        return [w for w in window.findChildren(QLineEdit) if w.isVisible()]

    def press(text: str) -> None:
        button = next(
            b for b in window.findChildren(QPushButton) if b.isVisible() and b.text() == text
        )
        button.click()

    def settle() -> None:
        for _ in range(30):  # let _run's short timer and the page swap happen
            app.processEvents()
            QApplication.instance().thread().msleep(10)

    snap("1-create")
    name, password, again = fields()
    name.setText("Jim")
    password.setText("correct horse")
    again.setText("correct horse")
    press("Create profile")
    settle()
    snap("2-recovery")
    next(b for b in window.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
    press("Continue")
    settle()
    snap("3-picker")
    press("Jim")
    settle()
    fields()[0].setText("wrong password")
    press("Unlock")
    settle()
    snap("4-unlock-error")
    print("SHOTS_OK", shots)
    window.close()
    sys.exit(0)

window.show()
sys.exit(app.exec())
