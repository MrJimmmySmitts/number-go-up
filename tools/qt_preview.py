"""Try the Qt (PySide6) UI, safely away from your real data.

Usage:
    python tools/qt_preview.py [--seed] [--data FOLDER] [--shots FOLDER]

By default it uses a new temporary data folder, so your real profiles are never
touched. ``--seed`` puts an old unencrypted database there first (a journal
bullet, a few finished tasks, some events, a day note, a budget, goals and a quest), to show
the first-run import and some XP.
``--data`` uses (and keeps) a folder of your choosing. ``--shots`` walks through
the login screens and the main window in light and dark, saves a PNG of each,
and exits.
"""

import argparse
import os
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit, QPushButton, QWidget

from numbergoup.domain.budget import Flow
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.notes import NoteColour
from numbergoup.palette import Background, Highlight
from numbergoup.profiles import ProfileStore
from numbergoup.service.book import Book
from numbergoup.service.routine import Answer
from numbergoup.storage.database import Database
from numbergoup.ui_qt.main import QtSession

SEEDED_TASKS = ("Drink two litres of water", "Make the bed", "Go for a run")

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--seed", action="store_true", help="add old unencrypted data to import")
parser.add_argument("--data", type=Path, help="data folder to use (default: a new temp folder)")
parser.add_argument("--shots", type=Path, help="save a screenshot of each screen, then exit")
args = parser.parse_args()

folder = args.data or Path(tempfile.mkdtemp(prefix="ngu-qt-preview-"))
if args.seed and not (folder / DATABASE_NAME).exists():
    old = Book(Database(folder / DATABASE_NAME))
    old.journal.add(old.today(), "Written before profiles existed")
    old.journal.add(old.today(), "Morning walk along the foreshore")
    old.journal.add(old.today(), "Spotted a pair of pied oystercatchers")
    old.notes.save(
        None, "Coffee cart ideas", ["Dog treats at the counter", "Loyalty card"], NoteColour.BLUE
    )
    old.notes.save(None, "Shopping", ["Oat milk", "Birdseed", "AA batteries"], NoteColour.PINK)
    old.routine.answer("every_day", [Answer(title) for title in SEEDED_TASKS])
    old.routine.answer("weekly", [Answer("Sweep the floor"), Answer("Take out the bins")])
    for title in SEEDED_TASKS:
        old.tasks.log(old.tasks.find(title)[0].task.id)
    old.calendar.add_event(old.today(), "Market day")
    old.calendar.add_event(old.today(), "Dentist", "14:30")
    old.calendar.add_event(old.today() + timedelta(days=3), "Guild meeting", "19:00")
    old.calendar.add_note(old.today() + timedelta(days=1), "Bring the forms")
    for name, flow, amount in (
        ("Wages", Flow.INCOME, "3,200"),
        ("Rent", Flow.SPENDING, "1,450"),
        ("Groceries", Flow.SPENDING, "400"),
        ("Eating out", Flow.SPENDING, "120"),
    ):
        old.budget.add_category(name, flow, amount)
    for name, amount, note in (
        ("Wages", "3,200", ""),
        ("Rent", "1,450", ""),
        ("Groceries", "86.40", "market"),
        ("Eating out", "138.50", "birthday dinner"),
    ):
        old.budget.add_entry(old.today(), name, amount, note)
    holiday = old.goals.add_goal("Holiday", "3,000", old.today() + timedelta(days=200))
    old.goals.put_towards(holiday.id, "1,240")
    old.goals.add_goal("New laptop", "1,500")
    cart = old.quest_board.import_text(
        "# Launch the coffee cart\nFrom a plan to the first weekend's trading.\n\n"
        "## M0 Advice and groundwork\n- [ ] Book a free mentor session\n"
        "  One-on-one, 45 minutes, free.\n- [ ] Call the council about parks\n\n"
        "## M1 Credit health\n- [ ] Order the free credit reports\n- [ ] Write the budget\n"
    )
    old.quest_board.tick(cart.steps[0].id)
    today_bit = 1 << old.today().weekday()
    for title, days in (("Sweep the floor", today_bit), ("Take out the bins", today_bit << 1 | 1)):
        old.tasks.set_schedule(old.tasks.find(title)[0].task.id, days & 0b1111111 or 1)
    old.close()

app = QApplication(sys.argv)
session = QtSession(ProfileStore(folder), legacy=[])

if not args.shots:
    sys.exit(app.exec())

# ----- --shots: walk every screen and save pictures -----
shots: Path = args.shots
shots.mkdir(parents=True, exist_ok=True)


def settle(seconds: float = 0.3) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def snap(widget: QWidget, name: str) -> None:
    settle()
    widget.grab().save(str(shots / f"qt-{name}.png"))


def press(widget: QWidget, text: str) -> None:
    next(b for b in widget.findChildren(QPushButton) if b.isVisible() and b.text() == text).click()
    settle()


login = session.login
login.resize(560, 680)
snap(login, "login-1-create")
name, password, again = [w for w in login.findChildren(QLineEdit) if w.isVisible()]
name.setText("Jim")
password.setText("correct horse")
again.setText("correct horse")
press(login, "Create profile")
snap(login, "login-2-recovery")
next(b for b in login.findChildren(QCheckBox) if b.isVisible()).setChecked(True)
press(login, "Continue")
window = session.window
assert window is not None, "the main window didn't open"
window.resize(1440, 900)


def windows(theme: str) -> None:
    snap(window, f"main-{theme}")
    window.open_records()
    assert window.records is not None
    snap(window.records, f"records-{theme}")
    window.records.close()
    dialog = window.new_task("Juggle three balls")
    snap(dialog, f"new-task-{theme}")
    dialog.reject()
    window.open_mini()
    assert window.mini is not None
    snap(window.mini, f"mini-{theme}")
    window.mini.close()


windows("midnight-gold")
window.set_theme(Background.VIOLET, Highlight.ARCANE)
windows("violet-arcane")
window.set_theme(Background.MIDNIGHT, Highlight.GOLD)
window.close()
print("SHOTS_OK", shots)
