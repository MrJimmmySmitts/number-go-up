# The full version and licence keys

Number Go Up is free for its core: tasks, the journal, notes, the character and
syncing. A licence key, bought once, unlocks the full version: the **Quest Board**,
the **Coffers**, the **Calendar** and the seven games of **Side Quests**
(`Feature` in `numbergoup/licensing.py`).

## How it works

- **The seller signs keys; the app checks them.** The seller has a private signing
  key, locked under a password, kept outside this repository. The app has only its
  public half (`numbergoup/data/licence-public.key`), so it can tell a real key from a
  made-up one, offline, but can't make keys. The signing is Ed25519, in sealbox's
  `licence` module.
- **A key is text** such as `NGU1-AEBAG-…`, about 130 characters, meant to be pasted.
  It holds an edition (`full`), a serial number and the day it was issued, signed
  together with the prefix and the product (`number-go-up`), so a key for another
  product never opens this one.
- **One key, every device.** The key is kept as a shared setting (`licence.key`), so
  it syncs with the profile: entered on the computer, it unlocks every linked phone,
  and the other way round. Each device checks the key itself, so a damaged or forged
  key arriving by sync unlocks nothing. Older versions ignore the setting.
- **Locked means view only, never gone.** Until it's unlocked, the full version's
  panels and tabs still show what's in them, under a line that offers the key; clicks
  and typing in them are held back (scrolling still works). Removing a key deletes
  nothing.
- **No account, server or connection.** Nothing is sent anywhere to check a key; the
  privacy policy says so.

## Selling keys

The commands ask for the signing key's password themselves; it's never typed on the
command line or kept anywhere.

1. **Once:** `task licence:signing-key` makes the signing key in your home folder
   (`numbergoup-licence-signing.pem`) and writes its public half into the app. Commit
   `numbergoup/data/licence-public.key`, then build. Back the signing key up, with its
   password, like the Android keystore: without it no more keys can be made, and anyone
   who has it can make them. Making a new one would stop every key sold so far.
2. **For each batch:** `task licence:keys -- 100` writes 100 keys, one per line, to
   `numbergoup-licence-keys-<first>-<last>.txt` in your home folder, ready to upload to
   the store, which hands one to each buyer. Every key's serial number goes in
   `numbergoup-licence-ledger.csv` beside it, so serials never repeat.
3. **The store link:** set `STORE_URL` in `numbergoup/licensing.py` once the store page
   exists; the Full version window and screen then show "Get a key".

## A key shared publicly

Offline keys can be copied: the source is public, and a key can be posted online.
That stops casual sharing, not a determined copier, which is the usual trade-off for
an app that never phones home. When a key turns up in public, find its serial in the
ledger and add it to `BLOCKED_SERIALS` in `numbergoup/licensing.py`; from the next
version it no longer opens.

## Later

If the phone goes on Google Play, Play expects purchases made in the app to go
through its own billing. Flet has no clear support for that yet, so the phone-only
purchase is for later; keys keep working for the APK from GitHub or the store.
