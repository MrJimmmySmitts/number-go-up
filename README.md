# Number Go Up

RPG-style life task tracker, bullet journal and note taker. Qt (PySide6) + SQLite, plus the
`cryptography` package for encrypting each profile's data.

Free and open source under the [MIT licence](LICENSE), by AlloWorld Inc. It collects
nothing: see the [privacy policy](docs/privacy.md). Plans for the Play Store and desktop
installers are in [docs/distribution.md](docs/distribution.md).

## Install
Windows and Linux downloads (no Python needed), and how to build them:
[docs/install-desktop.md](docs/install-desktop.md). The Android app:
[docs/install-android.md](docs/install-android.md): a signed APK on each GitHub Release.
The Play Store is on hold; its checklist is ready in [docs/play-store.md](docs/play-store.md)
(the listing and graphics are in `packaging/play/`).

## Run from source
Needs Python 3.11+ and:
```
python -m pip install cryptography PySide6-Essentials qrcode
```

Double-click `NumberGoUp.pyw`, or `pythonw NumberGoUp.pyw`, or `python -m numbergoup`.
The launcher only imports the `numbergoup` package beside it, so keep the two together.
If a package is missing, the app says which and how to install it.

## The Tavern
After you log in, the app opens maximised on **The Tavern**, its home page; **Mini view**
swaps to a small always-on-top window and back. The title bar has Records, Unlock Mode,
Settings (sound, volume, light or dark, Link a phone) and Mini view.

The panels (Character, Taproom, Daily tasks, Weekly duties, Challenges, Bullet journal and Notes) sit
on a grid 4 columns wide; 4 rows fill the screen, and the Tavern scrolls when panels reach
further down. Daily tasks, Weekly duties and Challenges show their cards a page at a time:
the page in focus sits in the middle with faded glimpses of the pages either side, and the
round arrows, the dots underneath, a click on a faded glimpse or the mouse wheel turn the
page (press and hold a card to complete it). **Unlock Mode** covers them so they can be arranged: drag one to move it, and
drag its bottom-right corner or pick a size on it to resize it (the corner snaps to the
nearest size). **Lock layout** saves the layout to the profile; **Reset layout** goes back to
the default. Every panel can take every size, in grid cells (columns by rows), each shown
with a small picture in the size menu:

| Size | Cells |
|---|---|
| Small | 1 × 1 |
| Wide | 2 × 1 |
| Long | 1 × 2 |
| Banner | 4 × 1 |
| Square | 2 × 2 |

Dropping a panel on another makes them trade places, each keeping its size; anything still
in the way moves down, as it does when a panel grows. Once panels reach below the screen,
rows left wholly empty close up, and the spare row to drop into appears only while a panel
is being dragged. Panels one row tall or one column wide show a compact version (no search
box, skills or saved-notes list, for example).

## The Taproom and coin
The Taproom is the Tavern's slow idle game, and the first of the games tied to the stats (the
plan is in [docs/tavern-games.md](docs/tavern-games.md)). Games never give XP: only real
tasks do.

- **Coin.** Every finished task pays coin: its rarity's XP divided by ten, rounded up (1 for
  Common up to 40 for Legendary). Undoing a task takes it back.
- **Takings.** The Taproom earns a few coin an hour by itself, up to 8 hours' worth, which
  then waits to be collected (nothing is lost). Its panel shows the coin, what's waiting and
  a Collect button; **Open** shows the full Taproom page (Esc goes back).
- **Rooms.** The Garden, Forge, Library, Observatory, Hearth and Adventurers' board are open
  from the start, each the home of one stat's game. There's nothing to build: Enter on a room's card
  plays its game. (The games are early scaffolding and likely to change.)
