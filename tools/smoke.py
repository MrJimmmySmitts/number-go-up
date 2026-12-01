"""Drive the gallery layout: hold, cancel, drag, duties, challenges, notes.

Usage: python tools/smoke.py NumberGoUp.pyw <screenshot-folder> <light|dark>

The first argument is the launcher; the ``numbergoup`` package beside it is imported.

Screenshots use ImageMagick's ``import`` (Linux/X11). On Windows, pass --no-shots to skip them.
"""

import subprocess
import os
import sys
import tempfile
import time
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path

SHOTS = "--no-shots" not in sys.argv
args = [arg for arg in sys.argv[1:] if arg != "--no-shots"]
app_path, out_dir, theme = args[0], Path(args[1]), args[2]
out_dir.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(app_path).resolve().parent))
from types import SimpleNamespace

from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.rarity import Rarity
from numbergoup.domain.schedule import weekday_bit
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.ui.app import App
from numbergoup.ui.widgets.date_picker import DatePicker

# The names the steps below use, so they read as before.
ngu = SimpleNamespace(
    App=App,
    Book=Book,
    DATABASE_NAME=DATABASE_NAME,
    Database=Database,
    DatePicker=DatePicker,
    NoteColour=NoteColour,
    Rarity=Rarity,
    weekday_bit=weekday_bit,
)


class Clock:
    def __init__(self):
        self.day = date.today()

    def __call__(self):
        return self.day


clock = Clock()
folder = Path(tempfile.mkdtemp())
book = ngu.Book(ngu.Database(folder / ngu.DATABASE_NAME), clock=clock)
book.set_setting("theme", theme)
book.set_setting("mini.corner", "free")
book.set_setting("character.name", "Allo")
book.set_setting("window", "1440x900")
today = clock.day
find = lambda title: book.tasks.find(title)[0].task
for back in range(8, 0, -1):
    clock.day = today - timedelta(days=back)
    for title in [
        "Drink two litres of water",
        "Take the dogs to the park",
        "Do the dishes",
        "30 minutes of coding practice",
        "Go birding with the camera",
    ][: 2 + back % 4]:
        book.tasks.log(find(title).id)
    for n in range(back % 6 + 1):
        book.journal.add(clock.day, f"note {n}")
clock.day = today
book.tasks.log(find("Drink two litres of water").id)
book.tasks.set_schedule(find("Sweep the floor").id, ngu.weekday_bit(today + timedelta(days=2)))
book.tasks.set_schedule(
    find("Take out the bins").id,
    ngu.weekday_bit(today) | ngu.weekday_bit(today - timedelta(days=1)),
)
book.tasks.set_schedule(
    find("Water the garden").id,
    ngu.weekday_bit(today - timedelta(days=2))
    if today.weekday() >= 2
    else ngu.weekday_bit(today + timedelta(days=3)),
)
book.journal.add(today, "Morning walk along the foreshore")
book.journal.add(
    today, "Spotted a pair of pied oystercatchers", book.journal.entries_on(today)[0].id
)
book.notes.save(
    None,
    "Coffee cart ideas",
    ["Dog treats at the counter", "Loyalty card for regulars"],
    ngu.NoteColour.BLUE,
)
book.notes.save(None, "Shopping", ["Oat milk", "Birdseed", "AA batteries"], ngu.NoteColour.PINK)

root = tk.Tk()
app = ngu.App(root, book)
root.geometry("1440x900+0+0")
problems = []


def snap(name, crop="1440x900+0+0"):
    root.update()
    if not SHOTS:
        return
    subprocess.run(
        ["import", "-window", "root", "-crop", crop, str(out_dir / f"{name}-{theme}.png")],
        check=True,
    )


def cards(widget):
    found = []

    def walk(w):
        for c in w.winfo_children():
            if isinstance(c, tk.Label) and c.cget("font") and c.cget("text"):
                found.append(c)
            walk(c)

    walk(widget)
    return found


