# Android app and sync: design

Status: phases 1 (sync-ready data), 2 (phone build check) and 3 (merging) are done; the rest is
the agreed plan. Decided on 2026-12-02:

- **Sync:** Wi-Fi pairing. Pair once by scanning a QR code on the desktop. After that,
  phone and desktop sync whenever they're on the same network and the desktop app is open.
  No server or account. The design leaves room for a cloud transport later.
- **Phone app:** Python + [Flet](https://flet.dev). It reuses the core (`domain`, `catalogue`,
  `vault`, `storage`, `profiles`, `service`) unchanged; only the screens are new.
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
| Built-in catalogue tasks get a uid derived from their title (UUID5) | Each device seeds the catalogue itself; matching uids stop duplicates. |
| A `stamp` on each synced row and setting: a hybrid logical clock value, `<ms>-<counter>-<device>` | Decides which edit wins. It sorts as plain text, like wall-clock time, but never goes backwards, even if a phone's clock is wrong. |
| A `tombstones` table (table, uid, stamp) | A delete has to travel to the other device. |
| A log's uid is `<task uid>@<day>`; awards travel with their log | The same task done on the same day matches on both devices. |
| Settings are split into **shared** settings (character name, today's challenge reroll) and **device** settings (everything else: theme, sound, window sizes, filters, note colour) in `domain/settings.py` | Your phone's theme shouldn't change your desktop's. Only shared settings sync. |
| Today's challenges were already dealt from a seed of the date and reroll count; they're now ordered by title, not local id | Both devices deal the same challenges, given the same tasks and the shared reroll count. |
| A `device` table (this device's id) and `peers` (each paired device's id, name, and the stamp synced up to) | Each sync sends only what changed since the last one. |

The migration fills uids and stamps for existing rows, so current profiles carry over.

**How stamping works.** SQLite triggers do it, so the stores didn't change. A local insert
gets a uid and a stamp, a local update gets a new stamp, and a delete writes a tombstone.
A row written *with* its own uid and stamp, as a merge will do, is kept as given. The
triggers call `ngu_uid()` and `ngu_stamp()`, which the app registers on its connection.
Another SQLite tool can still read the database but can't change it.

**Pairing must give the phone a new device id.** The copied database brings the desktop's
`device` row with it; phase 4 replaces it on the phone.

### Merge rule
Merging is per row, and the newest stamp wins. That covers tasks, journal bullets, notes,
shared settings and tombstones. A log is per (task, day): completing a task on the phone and
undoing it on the desktop resolves to whichever happened last. Merging is idempotent and
order-independent, so a sync that's interrupted halfway can simply run again.

XP, streaks, levels and records are all *computed* from logs. They never sync themselves,
so both devices always agree once their logs match.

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

- **Security.** The pairing code is single-use and expires after 5 minutes, so nobody else
  on the network can copy the profile. Even a copied profile is still sealed by its password.
  After pairing, every session derives a fresh key from the profile's data key and both
  sides' random nonces (HKDF). Each message is sealed with AES-256-GCM using the same `vault`
  code as the files. A device that doesn't hold the data key can't take part.
- **Discovery.** The phone sends a UDP broadcast and the desktop answers. It falls back to
  the last known address, then to scanning the QR again. Windows will ask once to allow the
  app through the firewall.
- **Code layout.** The `sync/` package (layer 3, between `storage` and `service`) holds
  `changes`, `merge` and `peers` (phase 3); phase 4 adds `protocol` (messages and sealing),
  `transport` (sockets) and `discovery`. The hybrid logical clock is `domain/clock.py`. The
  UIs call it through a small `Syncer` service. The desktop listens on a background thread and hands results to the Qt thread.

## 3. The Android app

- `numbergoup/ui_mobile/` is the Flet UI, at layer 4 beside `ui_qt`. The architecture tests
  keep Flet inside it and Qt inside `ui_qt`.
- `mobile/` holds the Flet project (`main.py`, `pyproject.toml`, icon). It bundles the
  `numbergoup` package and builds with `flet build apk`.
- **Sound:** a small adapter plays the same generated WAVs through Flet's audio control.
  The core's `SoundPlayer` keeps its current interface.
- **Data:** the app's private storage on the phone, in the same layout as the desktop.
- **Packages:** `cryptography` has pre-built Android wheels on Flet's package index, and the
  rest of the core is standard library. This is the main thing the first phone build proves.

### Phone build check results (phase 2, 2026-12-03)
`ui_mobile/check.py` runs the real core and times each step; `tools/build_android.py` builds it.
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
7. **Polish:** syncing on open and after changes, a signed release APK, and install notes.

## Risks to watch
- Scanning a QR code from Flet may need an add-on package. The fallback is typing a short
  code shown under the QR.
- Some Wi-Fi networks (guest or office) block devices from seeing each other. Then the
  phone can't sync until a cloud transport is added.
- scrypt at the desktop's cost (about 128 MB) took 0.34s on a Pixel 7 (phase 2). Older phones
  may be slower; each profile's `keys.json` already records its own cost if that's ever needed.
