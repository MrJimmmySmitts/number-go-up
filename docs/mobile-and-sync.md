# Android app and sync: design

Status: all seven phases are done (1 sync-ready data, 2 phone build check, 3 merging,
4 Wi-Fi transport, 5 desktop pairing UI, 6 phone companion app, 7 polish). Installing and
building the phone app: [install-android.md](install-android.md). Decided on 2026-12-02:

- **Sync:** Wi-Fi pairing. Pair once by scanning a QR code on the desktop. After that,
  phone and desktop sync whenever they're on the same network and the desktop app is open.
  No server or account. The design leaves room for a cloud transport later.
- **Phone app:** Python + [Flet](https://flet.dev). It reuses the core (`domain`, `catalogue`,
  `sealing` (and the `sealbox` library), `storage`, `profiles`, `service`) unchanged; only the screens are new.
- **First version:** a companion app. It has login, today's tasks and duties with
  hold-to-complete, quick add, a journal line, level and XP, and Records. Boards with
  filters, notes and challenges come later.
- **Testing:** the Android emulator for quick checks, and an APK on a real phone.

## 1. What has to change in the data

Rows had only local integer ids and deletes removed them, so two copies couldn't be merged.
Schema v7 (`storage/stamps.py`, `domain/clock.py`) makes each copy mergeable:

