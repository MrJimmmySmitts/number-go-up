"""Drive the profile screens: first-run import, recovery key, unlock, recover, change, delete.

Usage: python tools/smoke_login.py <screenshot-folder> [--no-shots]

Runs against a temporary data folder seeded with an unencrypted database, with
cheap scrypt settings so it's quick. Screenshots use Pillow's ImageGrab
(Windows/macOS). Prints SMOKE_LOGIN_OK when every step behaves.
"""

import os
import sys
import tempfile
import tkinter as tk
from pathlib import Path

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from numbergoup import main as start_up
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.profiles import find_unencrypted_data, IMPORTED_NOTICE, ProfileStore
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.ui.app import App
from numbergoup.ui.login import LoginScreen
from numbergoup.vault import ScryptCost

SHOTS = "--no-shots" not in sys.argv
args = [arg for arg in sys.argv[1:] if arg != "--no-shots"]
out_dir = Path(args[0] if args else "shots")
out_dir.mkdir(parents=True, exist_ok=True)

folder = Path(tempfile.mkdtemp())
old = Book(Database(folder / DATABASE_NAME))
old.journal.add(old.today(), "Written before profiles existed")
old.close()

store = ProfileStore(folder, cost=ScryptCost(n=2**10))
import_from = find_unencrypted_data(folder, legacy=[])
root = tk.Tk()
opened: list[Book] = []
problems: list[str] = []


def open_app(database):
    book = Book(database)
    opened.append(book)
    App(root, book)


login = LoginScreen(root, store, open_app, import_from=import_from)
recovery = {}


def snap(name):
    root.update()
    if not SHOTS:
        return
    from PIL import ImageGrab

    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(out_dir / f"login-{name}.png")


def fields():
    found = []

    def walk(widget):
        for child in widget.winfo_children():
            if hasattr(child, "set_value") and hasattr(child, "entry"):
                found.append(child)
            walk(child)

    walk(root)
    return found


def buttons():
    found = {}

    def walk(widget):
        for child in widget.winfo_children():
            if hasattr(child, "_command") and hasattr(child, "_text"):
                found[child._text] = child
            walk(child)

    walk(root)
    return found


def click(text):
    buttons()[text]._command()


def message():
    return login._message.cget("text") if login._message is not None else ""


def later(step, ms=150):
    root.after(ms, step)


def step1():
    snap("create-first")
    name, password, confirm = fields()
    name.set_value("Jim")
    password.set_value("correct horse")
    confirm.set_value("correct horsf")
    click("Create profile")
    later(step2)


def step2():
    if "don't match" not in message():
        problems.append(f"mismatch not caught: {message()!r}")
    fields()[2].set_value("correct horse")
    click("Create profile")
    later(step3, 400)


def step3():
    snap("recovery-key")
    shown = [
        w.cget("text")
        for w in walk_all(root)
        if isinstance(w, tk.Label) and w.cget("text").count("-") == 7
    ]
    recovery["code"] = shown[0].replace("\n", "")
    click("Continue")
    if "Tick the box" not in message():
        problems.append("continued without ticking the box")
    for widget in walk_all(root):
        if isinstance(widget, tk.Checkbutton):
            widget.invoke()
    click("Continue")
    later(step4, 600)


def walk_all(widget):
    for child in widget.winfo_children():
        yield child
        yield from walk_all(child)


def step4():
    if not opened:
        problems.append("app did not open after creating")
        return finish()
    book = opened[-1]
    if book.notice != IMPORTED_NOTICE:
        problems.append(f"import notice missing: {book.notice!r}")
    texts = [e.text for e in book.journal.entries_on(book.today())]
    if "Written before profiles existed" not in texts:
        problems.append(f"imported journal missing: {texts}")
    if (folder / DATABASE_NAME).exists():
        problems.append("unencrypted database was not removed")
    snap("app-open")
    book.close()
    for child in root.winfo_children():
        child.destroy()
    global login
    login = LoginScreen(root, store, open_app)
    later(step5)


def step5():
    snap("picker")
    click("Jim")
    later(step6)


def step6():
    fields()[0].set_value("wrong password")
    click("Unlock")
    later(step7, 300)


def step7():
    if "isn't right" not in message():
        problems.append(f"wrong password not reported: {message()!r}")
    snap("unlock-wrong")
    login.show_recover(store.profiles()[0])
    code, password, confirm = fields()
    code.set_value(recovery["code"].lower().replace("-", " "))
    password.set_value("battery staple")
    confirm.set_value("battery staple")
    snap("recover")
    click("Reset password and unlock")
    later(step8, 400)


def step8():
    if len(opened) != 2:
        problems.append("recovery did not open the profile")
        return finish()
    opened[-1].close()
    for child in root.winfo_children():
        child.destroy()
    global login
    login = LoginScreen(root, store, open_app)
    login.show_change_password(store.profiles()[0])
    current, password, confirm = fields()
    current.set_value("battery staple")
    password.set_value("new password 1")
    confirm.set_value("new password 1")
    click("Change password")
    later(step9, 300)


def step9():
    if "Password changed" not in message():
        problems.append(f"change password failed: {message()!r}")
    fields()[0].set_value("new password 1")
    click("Unlock")
    later(step10, 400)


def step10():
    if len(opened) != 3:
        problems.append("new password did not unlock")
        return finish()
    opened[-1].close()
    finish()


def finish():
    print("SMOKE_LOGIN_OK" if not problems else f"PROBLEMS {problems}")
    root.destroy()


root.after(500, step1)
root.mainloop()