def walk_all(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk_all(child)


def label_for(board_frame, title):
    for c in cards(board_frame):
        if c.cget("text") == title:
            return c
    return None


def press(widget, x=5):
    widget.event_generate("<ButtonPress-1>", x=x, y=5, rootx=200 + x, rooty=200)


def motion(widget, x):
    widget.event_generate("<B1-Motion>", x=x, y=5, rootx=200 + x, rooty=200)


def release(widget, x=5):
    widget.event_generate("<ButtonRelease-1>", x=x, y=5, rootx=200 + x, rooty=200)


daily, duties, strip = None, None, None


def step1():
    global daily, duties, strip
    daily, duties, strip = app.boards
    snap("layout")
    label = label_for(daily.gallery.inner, "Take the dogs to the park")
    if label is None:
        problems.append("dogs card missing")
        return step3()
    press(label)
    root.after(90, lambda: step1b(label))


def step1b(label):
    snap("charging")
    release(label)  # too early -> cancel
    root.after(150, step2)


def step2():
    if book.tasks.find("Take the dogs to the park")[0].done_today:
        problems.append("cancelled hold still completed")
    label = label_for(daily.gallery.inner, "Take the dogs to the park")
    press(label)
    root.after(ngu.Rarity.UNCOMMON.hold_ms + 120, lambda: step2b(label))


def step2b(label):
    if not book.tasks.find("Take the dogs to the park")[0].done_today:
        problems.append("held task not completed")
    if label_for(daily.gallery.inner, "Take the dogs to the park") is not None:
        problems.append("completed task still in Daily tasks")
    try:
        release(label)
    except tk.TclError:
        pass
    # drag: should scroll and not complete
    label = label_for(daily.gallery.inner, "Do the dishes")
    before = daily.gallery.left
    press(label, 5)
    for x in (0, -10, -40, -120, -200):
        motion(label, x)
    root.after(ngu.Rarity.COMMON.hold_ms + 150, lambda: step2c(label, before))


def step2c(label, before):
    release(label, -200)
    if book.tasks.find("Do the dishes")[0].done_today:
        problems.append("drag completed the task")
    if daily.gallery.left <= before:
        problems.append(f"drag did not scroll {before} -> {daily.gallery.left}")
    # locked future duty
    future = [d for d in book.tasks.weekly_duties() if d.day > clock.day]
    if future:
        lab = label_for(duties.gallery.inner, future[0].task.title)
        press(lab)
        root.after(700, lambda: step2d(lab, future[0]))
    else:
        root.after(100, step3)


def step2d(lab, duty):
    release(lab)
    if book.tasks.find(duty.task.title)[0].done_today:
        problems.append("locked duty completed")
    root.after(100, step3)


def step3():
    daily.gallery.page(1)
    root.after(400, step3b)


def step3b():
    snap("scrolled")
    daily._set_rarity(ngu.Rarity.RARE)
    daily._search.set_value("bird")
    daily._search_now()
    root.after(300, step5)


def step5():
    snap("filters")
    daily._set_rarity(None)
    daily._clear_search()
    strip._reroll()
    app.journal._pick_day()
    root.after(400, step6)


def step6():
    snap("calendar")
    for w in root.winfo_children():
        if isinstance(w, ngu.DatePicker):
            w.close()
    notes = app.notes
    notes.new_note()
    notes._title.set_value("Bomballo release checklist")
    notes._mark_dirty()
    notes.add_at_end()
    for text in ["Fix flag counter", "Write README", "Tag v1.0"]:
        row = notes.rows[-1]
        row.text.insert("insert", text)
        notes.edited(row)
        notes._on_return(row)
    notes._cycle_colour()
    notes.save()
    saved = [n.heading for n in book.notes.all()]
    if "Bomballo release checklist" not in saved:
        problems.append(f"note not saved {saved}")
    root.after(400, step7)


def step7():
    snap("notes")
    app.open_records()
    app._records.geometry("560x680+0+0")
    root.after(500, step8)


def step8():
    snap("records", "560x680+0+0")
    shown = [w.cget("text") for w in walk_all(app._records) if isinstance(w, tk.Label)]
    for title in ("Take the dogs to the park", "Drink two litres of water"):
        if title not in shown:
            problems.append(f"Records doesn't list {title!r} as done today")
    # Undo from Records puts the task back in Daily tasks.
    for row in walk_all(app._records):
        texts = [c.cget("text") for c in row.winfo_children() if isinstance(c, tk.Label)]
        if isinstance(row, tk.Frame) and "Take the dogs to the park" in texts:
            undo = next(c for c in row.winfo_children() if getattr(c, "_text", "") == "Undo")
            undo._command()
            break
    root.update()
    if book.tasks.find("Take the dogs to the park")[0].done_today:
        problems.append("Undo in Records didn't take the completion back")
    if label_for(daily.gallery.inner, "Take the dogs to the park") is None:
        problems.append("undone task didn't return to Daily tasks")
    app.close_records()
    app.open_mini()
    app._mini.geometry("330x560+0+0")
    root.after(500, step9)


def step9():
    snap("mini", "330x560+0+0")
    app.close_mini()
    app._toggle_theme()
    app._toggle_theme()
    root.geometry("1100x680+0+0")
    root.after(600, step10)


def step10():
    snap("small", "1100x680+0+0")
    slider = app._volume
    for kind in ("<Button-1>", "<ButtonRelease-1>"):
        slider.event_generate(kind, x=12, y=slider.winfo_height() // 2)
    root.update()
    if book.setting("sound.volume", 100) > 10 or app.sounds.volume != book.setting(
        "sound.volume", 100
    ):
        problems.append(f"volume slider click: setting {book.setting('sound.volume', None)!r}")
    print("SMOKE_OK" if not problems else f"PROBLEMS {problems}")
    app._quit()


root.after(900, step1)
root.mainloop()
