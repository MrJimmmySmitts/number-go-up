# Number Go Up

RPG-style life task tracker, bullet journal and note taker. Tkinter + SQLite, plus the
`cryptography` package for encrypting each profile's data.

## Run
Needs Python 3.11+ and `python -m pip install cryptography`.

Double-click `NumberGoUp.pyw`, or `pythonw NumberGoUp.pyw`, or `python -m numbergoup`.
The launcher only imports the `numbergoup` package beside it, so keep the two together.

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
```
`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them.

## Layout of the `numbergoup` package
Each module depends only on the ones before it (the UI imports `App` for type hints only):

| Module | What's in it |
| --- | --- |
| `domain` | Constants, rarity, skills, categories, streaks, records, plain data types |
| `catalogue` | The built-in catalogue of 830 tasks and the rules for picking from it |
| `vault` | Encryption: data keys, scrypt/HKDF key derivation, AES-GCM sealing, `keys.json` |
| `storage` | `Database` (plain or encrypted): schema v6, migrations, daily backups, legacy import |
| `profiles` | `ProfileStore`: create, unlock, recover, change password, delete, import, locking |
| `service` | `Book`: the operations the UI calls |
| `sound` | Generated effect WAVs and `SoundPlayer` |
| `ui.theme` | Palettes, fonts, small Tk helpers |
| `ui.widgets` | Chips, panels, fields (including password fields), progress bars, lists, date picker |
| `ui.editors` | Journal and notes bullet editors |
| `ui.gallery` | Task cards, boards, challenges, new-task dialog, records window |
| `ui.character` | Level badge and character strip |
| `ui.login` | `LoginScreen`: profile picker, unlock, create, recovery key, reset, change, delete |
| `ui.app` | `App`, the main window |
| `ui.mini` | `MiniWindow`, the always-on-top mini window |
| `main` | Start-up: find data to import, show the login screen, then the app |

## Open decisions
- Switching profile or locking without closing the app (today: close and reopen).