| Change | Why |
| --- | --- |
| A `uid` (random UUID) on `tasks`, `journal_entries`, `logs` and `notes` | Integer ids differ between devices; the uid is what sync matches on. Local integer ids stay for the UI and foreign keys. |
| Default tasks get a uid derived from their title (UUID5) | Each device adds them itself (from the routine survey); matching uids stop duplicates. |
| A `stamp` on each synced row and setting: a hybrid logical clock value, `<ms>-<counter>-<device>` | Decides which edit wins. It sorts as plain text, like wall-clock time, but never goes backwards, even if a phone's clock is wrong. |
| A `tombstones` table (table, uid, stamp) | A delete has to travel to the other device. |
| A log's uid is `<task uid>@<day>`; awards travel with their log | The same task done on the same day matches on both devices. |
| Settings are split into **shared** settings (character name, today's challenge reroll) and **device** settings (everything else: theme, sound, window sizes, filters, note colour) in `domain/settings.py` | Your phone's theme shouldn't change your desktop's. Only shared settings sync. |
| Today's challenges were already dealt from a seed of the date and reroll count; they're now ordered by title, not local id | Both devices deal the same challenges, given the same tasks and the shared reroll count. |
| A `device` table (this device's id) and `peers` (each paired device's id, name, and the stamp synced up to) | Each sync sends only what changed since the last one. |
| A `vaults` table (Magical Locks' Vaults of the Ancients in play), with no stamps; the relics found go in the ledger | A vault played on two devices could only be one or the other's, so each keeps its own. The relics are the arcanist's collection, so they sync, as do The Hourglass's shards and crystals. |

The migration fills uids and stamps for existing rows, so current profiles carry over.

**How stamping works.** SQLite triggers do it, so the stores didn't change. A local insert
gets a uid and a stamp, a local update gets a new stamp, and a delete writes a tombstone.
A row written *with* its own uid and stamp, as a merge will do, is kept as given. The
triggers call `ngu_uid()` and `ngu_stamp()`, which the app registers on its connection.
Another SQLite tool can still read the database but can't change it.

**Pairing gives the phone a new device id.** The copied database brings the desktop's
`device` row with it, so a linked copy carries a `new-device` marker and gets its own id the
first time it's unlocked (`ProfileStore.add_linked`, `Database.new_device`).

### Merge rule
Merging is per row, and the newest stamp wins. That covers tasks, journal bullets, notes,
shared settings and tombstones. A log is per (task, day): completing a task on the phone and
undoing it on the desktop resolves to whichever happened last. Merging is idempotent and
order-independent, so a sync that's interrupted halfway can simply run again.

A note's bullet levels (how far each is indented) travel inside its `body`, as leading
tabs on each bullet, so the note row, the schema and the sync messages are as they were.
Typed text never holds a tab, a level past the deepest (three) is cut when read, and a
device from before levels shows the words, keeping them (at the top level) if it saves the
note.

A journal bullet's level is a column of its own (`level`, schema 22), sent with the
bullet's other fields. It's one of the fields added since devices began syncing
(`ADDED_FIELDS`): a change from a device from before levels has none, and keeps the
level already stored (a new bullet starts at the top). A level that isn't a whole number
from 0 to 3 is refused with the rest of that change. Only the top bullets count towards a
day's tier, so a device from before levels, counting every bullet, may score a day
higher until a newer device re-scores it.

XP, streaks, levels and records are all *computed* from logs. They never sync themselves,
so both devices always agree once their logs match.

What's done in the app (clicks, keys, times opened ...) is counted by each device into a
`usage` row a day of its own, named `<device>@<day>` (sync protocol 8, schema 19). Only
that device changes it, so the newest stamp always wins cleanly, and the totals are the
sum of every device's rows. A row not named after its own device and day is rejected, and
its counts are read with every value checked, so another device can't take one's place.

A secret found is a `secrets` row named `secret-<key>` (sync protocol 9, schema 20), the
same on every device: found on both, it's one row. Found stays found (rows are never
deleted). A row not named after its own key is rejected, and a key the app doesn't know
is never shown.

**How it's built (phase 3).** `sync/changes.py` reads every row stamped after a given stamp as
a `Change` (kind, uid, stamp, plain JSON-friendly data; a log carries its task's uid and its
awards). `sync/merge.py` merges a batch in one transaction:

- A change is applied only if its stamp beats both this device's row and any tombstone for it.
  It keeps its stamp, so merged rows never bounce back as new changes.
- Tasks go first so logs find them. Tasks are never deleted (their XP stays), so a task's
  delete archives it.
- A malformed change, an unshared setting, or a log whose task isn't here is rejected on its
  own; the rest still merge.
- `Book.merge` then re-scores the journal for days whose bullets changed, since the journal's
  XP depends on how many bullets the day has across both devices, and reloads settings.

`sync/peers.py` keeps, for each linked device, the stamp it has our changes up to, so a sync
sends only what's newer. Merged rows keep their older stamps, so changes arriving from one
device rewind every *other* device to just before them; otherwise a third device that had
already synced past those stamps would never get them.

## 2. Pairing and sync over Wi-Fi

```
Desktop (Qt)                                 Phone (Flet)
"Link a phone" -> shows QR:                  scan QR (or type the short code)
  address, port, profile id,       <-------  connect
  one-time pairing code                      send pairing code
  check code, send keys.json + database ---> save as a local profile
                                             unlock with the SAME password
later, on the same Wi-Fi:
  listening (only while the app is open)     broadcast "where's profile X?" (UDP)
  answer with address              <-------
  handshake: prove both hold the data key (no key or password crosses the wire)
  exchange changes since the last sync, both ways, sealed with AES-GCM
  merge, save, show "Synced 12 changes"
```

- **Giving a phone-made profile to a computer (distribution phase D2).** The other way
  round: the computer's login window shows a code (**Add a profile from a phone**), answers
  "who'll take a profile?" broadcasts, and listens with a `sync/receiver.ProfileReceiver`.
  The phone connects in `give` mode, proves the code in the handshake, and sends its
  `LinkBundle` (naming itself as `sender`). The computer saves it with `add_linked` and, on
  its first open, records the phone as a linked device that has everything. Details:
  [distribution.md](distribution.md).
- **Typing the code (phase 6).** Flet has no QR scanner, so the phone pairs by typing the
  code. It finds the computer by broadcasting "who's pairing?"; only a desktop showing a live
  code answers, with its profile id and port (`discovery.find_pairing`). If broadcasts are
  blocked, the phone can type the address shown under the code and asks that computer
  directly. The QR code stays on the desktop for a scanner later.
- **Pairing (`sync/pairing.py`).** The desktop shows an invite (`NGU1 <address> <port>
  <profile id> <code>`) as a QR code, with the code under it to type. The code is 10
  characters from a 32-letter alphabet with no I, O, 0 or 1 (50 bits). It works for one attempt,
  right or wrong, and for 5 minutes. The pairing session key comes from the code, so only a
  device that has it gets through. The desktop then sends the profile's name, `keys.json` and
  encrypted database; both stay sealed by the password, so even a copy someone intercepted (and
  cracked the code for) is no use without it.
- **Handshake (`sync/handshake.py`).** Two hellos in the clear (mode, profile id, device ids and
  names, 16-byte random nonces), then each side sends a sealed "hello". The session key is HKDF
  of the shared secret, the nonces and both hellos. When syncing, the secret is the profile's
  data key; `sealbox.seal.Sealer.derive` derives from it without the key leaving the sealer. A device
  that doesn't hold the key fails right there, and no key or password crosses the wire.
- **Messages (`sync/channel.py`).** Length-prefixed JSON, sealed with AES-256-GCM. Each seal is
  bound to its sender and its number in the conversation, so messages can't be replayed,
  reordered or reflected back.
- **Syncing (`sync/session.py`).** The phone sends what the desktop hasn't had; the desktop
  merges it, confirms, and sends its own; the phone merges and confirms. Each side records how
  far the other got (`peers.synced_to`) only once it's confirmed, so a sync cut off part way
  just sends the same changes again. Rows whose latest stamp is the receiver's own are left
  out of what's sent.
- **The desktop's server (`sync/server.py`).** Listens on TCP port 47474 while a profile is
  open, on its own thread, one connection at a time (`sync/listener.py`, which the receiver shares). Database work goes through a runner, so
  the Qt UI can do it on its own thread. It refuses other profiles, devices that need pairing
  again, and pairing with no live code. The phone side is `sync/client.py`.
- **Discovery (`sync/discovery.py`).** The phone broadcasts "who has profile X?" on UDP port
  47475 and the desktop answers with its sync port. It falls back to the last known address,
  then to scanning the QR again. Windows will ask once to allow the app through the firewall.
- **The desktop's screens (`ui_qt/`).** "Link a phone" in the header opens `link_window`: the
  invite as a QR code (`widgets/qr_code`, drawn dark on white in both themes), the code to
  type, its countdown, a New code button, and the linked phones with when each last synced,
  the start of its device id (the latest marked where names repeat) and an Unlink button,
  then any unlinked phones with Let it sync again. `phone_link.PhoneLink` owns the server and the discovery responder and
  reports with Qt signals; `runner.UiRunner` does the server's database work on the UI thread.
  Nothing listens until the profile has a linked phone or the window opens, so Windows only
  asks about the firewall once someone links a phone. It tries port 47474, then any free one.
  Unsaved journal and note typing is saved before a phone's changes are merged. Each sync shows
  in the status line ("Synced with Pixel: 3 in, 1 out.").
- **Unlinking.** It forgets the phone and adds its device id to a device-only setting
  (`sync.unlinked`, with its name in `sync.unlinked.names`; `service/turned_away`); the
  server turns that id away from then on and tells the phone how to fix it on the computer.
  Let it sync again takes the id off the list: the phone's next sync sends what it has and
  gets everything back. Pairing again (a fresh copy, a new device id) also works.
- **Code layout.** The `sync/` package is layer 3, between `storage` and `service`: `changes`,
  `merge` and `peers` (phase 3); `channel`, `handshake`, `session`, `pairing`, `server`,
  `client` and `discovery` (phase 4). The hybrid logical clock is `domain/clock.py`. A `Book` is
  one end of a sync through `service/replica.py`.

## 3. The Android app

### The companion app (phase 6)
- **Screens (`ui_mobile/views/`):** `login_view` (a welcome screen with no profiles, else
  the password), `link_view` (type the code; the computer's address if it can't be found),
  `square_view` (the Town Square: level and XP (`character_card`), the Bounty Board, then
  today's journal with a line to add to it, then At a glance (the widgets); each section
  folds with a tap on its title (`fold_view`), kept in `phone.square.folded`. The Bounty
  Board stacks its desktop columns: a Dailies / Weeklies / Monthlies / Yearlies
  switch, quick add and a box to find in the list (it shows `phone.board.limit` tasks, five
  at first and chosen on the Theme screen, then Show all; a search, or a task just added,
  shows them all): today's duties and daily tasks, or the
  week's, month's or year's duties marked Today, their day (`THU`, `20 DEC`) or Missed; tasks that can be done now are pressed and held, each
  with its XP and coin (a missed duty asks first, then is done late); once every daily is
  done, Also done today? with a few suggestions from the built-in list, Did it on each,
  and Other ideas (`suggestions_view`); then the Main Quest's milestone with Done on each step (and a
  switch to the challenges), or today's challenges with New set; what's done today stays at
  the foot with Undo; the phone keeps its own list and side), `board_view` (the
  switches, badges and a duty due another day), `calendar_view` (the Calendar: Coming up, the next two weeks' events and day notes by
  day, an event tapped to change or delete it and a note to open its day, or the month, a grid of days with dots, whose picked day lists and adds events and
  notes, each tapped to change or delete, and its duties and tasks done; `calendar_month`,
  `event_form`), `budget_view` (the Coffers: Goals, a card each with + Add, New goal, and the
  month's free to grow with Send to goal, + Income and + Expense; or Money, the month against
  the plan, its entries and the plan, each tapped to change or delete; `goals_view`,
  `money_view`, `budget_forms`), `quest_board_view` (the Quest Board: a card for each
  quest, Craft and the Quest Tome, and a quest's milestones and steps with boxes to tick,
  + Step, a tap to change or delete a step, and the pencil to reshape or delete the quest
  in Quest Craft; `quest_forms`, `quest_craft_view`, `quest_tome_view`), `forms` (the pop-up forms they share, and the date
  picker), `quests_view` (Side Quests: the games as cards, each with its record and Play),
  `records_view` (Records, Bests or Numbers, in sections, from `pocket/records` and the
  games' `shelf/records`: the streaks, the personal bests, the Quest Board's records and each
  game's best at each variant; or the words written, when things get done and the totals), and `app` (the shell: the coin, Sync and Lock in the top bar (Lock also
  turns Remember me off: the login's box keeps the profile's key in the Android Keystore,
  `ui_mobile/device_keys`, so it opens by itself next time), the Town
  Square, Calendar, Coffers, Quest Board, Side Quests and Records along the bottom, one word each:
  Square, Calendar, Coffers, Quests, Games, Records, with the full name as the tooltip). `hold` is the
  press-and-hold row; its ring fills over the same time as on the desktop. Screens take a
  small `views.host.ScreenHost`, as on the desktop. The app holds each screen in a container of
  its own that fades in, kept while that screen shows, in a plain container. (Not Flet's
  `AnimatedSwitcher`: it builds what it holds with a new key whenever it is redrawn, so a tap,
  a toast or the coin changing sent the list back to the top.) A scrolling screen fills its
  list through `steady_rows.SteadyRows`, which keeps the list's rows and changes only what is
  inside them, so a redraw sends only what changed.
