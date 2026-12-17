# Number Go Up: privacy policy

*Effective 16 December 2026. Applies to the Number Go Up desktop app (Windows, Linux)
and the Android app, made and sold by AlloWorld
(ABN 74 158 953 936), Victoria, Australia.*

## The short version

Number Go Up collects nothing. It has no accounts, no servers, no ads, no analytics and no
tracking. Everything you put in it stays on your own devices, encrypted.

## What the app keeps, and where

- Your **profiles** (tasks, journal, notes, calendar events and day notes, your budget and savings goals, quests, progress and the Town Square) are kept only on the
  device you use, in the app's own folder. Each profile is encrypted with a key that only
  your password (or your recovery code) can unlock. Its backups are encrypted the same way.
- AlloWorld never receives any of it, and can't read it or recover it for you. If you
  lose both your password and your recovery code, the profile can't be opened.
- **Remember me** is off unless you tick it when you unlock. Then the device keeps your
  profile's key (never your password) so the profile opens without the password next
  time, on that device only. The key is held by the device's own protection: on Windows,
  locked to your Windows account on that computer (DPAPI); on Linux, in your desktop's
  keyring; on a Mac, in your login Keychain; on Android, in the phone's Keystore. Anyone who can sign in to that account,
  or use the unlocked phone, can open the profile while it's on. It never syncs and is
  never part of a profile copied to another device. **Lock** (in Settings on a computer,
  in the top bar on the phone) turns it off and deletes the kept key, as does deleting
  the profile or unticking it when you next unlock.
- Some **settings** (such as light or dark mode and sound) are kept on the device with the
  profile.
- **Records** counts things about how you use the app: how many words you've written, your
  favourite and longest words, the languages you write in, what time of day you get things
  done, and totals such as days active and games played. These numbers are worked out on
  your device from what's already in your profile, are kept with it (encrypted, synced only
  to your own linked devices) and are never sent anywhere else. Counting is on by default.
- Records also counts **how much you use the app**: clicks and taps, keys pressed (on a
  computer), how often and how long it's open, and pages and windows opened. Only the
  number is kept, a total for each day: never which keys you pressed, what you typed or
  what you clicked. Like the rest, these counts stay in your profile, encrypted, sync only
  to your own linked devices and are never sent anywhere else. You can turn this counting
  off at any time (Settings on a computer, More in the phone's top bar): nothing new is
  counted, on any of your linked devices, until you turn it back on.
- **Secrets** are found by checking the same things, on your device; which ones you've
  found, and when, are kept in your profile the same way.

## Syncing between your devices

- You can link your phone and your computer to keep a profile the same on both. Syncing
  happens **directly between your devices over your local Wi-Fi**. It never goes through
  the internet or any server.
- To find each other, the devices send a short message on the local network. They then
  connect directly, and everything they exchange is encrypted with your profile's key.
- When you link a phone, it tells the computer its model name (for example "Pixel 8") so
  the computer can list it under linked phones. Nothing else about the phone is shared.
- You can unlink a device at any time from the computer.

## What the app doesn't do

- No personal information is collected, sold or shared with anyone.
- No advertising, analytics, crash reporting or third-party services are included.
- The app doesn't use your location, contacts, camera, microphone or files outside its own
  folder.
- The app doesn't connect to the internet. A licence key for the full version is checked
  on the device itself: nothing is sent anywhere to check it.

## Children

Number Go Up is a general-audience app and isn't aimed at children. It collects no
information from anyone, of any age.

## Deleting your data

- **On a computer:** choose **Delete** beside a profile on the login screen. Uninstalling the
  app leaves your profiles in its folder until you delete that folder yourself:
  `%APPDATA%\NumberGoUp` on Windows, `~/Library/Application Support/NumberGoUp` on macOS,
  and `~/.local/share/numbergoup` on Linux.
- **On Android:** uninstall the app. That removes all of its data from the phone.

## Changes

If this policy changes, the new version will be published here with a new effective date.

## Contact

Questions about this policy: open an issue at
<https://github.com/MrJimmmySmitts/number-go-up/issues>.
