# Distribution: the Play Store and desktop installers

Plan, decided 2026-12-04. Number Go Up becomes a free product anyone can install:

- **Android:** on the Google Play Store, and the phone app works on its own.
- **Desktop:** a download and installer for **Windows, macOS and Linux**, attached to each
  tagged GitHub Release (like `v0.2.0`). No Python needed.
- **Price:** free everywhere. No payments, accounts, ads or tracking.

## 1. Decisions

| Question | Decision |
| --- | --- |
| Phone without a computer | **Works on its own.** The phone can create a profile; linking a computer is optional. |
| Desktop systems | Windows, macOS and Linux. |
| Where to download | GitHub Releases. **Unsigned at first**: Windows SmartScreen and macOS Gatekeeper warn about an unknown publisher until signing is added (section 6). |
| Price | Free. (A free Play listing can't later become paid; a paid edition would be a new listing.) |

## 2. Where things stand (0.2.0)

- **Android:** the app id is `com.alloworld.numbergoup` (`mobile/pyproject.toml`). Signed
  release APKs work (`tools/build_android.py --release`; docs/install-android.md).
- **Desktop:** runs from source only (`NumberGoUp.pyw` with Python and PySide6).
- **Cross-platform:** data folders (`storage/files.py`) and profile locking (`profiles.py`)
  already handle Windows, macOS and Linux.
- **Missing:** the Play listing. (D1 added the licence, icons, privacy policy and About;
  D2 lets the phone work on its own; D3 the desktop bundles and installers; D4 the
  automated builds.)

## 3. Phases

Each phase is its own release, built, tested and committed on its own.

### Phase D1: Groundwork (done)

- **Licence:** MIT (`LICENSE`, decided 2026-12-04), declared in both `pyproject.toml` files.
- **Icons:** one source image, made into every size: Windows `.ico`, macOS `.icns`, Linux
  `.png`, the Android adaptive icon (foreground and background) and the Play Store's 512 px
  icon. `tools/make_icons.py` generates them so they never drift apart. The desktop
  windows and the Windows taskbar use it (`ui_qt/app_icon.py`).
- **Privacy policy:** a short page saying the app collects nothing, has no accounts or
  servers, keeps profiles encrypted on the device, and syncs only over the local Wi-Fi to
  computers you link: `docs/privacy.md`. Play requires a public URL: the file's GitHub page
  works while the repository is public; otherwise GitHub Pages or another site.
- **A version shown in the app:** **About** (desktop Settings; the phone's info button)
  shows the version, maker, licence and the privacy promise. The version lives in
  `domain/about.py` (a bundled app can't read `pyproject.toml`); a test keeps it equal to
  both `pyproject.toml` files.

### Phase D2: The phone on its own (done)

- **Welcome screen:** **Create a profile** or **Link to a computer**. With profiles on the
  phone, the login screen also has **New profile** and **Link a profile**.
- **Creating** (`views/create_view.py`): name and password, then the recovery key to save,
  as on the desktop (`Companion.create`, over `ProfileStore.create`).
- **Adding a phone-made profile to a computer later:** in both directions the **computer
  shows the code and the phone types it**, so the phone never listens on the network.
  - The computer's login window (the profile list, or the first-run page) has **Add a
    profile from a phone**: it shows a one-time code and listens
    (`ui_qt/profile_taker.py` over `sync/receiver.py`, found by broadcast with
    `discovery.TakingResponder` and `find_taker`).
  - On the phone, **⋮**, **Add to a computer** (`views/give_view.py`, `Companion.give`):
    type the code. The phone connects in the handshake's new `give` mode and sends its
    `LinkBundle`, still sealed by the password. If the computer can't keep it (say it's
    already there), the phone is told why.
  - The bundle names the phone (`sender`). On the copy's first open the computer records
    the phone as a linked device that has everything (the `linked-from` marker), so it
    listens for it and the first sync moves nothing either way. The phone likewise records
    that the computer has it all.
  - Then the profile opens on the computer with the phone's password and syncs as usual.
- **What the phone lacks:** boards, notes, challenges and the active games stay on the
  computer. The Play listing says so plainly, and says the computer app is free.

### Phase D3: Desktop bundles and installers (done)

How to install and build: [install-desktop.md](install-desktop.md).

- **Bundling:** PyInstaller, one folder (starts faster than one file, and antivirus flags it
  less), from `packaging/numbergoup.spec`. It leaves out the phone's UI, Flet, Pillow, Qt's
  software OpenGL and its translations (about 84 MB on Windows). `tools/build_desktop.py`
  builds the bundle for the system it runs on, then packages it.
- **Smoke test:** every copy can check itself with `NumberGoUp --smoke-test [report]`
  (`numbergoup/smoke.py`): a throwaway profile is made, locked and unlocked, and the main
  window opens off screen and closes. The build script runs it on each bundle before
  packaging, so a missing package, Qt plugin or data file stops the build.
- **Windows:** an Inno Setup installer (`NumberGoUp-<version>-setup.exe`,
  `packaging/windows/numbergoup.iss`). It installs per user, with no admin rights, into
  `%LOCALAPPDATA%\Programs\Number Go Up`; adds a Start menu shortcut and an optional
  desktop one; replaces older versions (a fixed AppId); and its uninstaller leaves profiles
  alone (they're in `%APPDATA%`). Also a portable `.zip`.
- **macOS:** `Number Go Up.app` in a `.dmg` (with an Applications shortcut to drag onto).
  `NUMBERGOUP_TARGET_ARCH=universal2` builds for Intel and Apple Silicon in one. Unsigned,
  so the first open is right-click, then **Open**. Its Info.plist explains the local
  network use.
- **Linux:** an AppImage (`packaging/linux/`: `AppRun` and the `.desktop` file), plus a
  `.tar.gz`.
- **Checked so far:** on Windows, the bundle (off screen and with a real window) and the
  installer: a silent install with both shortcuts, installing again over it, the installed
  copy's smoke test, and an uninstall that removes the program and shortcuts but leaves
  profiles. The macOS and Linux packaging first run on D4's build machines.

### Phase D4: Automated builds (done)

- **Checks** (`.github/workflows/checks.yml`): on every push to `main` and every pull
  request, the tests run on Linux and Windows, and ruff and mypy run once. The tools'
  versions are pinned in `requirements/dev.txt`.
- **Releases** (`.github/workflows/release.yml`): pushing a version tag (`v*`) builds
  everything and makes a **draft** GitHub Release, with notes from the commits and a
  `SHA256SUMS.txt`. You check the draft and publish it.
  - First `tools/release_check.py` checks the tag matches the version in all three files,
    so a tag pushed before the bump stops before anything is built.
  - Desktop, with `tools/build_desktop.py` (each bundle smoke-tested): Windows (installer
    and zip), macOS Apple Silicon and Intel (a `.dmg` each), and Linux (AppImage and
    `.tar.gz`, built on Ubuntu 22.04 so it runs on newer systems too).
  - Android: the signed App Bundle for the Play Store (`build_android.py --aab`) and a
    signed APK for installing by hand.
- **Trying the builds without a release:** Actions, **Release**, **Run workflow**. The
  files are kept as that run's artifacts.
- **Signing secrets:** the Android upload key and its passwords go into the repository's
  Actions secrets, never into the repo (docs/install-android.md, "Building on GitHub").
  Without them the release has only the desktop downloads.
- **Cost:** free for a public repository. A private one uses the monthly free minutes, and
  macOS minutes count ten times, so a release uses roughly 100–200 of the 2,000.

### Phase D5: The Play Store

- **Account:** a Google Play Console developer account ($25 once). New personal accounts
  must run a **closed test with at least 12 testers for 14 days** before going public, so
  start this early.
- **Build:** an Android App Bundle (`flet build aab`), signed with the upload key you
  already have. Play App Signing holds the real app key.
- **Listing:** name, short and full description, the 512 px icon, a 1024×500 feature
  graphic, and phone screenshots (Today, Tavern, Records).
- **Forms:** content rating (no violence, no user-generated content); Data safety (no data
  collected or shared, data encrypted, can be deleted by uninstalling); target audience
  (adults; not aimed at children); the privacy policy URL.
- **Network permissions:** the app uses only the local Wi-Fi (UDP broadcast to find the
  computer). The listing and Data safety form say no internet services are used.
- **Rollout:** internal testing, then the closed test (12+ testers, 14 days), then
  production.

## 4. Releasing a version

1. Bump the version in `pyproject.toml`, `mobile/pyproject.toml` and
   `numbergoup/domain/about.py` (pre-1.0 until the final release; the Android build number
   comes from it; `tests/test_release.py` fails if they differ).
2. Commit and push, and wait for **Checks** to pass.
3. Tag it and push the tag: `git tag v0.3.0`, then `git push origin v0.3.0`.
4. Actions builds everything into a draft Release (about 30–60 minutes; the Android build
   downloads Flutter each time). Check the files, edit the notes, and publish it.
5. Upload the `.aab` to the Play Console's testing track, then promote it.

## 5. Costs

| Item | Cost | When |
| --- | --- | --- |
| Google Play Console | $25 once | Phase D5 |
| GitHub Releases and Actions | Free (public repo) or free minutes (private) | Phase D4 |
| Windows code signing | About $10 a month (Azure Trusted Signing) or $200–400 a year | Later, optional |
| Apple Developer Program (signing and notarising for macOS) | $99 a year | Later, optional |

## 6. Later

- **Signing the desktop installers**, so Windows and macOS stop warning about an unknown
  publisher.
- **Updates:** the desktop app checks GitHub Releases for a newer version and offers the
  download (opt-in, since the app otherwise never goes online).
- The Microsoft Store, the Mac App Store and Flathub, if wanted.
- The phone's missing parts (boards, notes, upgrades, active games).