- **No toolkit below the screens:** `ui_mobile/companion.py` holds the profiles, the open one,
  pairing and syncing, and runs every use of the open profile under one lock (a sync runs on
  its own thread). `pocket/today.py` and `ui_mobile/quests.py` turn a `Book` into what the screens show. Both are
  tested without Flet.
- **Finding the computer to sync:** a broadcast first, then the last address that worked (kept
  in the device-only setting `sync.computer`, first set from pairing).
- **Not yet:** notes (they sync and keep, but the phone doesn't show them yet) and the
  routine survey, so the Bounty Board's tools on the phone are quick add and find. The Calendar and Coffers came to the phone on 2026-12-10, with
  everything the desktop's panels do (the companion's `diary` and `purse` parts).
- **Tried on the emulator (2026-12-03):** pairing by typing the code (with the address, as an
  emulator can't hear the computer's broadcasts), unlocking, press and hold, a journal line,
  and a sync both ways with a desktop on the same computer.
- **Tried on a Pixel 7 over Wi-Fi (2026-12-03):** pairing with the code alone (found by
  broadcast), syncing both ways, reopening, the fallback to the remembered address with the
  broadcast answerer off, and an unreachable computer (a clear message).

### Polish (phase 7)
- **Syncing by itself (`ui_mobile/autosync.py`):** when a profile opens, when the app comes
  back to the front, 5 seconds after the last change (a burst of changes goes in one sync),
  and as the app goes to the background with changes waiting. One sync at a time; asking
  during one runs one more straight after. These syncs stay quiet unless something comes in
  (then it redraws); a problem is only shown when Sync was pressed. The top bar's sync
  button (`ui_mobile/views/sync_mark.py`) shows each sync instead of a pop-up: it turns
  while syncing and ends in a tick (a badge counting what came in) or, when Sync was
  pressed, a warning; `AutoSync`'s `started` tells it a sync began. `Companion.changed` says
  when something changed.