- **The Garden** (Vigour's game): Enter on its card, or the Garden line on the Taproom panel. Pick a seed, plant it in an empty plot, and harvest it
  when it has grown; nothing wilts. Each harvest stocks the kitchen, raising the takings for
  a while (mint +10% for 12h, lavender +25% for 24h, moonpetal +50% for 48h, up to double).
  Vigour level opens more plots (2 to 12), grows things faster and unlocks the rarer seeds.
- **The Forge** (Might's game): a marker sweeps along the anvil:
  press Space (or click) to strike while it's in the glowing band, five strikes a piece. The
  band's bright centre scores double; the total makes a rough, fine or masterwork piece, and
  better pieces (and harder metals: iron, steel at Might 5, mithril at Might 10) make more
  **fittings**. Play as much as you like, but only a few pieces a day are kept (3, plus one
  every 3 Might levels, up to 10); after that rounds are practice. Might also widens the band.
- **The Library** (Wits' game): slide the numbered blocks into
  order, with the gap last: click a block in line with the gap (a whole run slides at once)
  or use the arrow keys, and Space starts the next puzzle. Each solve makes **blueprints**:
  1 from the Primer (3×3), 2 from the Treatise (4×4, Wits 5), 4 from the Codex (5×5,
  Wits 10). Only a few solves a day are kept (2, plus one every 4 Wits levels, up to 6);
  after that puzzles are practice. Every puzzle is mixed by legal moves, so it can be solved.
- **The Observatory** (Spirit's game): find a sketched shape
  among the stars: click a star, then another to join them. Lines that belong stay lit; the
  rest fade, and there's no timer. Spirit reveals more of the sky (nine constellations, up
  to Spirit 15), and one can be charted a night. Each charted constellation blesses the
  Taproom for good: a little more coin an hour, or takings that pile up for longer.
- **The Adventurers' board** (Kinship's game): send a party on a short trip. At each stop,
  choose the sure way (1 trophy, press 1) or the bold way (2 trophies or none, press 2);
  Space sets out. Each trip's story goes in the board's chronicle. Kinship opens further
  destinations (the old mill up to Dragon's peak at Kinship 12), brings more luck and keeps
  more trips a day (2, plus one every 4 Kinship levels, up to 6); after that trips are
  practice. **Trophies** pay for later upgrades.
- **The hearth fire** (Hearth's game): stoke the fire (Space) whenever you like. It burns
  down by itself (4 hours at first), making **warmth** while it's lit, and nothing is lost
  when it goes out. Hearth level makes it burn longer (up to 12 hours) and give more warmth.
  Warmth pays for the cosy upgrades.
- **Upgrades.** Coin and fittings fit out the Taproom: oak barrels and brass taps raise the
  takings an hour, and a deep cellar lets them pile up for 4 more hours. Later upgrades also
  need blueprints (a painted sign, a fireside snug and a brewhouse), trophies (a trophy
  wall, guest rooms and a minstrel's corner) or warmth (warm rugs, a great hearth and an
  inglenook).
- **Tiers.** Character level makes the Tavern grander: a roadside shack, an inn at level 5
  and a great hall at level 12, multiplying the takings.

Coin is never stored as a total: it's worked out from the logs and the games' **ledger**
(entries are only ever added), so a phone and computer always agree once synced. A sync
between this version and an older phone app is refused until the phone is updated.

## Stats
Every task trains one or more of six stats, each covering an area of daily life:

| Stat | Covers |
|---|---|
| Might (MGT) | Exercise, movement and sport |
| Vigour (VIG) | Sleep, food, water, medication and hygiene |
| Wits (WIT) | Work, study, reading and learning |
| Hearth (HRT) | Chores, cooking, errands, admin and bills |
| Spirit (SPR) | Rest, mindfulness, journaling and hobbies |
| Kinship (KIN) | Friends, family, calls and kindness |

They replaced the six D&D attributes (Strength, Constitution, Intelligence, Dexterity, Wisdom
and Charisma, in that order). The database still stores those first names, so older profiles
and synced phones need no rewriting. Schema 8 re-tags built-in tasks that fit a different stat
better (`data/retag-v8.txt`), unless you had changed their stats yourself.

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
The tools are pinned in `requirements/dev.txt` (`python -m pip install -r requirements/dev.txt`).
GitHub Actions runs the tests (on Linux and Windows), ruff and mypy on every push to `main`
and every pull request (`.github/workflows/checks.yml`).

```
python -m unittest discover -s tests -v
ruff check . && ruff format --check .
mypy   # the app and the tests; pyproject.toml lists the files
python -m coverage run -m unittest discover -s tests && python -m coverage report
python tools/qt_preview.py --seed --shots shots   # screenshots of every screen, light and dark
```
The code follows PEP 8 strictly, through ruff (lines and docstrings up to 99 characters, Google-style docstrings on everything public); `pyproject.toml` has the rules. mypy checks the tests as strictly as the app. Coverage counts branches too. Every file uses LF line endings, which `.gitattributes` enforces.

`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them. `tests/checks.py`, `tests/qt_fakes.py` and `tests/phone_fakes.py` are shared helpers, not tests themselves. A window's parts are typed `X | None` until it's built, so tests reach for them with `present(...)` from `checks.py`, which fails the test clearly if the part isn't there.

## Layout of the `numbergoup` package
One module per concern, in layers. A module imports only from lower layers (or from its own
package); `tests/test_architecture.py` enforces this, plus no import cycles and no use of
another module's private names.

| Layer | Package / module | What's in it |
| --- | --- | --- |
| 0 | `domain/` | Records and rules, one module per concept: `constants`, `errors`, `text`, `skills`, `rarity`, `streaks`, `journal`, `categories`, `schedule`, `tasks`, `progress`, `notes`, `corner`, `clock` (change stamps for sync), `settings` (which settings sync), `about` (the version and what About says; must match `pyproject.toml`) |
| 1 | `catalogue` | Loads the built-in tasks from `data/catalogue.txt` (edit tasks there, not in code) |
| 1 | `palette` | Light and dark palettes, rarity and skill colours, shared by the UI and tools |
| 1 | `tavern` | The Tavern's layout: grid, panel sizes, moving, resizing, saving (no toolkit) |
| 1 | `games/` | The games' rules (no toolkit): `ledger` (entries), `coin`, `taproom` (takings, rooms, tiers), `upgrades`, `garden` (plots, seeds, the kitchen), `forge` (rounds, metals, pieces), `library` (puzzles, tomes, solves), `observatory` (constellations, tracing, blessings), `adventurers` (destinations, trips, the chronicle), `hearth` (stoking, warmth) |
| 1 | `vault` | Encryption: data keys, scrypt/HKDF, AES-GCM sealing, `keys.json` |
| 2 | `storage/` | `database` (the core: plain or encrypted, `connection`, `transaction()`, backups), `schema` (schema v9 and migrations), `retag` (moving built-in tasks onto the new stats), `stamps` (uids, change stamps and tombstones, for sync), `legacy` (Daybook import), `files`, and one store per area: `journal`, `tasks`, `logs`, `notes`, `settings`, `ledger` (the games) |
| 3 | `sync/` | Merging two copies of a profile: `changes` (rows as plain data, read since a stamp), `merge` (newest stamp wins, tombstones), `peers` (linked devices and how far each has synced); over Wi-Fi: `channel` (sealed messages), `handshake`, `session`, `pairing` (one-time codes, invites), `server` (the desktop), `client` (the phone), `receiver` (the computer taking a profile made on a phone), `discovery` (UDP) |
| 4 | `profiles` | `ProfileStore`: create, unlock, recover, change password, delete, import, locking |
| 4 | `service/` | One service per area: `journal`, `tasks`, `challenges`, `notes`, `progress`, `taproom` (coin, takings, upgrades), `garden`, `forge`, `library`, `observatory`, `adventurers`, `hearth`, sharing a `hub` (clock, change notifications, preferences). `book.Book` builds them: `book.journal`, `book.tasks`, ..., and `merge`s a linked device's changes; `replica` makes a `Book` one end of a sync |
| 4 | `sound` | Generated effect WAVs, volume, `SoundPlayer`, and `DesktopOutput` (the phone plugs in its own output) |
| 5 | `wording/` | The Tavern's words and icons, shared by both UIs (no toolkit): `taproom` (coin, takings, materials), `garden`, `hearth` |
| 6 | `ui_qt/` | The Qt (PySide6) UI: `style`, `app_icon` (the window and taskbar icon), `host` (the small interfaces components get instead of `MainWindow`), `widgets/` (one widget per module), `character`, `gallery/` (`task_card`, `paging`, `dots`, `carousel`, `board`, `challenges`), `editors/`, `hold`, `rewards`, `task_menu`, `phone_link` (the sync listener and pairing codes), `profile_taker` (taking a profile made on a phone), `runner` (database work on the UI thread), `smoke` (the window part of the smoke test), `windows/` (`login`, `records`, `mini`, `link_window` ("Link a phone"), `new_task_dialog`), `games/` (`taproom/` (`takings`, `panel`, `room_card`, `upgrade_card`, `page`), `garden/` (`plot_card`, `page`), `forge/` (`look`, `anvil`, `page`), `library/` (`look`, `board`, `page`), `observatory/` (`look`, `sky`, `page`), `adventurers/` (`look`, `page`), `hearth/` (`page`)), `tavern/` (`title_bar`, `settings_menu`, `grid` (placing and scrolling the panels), `slot`, `size_icon` and `arranger` for Unlock Mode), `app` (the main window, The Tavern), `main` (start-up) |
| 6 | `ui_mobile/` | The Android (Flet) UI: `companion` (profiles, pairing, syncing and the Tavern's actions, no Flet), `autosync` (syncing by itself, no Flet), `today` and `tavern` (what the screens show, no Flet), `paths`, and `views/` (the Flet screens: `app`, `host`, `login_view`, `create_view`, `link_view`, `give_view`, `today_view`, `tavern_view`, `records_view`, `hold`, `sound_output`) |
| 7 | `smoke` | `--smoke-test`: checks an installed copy works (a throwaway profile, the main window off screen; its Qt part is `ui_qt/smoke`) |
| 8 | `main` | Start-up: check the packages are installed, then open the Qt UI (or run the smoke test) |

## Adding a feature
- Put it in its own module (or package) in the right layer, and connect it at one place.
- Storage: add a store in `storage/` that uses only `Database.connection` and
  `Database.transaction()`. Schema changes go in `storage/schema.py` with a migration.
- Logic: add a service in `service/` and build it in `service/book.py`.
- UI: build it in `ui_qt/`. A component takes a host interface from `ui_qt/host.py` listing
  exactly what it uses (add one if needed); only `ui_qt/main` may import `ui_qt.app`.
- New top-level module? Add it to `LAYERS` in `tests/test_architecture.py`.

## Trying it out
The UI is Qt (PySide6); it replaced the original Tkinter UI. The architecture tests keep Qt
inside `ui_qt/`, so the rest of the package stays toolkit-free. To try the app on a
throwaway data folder:

```
python tools/qt_preview.py            # a temporary data folder; your profiles aren't touched
python tools/qt_preview.py --seed     # with old data to import and some XP
```

## Android app
An Android app works on its own or syncs with the desktop over Wi-Fi. Installing, linking and
building it: [docs/install-android.md](docs/install-android.md). The design:
[docs/mobile-and-sync.md](docs/mobile-and-sync.md).

- On the phone, **Create a profile** to use it alone.
- To take a computer's profile: on the desktop, **Link a phone** (under Settings) shows a
  one-time code (and a QR code) and lists the linked phones. On the phone, **Link to a
  computer** and type that code; the phone finds the computer on the Wi-Fi and copies the
  profile. Unlock it with the same password.
- To give a computer a profile made on the phone: on the desktop's list of profiles, **Add a
  profile from a phone** shows a code; on the phone, **⋮**, **Add to a computer** and type
  it. Unlock it on the computer with the phone's password; then they sync.
- The phone has Today (press and hold to complete), quick add, a journal line, level and XP;
  the Tavern (coin and takings with Collect, planting and harvesting the Garden, stoking the
  hearth fire); and Records, with the desktop's sounds. It syncs by itself when opened and shortly after
  each change while Number Go Up is open on the computer; **Sync** in its top bar syncs now.

- Needs Android Studio (for the SDK and emulator) and
  `python -m pip install "flet[all]" flet-audio`.
- Try it on the desktop: `flet run mobile/src/main.py`.
- Build it: `python tools/build_android.py` (add `x86_64` for an emulator-only build, or
  `--release` to sign with your own key). The first build downloads Flutter, so it's slow.
  The APK lands in `mobile/build/apk`.
- Install it on a running emulator or a phone with USB debugging on:
  `adb install -r mobile/build/apk/numbergoup.apk`.

## Desktop builds
`python tools/build_desktop.py` bundles the app with PyInstaller for the system it runs on,
smoke-tests the bundle, then makes the installer in `dist/`: an Inno Setup `.exe` on
Windows, an AppImage on Linux. Details and the tools each needs:
[docs/install-desktop.md](docs/install-desktop.md). The packaging files are in
`packaging/` (`numbergoup.spec`, `windows/numbergoup.iss`, `linux/`).

## Releases
Pushing a version tag (`v0.3.0`) makes GitHub Actions build the Windows and Linux
downloads and the signed Android APK, and put them in a
draft GitHub Release (`.github/workflows/release.yml`). The steps are in
[docs/distribution.md](docs/distribution.md), section 4.

## Icons
`tools/make_icons.py` draws the icon (three rising bars on indigo) and writes every size:
`numbergoup/data/icon.png` (the window icon), `packaging/icons/` (Windows `.ico`, the Play
Store's 512 px PNG) and `mobile/src/assets/icon.png` (the phone's glyph;
its background colour is in `mobile/pyproject.toml`). Change the drawing there and rerun it
(needs Pillow).

## Open decisions
- Switching profile or locking without closing the app (today: close and reopen).
