# Number Go Up

RPG-style life task tracker, bullet journal and note taker. One Python file, standard library only (Tkinter + SQLite).

## Run
Double-click `NumberGoUp.pyw` (Windows, Python 3.10+), or `pythonw NumberGoUp.pyw`.

## Check
```
python -m unittest discover -s tests -v
ruff check . && ruff format --check .
mypy NumberGoUp.pyw          # mypy needs a .py name: copy to a temp .py if it refuses
python tools/smoke.py NumberGoUp.pyw shots light --no-shots
```
`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them.

## Layout of NumberGoUp.pyw
Domain (rarity, skills, catalogue of 830 tasks) → storage (`Database`, schema v6, migrations, daily backups) → service (`Book`) → sound (`SoundPlayer`) → UI (components, journal/notes editors, galleries, `App`, `MiniWindow`).

## Open decisions
- Single file vs package with a small launcher (leaning package before the login system).
- Login system: deferred.