- **A quick first sync:** at pairing the desktop picks the copy's device id and puts it in
  the bundle with the newest stamp in it, then records that the new device has everything up
  to there. So the first sync sends only what's new (before, all 833 changes of a new
  profile went again). The phone also shows in the desktop's linked list straight after
  pairing. A bundle without an id (from an older desktop) still works: the copy makes its own.
- **Sound:** `sound.SoundPlayer` now plays through a `SoundOutput`. The desktop's is
  `DesktopOutput` (as before); the phone's is `ui_mobile/views/sound_output.FletOutput`, one
  `flet_audio.Audio` per effect, made when the app starts: Flet only registers an `Audio`
  made while it's handling the page (as in `main`), and a charge-up then starts at once. The
  volume is set on the `Audio` itself. The charge-up plays while a task is held, then
  complete, level up or undo, following the profile's sound setting (the speaker button in
  the top bar).
- **Tried on the Pixel 7 (2026-12-03):** the first sync after pairing sent nothing from the
  desktop (it was 833 changes); a sync ran by itself on unlocking and about 5 seconds after
  completing a task; the charge-up and complete sounds played.
- **Building on Windows:** Flutter needs symbolic links once its packages change (as when
  `flet-audio` was added). If Developer Mode doesn't take effect, build from an administrator
  PowerShell. If Flet then runs in a missing folder, delete `mobile/build/.hash` so it
  regenerates its Flutter project.
