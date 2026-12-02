# Number Go Up

RPG-style life task tracker, bullet journal and note taker. Qt (PySide6) + SQLite, plus the
`cryptography` package for encrypting each profile's data.

## Run
Needs Python 3.11+ and:
```
python -m pip install cryptography PySide6-Essentials
```

Double-click `NumberGoUp.pyw`, or `pythonw NumberGoUp.pyw`, or `python -m numbergoup`.
The launcher only imports the `numbergoup` package beside it, so keep the two together.
If a package is missing, the app says which and how to install it.

The older Tkinter UI is still there as a fallback: `pythonw NumberGoUp.pyw --tk` (it needs
only `cryptography`). It'll be removed once the Qt UI has settled in.

## Profiles and encryption
Several people can use one computer, each with their own profile and password.

- Each profile has a random 256-bit data key that encrypts its database and backups with
  AES-256-GCM. The data key is stored in `keys.json`, sealed twice: under a key stretched
  from the password with scrypt (~128 MB), and under a key from the recovery code.
- The recovery code is shown once, when the profile is made. Either the password or the
  recovery code unlocks the profile; "Forgot password?" uses the code to set a new password.
- While a profile is open its database is decrypted in memory and written back, encrypted,
  after every change. A lock file stops the same profile opening twice.
- Profile names are not secret: they're listed in `profiles.json` for the picker.
- On first run, the first profile takes over any existing unencrypted `numbergoup.db`
  (and old Daybook data). Once the encrypted copy is checked, the unencrypted database
  and its backups are deleted. Daybook's own folder is never touched.

Data folder: `%APPDATA%\NumberGoUp` on Windows (`NUMBERGOUP_DATA_DIR` overrides it):

```
profiles.json                 names and ids
profiles/<id>/keys.json       sealed data key
profiles/<id>/numbergoup.ngu  encrypted database
profiles/<id>/backups/        encrypted daily backups (last 7)
sounds/                       generated sound effects, shared
```

## Check
```
python -m unittest discover -s tests -v
ruff check . && ruff format --check .
mypy numbergoup NumberGoUp.pyw
python tools/smoke.py NumberGoUp.pyw shots light --no-shots
python tools/smoke_login.py shots --no-shots
python tools/qt_preview.py --seed --shots shots   # Qt screens
```
`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them.

## Layout of the `numbergoup` package
One module per concern, in layers. A module imports only from lower layers (or from its own
package); `tests/test_architecture.py` enforces this, plus no import cycles and no use of
another module's private names.

| Layer | Package / module | What's in it |
| --- | --- | --- |
| 0 | `domain/` | Records and rules, one module per concept: `constants`, `errors`, `text`, `skills`, `rarity`, `streaks`, `journal`, `categories`, `schedule`, `tasks`, `progress`, `notes`, `corner` |
| 1 | `catalogue` | Loads the built-in tasks from `data/catalogue.txt` (edit tasks there, not in code) |
| 1 | `palette` | Light and dark palettes, rarity and skill colours, shared by both UIs |
| 1 | `vault` | Encryption: data keys, scrypt/HKDF, AES-GCM sealing, `keys.json` |
| 2 | `storage/` | `database` (the core: plain or encrypted, `connection`, `transaction()`, backups), `schema` (schema v6 and migrations), `legacy` (Daybook import), `files`, and one store per area: `journal`, `tasks`, `logs`, `notes`, `settings` |
| 3 | `profiles` | `ProfileStore`: create, unlock, recover, change password, delete, import, locking |
| 3 | `service/` | One service per area: `journal`, `tasks`, `challenges`, `notes`, `progress`, sharing a `hub` (clock, change notifications, preferences). `book.Book` builds them: `book.journal`, `book.tasks`, ... |
| 3 | `sound` | Generated effect WAVs, volume, `SoundPlayer` |
| 4 | `ui_qt/` | The Qt (PySide6) UI, the default: `style`, `host`, `widgets/`, `login`, `character`, `gallery/`, `editors/`, `hold`, `rewards`, `task_menu`, `records`, `new_task_dialog`, `mini`, `app` (the main window), `main` (start-up) |
| 4 | `ui/` | The Tkinter UI, kept as a fallback (`--tk`): `host` (the small interfaces components get instead of `App`), `theme`, `widgets/` (one widget per module), `editors/`, `gallery/`, `hold`, `new_task_dialog`, `records`, `character`, `mini`, `login`, and `app` (the main window, which ties them together) |
| 5 | `main` | Start-up: check the packages are installed, then open the Qt UI (or the Tk UI with `--tk`) |

## Adding a feature
- Put it in its own module (or package) in the right layer, and connect it at one place.
- Storage: add a store in `storage/` that uses only `Database.connection` and
  `Database.transaction()`. Schema changes go in `storage/schema.py` with a migration.
- Logic: add a service in `service/` and build it in `service/book.py`.
- UI: build it in `ui_qt/`. A component takes a host interface from `ui_qt/host.py` listing
  exactly what it uses (add one if needed); only `ui_qt/main` may import `ui_qt.app`.
  The Tk UI in `ui/` is frozen: no new features there.
- New top-level module? Add it to `LAYERS` in `tests/test_architecture.py`.

## Qt UI
The UI moved from Tkinter to Qt (PySide6) one screen at a time; Qt is now the default. Both
UIs share `numbergoup/palette.py` and the services, and the architecture tests keep the core
toolkit-free and the two UIs apart. To try it on a throwaway data folder:

```
python tools/qt_preview.py            # a temporary data folder; your profiles aren't touched
python tools/qt_preview.py --seed     # with old data to import and some XP
```

## Open decisions
- Switching profile or locking without closing the app (today: close and reopen).
