# Number Go Up

RPG-style life task tracker, bullet journal and note taker. Standard library only (Tkinter + SQLite).

## Run
Double-click `NumberGoUp.pyw` (Windows, Python 3.10+), or `pythonw NumberGoUp.pyw`, or `python -m numbergoup`.
The launcher only imports the `numbergoup` package beside it, so keep the two together.

## Check
```
python -m unittest discover -s tests -v
ruff check . && ruff format --check .
mypy numbergoup NumberGoUp.pyw
python tools/smoke.py NumberGoUp.pyw shots light --no-shots
```
`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them.

## Layout of the `numbergoup` package
Each module depends only on the ones before it (the UI imports `App` for type hints only):

| Module | What's in it |
| --- | --- |
| `domain` | Constants, rarity, skills, categories, streaks, records, plain data types |
| `catalogue` | The built-in catalogue of 830 tasks and the rules for picking from it |
| `storage` | `Database`: schema v6, migrations, daily backups, legacy Daybook import |
| `service` | `Book`: the operations the UI calls |
| `sound` | Generated effect WAVs and `SoundPlayer` |
| `ui.theme` | Palettes, fonts, small Tk helpers |
| `ui.widgets` | Chips, panels, fields, progress bars, lists, date picker |
| `ui.editors` | Journal and notes bullet editors |
| `ui.gallery` | Task cards, boards, challenges, new-task dialog, records window |
| `ui.character` | Level badge and character strip |
| `ui.app` | `App`, the main window |
| `ui.mini` | `MiniWindow`, the always-on-top mini window |
| `main` | Start-up: open the database and show the window |

## Open decisions
- Login system: multiple local profiles, each with its own password, a database encrypted with
  the `cryptography` package, and a one-time recovery key (in progress).