- **Release builds:** `tools/build_android.py --release` signs with your own upload key (its
  location and passwords in `FLET_ANDROID_SIGNING_KEY_*` environment variables, which Flet
  reads itself). The APK's version is the project's, with a build number made from it.

- `numbergoup/ui_mobile/` is the Flet UI, at layer 4 beside `ui_qt`. The architecture tests
  keep Flet inside it and Qt inside `ui_qt`.
- `mobile/` holds the Flet project (`main.py`, `pyproject.toml`, icon). It bundles the
  `numbergoup` package and builds with `flet build apk`.
- **Sound:** a small adapter plays the same generated WAVs through Flet's audio service
  (phase 7). The core's `SoundPlayer` keeps its interface.
- **Data:** the app's private storage on the phone, in the same layout as the desktop.
- **Packages:** `cryptography` has pre-built Android wheels on Flet's package index, and the
  rest of the core is standard library. This is the main thing the first phone build proves.

### Phone build check results (phase 2, 2026-12-03)
A throwaway check app (`ui_mobile/check.py`, since removed: the companion app replaced it)
ran the real core and timed each step; `tools/build_android.py` built it.
Every step passed on both devices:

| Step | Emulator (x86_64, API 37) | Pixel 7 (arm64) | Desktop |
| --- | --- | --- | --- |
| Python and SQLite | Python 3.14.10, SQLite 3.53.4 | same | Python 3.12, SQLite 3.45 |
| Encryption (cryptography) | 48.0.0, 0.01s | 48.0.0, 0.02s | 0.01s |
| Make the profile (scrypt at the desktop's cost, first save) | 0.63s | 0.34s | 0.34s |
| Catalogue, log a task, level | 0.05s | 0.08s | 0.03s |
| Save and reopen (scrypt again) | 0.41s | 0.33s | 0.33s |

- The desktop's scrypt cost is fine on a current phone, so a cloned profile needs no change.
- The app keeps its data in `/data/user/0/com.alloworld.numbergoup/files/data/NumberGoUp`.
- A one-CPU APK is about 62 MB; the Python runtime is most of it.
- Building on Windows needs Developer Mode on (Flutter uses symbolic links). The first
  `flet build` downloads Flutter, its own JDK and the Android SDK parts it needs.

## 4. Phases (each one is a commit, with tests)

1. **Sync-ready data:** schema v7 (uids, stamps, tombstones, device and peers, shared vs
   device settings, seeded challenges). Desktop only. Tests cover the migration on the old
   fixtures.
2. **Phone build check:** a minimal Flet app that opens an encrypted profile with the real
   core, running on the emulator and your phone. This proves `cryptography`, SQLite
   `deserialize` and file storage work on Android. It needs Android Studio installed.
3. **Merging:** `sync/changes`, `sync/merge` and `sync/peers`. Tests merge two simulated devices: concurrent
   edits, deletes, complete-then-undo, and repeated or partial syncs.
4. **Wi-Fi transport:** the handshake, sealed messages, pairing and discovery. Tests run two
   ends over localhost.
5. **Desktop pairing UI:** "Link a phone" with the QR code, a list of linked devices, sync
   status in the status line, and unlinking.
6. **Phone companion app:** login, Today (hold to complete), quick add, journal line,
   level and XP, Records, and Link/Sync.
7. **Polish:** syncing on open and after changes, a quick first sync, sounds, a signed
   release APK, and install notes.

## Risks to watch
- Flet 1.1 has no QR scanner (`flet-camera` takes pictures but doesn't read codes), so the
  phone types the code. A scanner could come later.
- Some Wi-Fi networks (guest or office) block devices from seeing each other. Then the
  phone can't sync until a cloud transport is added.
- scrypt at the desktop's cost (about 128 MB) took 0.34s on a Pixel 7 (phase 2). Older phones
  may be slower; each profile's `keys.json` already records its own cost if that's ever needed.
