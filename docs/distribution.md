# Distribution: free downloads on GitHub Releases

Plan, decided 2026-12-04. Number Go Up becomes a free product anyone can install:

- **Android:** a signed APK on each GitHub Release, installed by hand; the phone app
  works on its own. **The Play Store is on hold** (decided 2026-12-04; phase D5 is
  prepared for later).
- **Desktop:** a download and installer for **Windows and Linux**, attached to each
  tagged GitHub Release (like `v0.2.0`). No Python needed.
- **Price:** free everywhere. No payments, accounts, ads or tracking.

## 1. Decisions

| Question | Decision |
| --- | --- |
| Phone without a computer | **Works on its own.** The phone can create a profile; linking a computer is optional. |
| Desktop systems | Windows and Linux. **macOS left out of the releases 2026-12-22** (it was added on 2026-12-17): there's no Mac here to try it on, and GitHub's Macs are often too busy to build it. `tools/build_desktop.py` still makes the disk image on a Mac, and since 2026-12-23 a **test build** for Mac testers is made by hand, apart from the releases (docs/install-mac.md). The tests still run there every Monday. |
| iPhone | **Not released.** The proof build runs only by hand (docs/install-ios.md). |
| Where to download | GitHub Releases. **Unsigned at first**: Windows SmartScreen warns about an unknown publisher until signing is added (section 6). |
| Android | **A signed APK on GitHub Releases** for now. The Play Store (D5) is on hold for later: its listing, graphics and checklist are ready. |
| Price | Free. (If it goes on Play later: a free Play listing can't become paid; a paid edition would be a new listing.) |

## 2. Where things stand (0.2.0)

- **Android:** the app id is `com.alloworld.numbergoup` (`mobile/pyproject.toml`). Signed
  release APKs work (`tools/build_android.py --release`; docs/install-android.md).
- **Desktop:** runs from source only (`NumberGoUp.pyw` with Python and PySide6).
- **Cross-platform:** data folders (`storage/files.py`) and profile locking (`profiles.py`)
  already handle Windows, macOS and Linux.
- **Missing:** nothing for GitHub downloads; the Play Console steps (D5) are on hold. (D1 added the licence, icons, privacy
  policy and About; D2 lets the phone work on its own; D3 the desktop bundles and
  installers; D4 the automated builds; D5 the listing and checks.)

## 3. Phases

Each phase is its own release, built, tested and committed on its own.

### Phase D1: Groundwork (done)

- **Licence:** proprietary from 2026-12-09: an end-user licence (`LICENSE`), declared as
  `LicenseRef-Proprietary` in both `pyproject.toml` files. (MIT from 2026-12-04 until then;
  copies of those versions stay MIT.)
- **Icons:** one source image, made into every size: Windows `.ico`, Linux
  `.png`, the Android adaptive icon (foreground and background) and the Play Store's 512 px
  icon. `tools/make_icons.py` generates them so they never drift apart. The desktop
  windows and the Windows taskbar use it (`ui_qt/app_icon.py`).
- **Privacy policy:** a short page saying the app collects nothing, has no accounts or
  servers, keeps profiles encrypted on the device, and syncs only over the local Wi-Fi to
  computers you link: `docs/privacy.md`. Play requires a public URL: the site's copy,
  <https://alloworld.com.au/privacy/number-go-up/>.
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
- **Linux:** an AppImage (`packaging/linux/`: `AppRun` and the `.desktop` file), plus a
  `.tar.gz`.
- **Checked so far:** on Windows, the bundle (off screen and with a real window) and the
  installer: a silent install with both shortcuts, installing again over it, the installed
  copy's smoke test, and an uninstall that removes the program and shortcuts but leaves
  profiles. The Linux packaging first runs on D4's build machine.

### Phase D4: Automated builds (done)

- **Checks** (`.github/workflows/checks.yml`): a pull request runs one Linux job (lint,
  types, then every test under coverage); every Monday, and by hand, the tests also run
  on Windows and macOS, with the frame budgets and the known-CVE check. The tools'
  versions are pinned in `requirements/dev.txt`.
- **Releases** (`.github/workflows/release.yml`): pushing a version tag (`v*`) builds
  everything and makes a **draft** GitHub Release, with notes from the commits and a
  `SHA256SUMS.txt`. You check the draft and publish it.
  - First `tools/release_check.py` checks the tag matches the version in all three files,
    so a tag pushed before the bump stops before anything is built.
  - Desktop, with `tools/build_desktop.py` (each bundle smoke-tested): Windows (installer
    and zip) and Linux (AppImage and
    `.tar.gz`, built on Ubuntu 22.04 so it runs on newer systems too).
  - Android: a signed APK for 64-bit phones, checked for the 16 KB page rule. (The Play
    Store's App Bundle, `build_android.py --aab`, waits for D5.)
  - Maven sometimes refuses the Android build's downloads ("429 Too Many Requests"), so
    `.github/workflows/android-downloads.yml` keeps them on `main` for the releases to
    reuse, looking in twice a week, and `tools/retry_downloads.py` waits and builds again
    when a download fails all the same.
- **Trying the builds without a release:** Actions, **Release**, **Run workflow**. The
  files are kept as that run's artifacts.
- **The Mac test build** (`.github/workflows/mac.yml`): Actions, **Mac build**, **Run
  workflow** (docs/install-mac.md).
- **Signing secrets:** the Android signing key and its passwords go into the repository's
  Actions secrets, never into the repo (docs/install-android.md, "Building on GitHub").
  Without them the release has only the desktop downloads.
- **Cost:** free for a public repository. A private one uses the monthly free minutes
  (2,000); a release uses well under 100 of them.

### Phase D5: The Play Store (on hold; prepared for later)

On hold since 2026-12-04: the phone app is a free APK on GitHub Releases instead
([install-android.md](install-android.md)). What follows is ready for whenever it's
picked up.

The step-by-step checklist, with the answer to each Play Console form:
[play-store.md](play-store.md).

- **In the repository:**
  - The listing text in `packaging/play/listing/en-US/` (title, short and full
    description; a test keeps them within Play's limits and free of price claims).
  - The 1024×500 feature graphic, `packaging/play/feature-graphic.png`, drawn from the
    icon by `tools/make_store_art.py`. The 512 px icon was made in D1.
  - `tools/check_android_build.py` checks an APK or AAB against Android's 16 KB memory
    page rule (Play enforces it; newer phones need it); the release workflow runs it on
    the APK. (0.1.0's APK passes, and
    targets Android 16, SDK 36, as Play requires.)
- **Still to do, by hand:**
  - The developer account ($25 once). A **personal** account must run a closed test with
    at least 12 testers for 14 days before going public; an **organisation** account
    (needs a D-U-N-S number for the business) skips that.
  - Phone screenshots, from a demo profile.
  - The forms: content rating, Data safety (no data collected or shared), target
    audience (18+), ads (none), app access (no restrictions).
  - Rollout: internal testing, then the closed test, then production.

## 4. Releasing a version

1. Bump the version in `pyproject.toml`, `mobile/pyproject.toml` and
   `numbergoup/domain/about.py` (pre-1.0 until the final release; the Android build number
   comes from it; `tests/test_release.py` fails if they differ).
2. Commit and push, and wait for **Checks** to pass.
3. Tag it and push the tag: `git tag v0.3.0`, then `git push origin v0.3.0`.
4. Actions builds everything into a draft Release (about 30–45 minutes; the Android build
   downloads Flutter each time). Check the files, edit the notes, and publish it.

## 5. Costs

| Item | Cost | When |
| --- | --- | --- |
| Google Play Console | $25 once | Phase D5 |
| GitHub Releases and Actions | Free (public repo) or free minutes (private) | Phase D4 |
| Windows code signing | About $10 a month (Azure Trusted Signing) or $200–400 a year | Later, optional |

## 6. Later

- **Signing the desktop installers**, so Windows stops warning about an unknown
  publisher.
- **Updates:** the desktop app checks GitHub Releases for a newer version and offers the
  download (opt-in, since the app otherwise never goes online).
- The Microsoft Store and Flathub, if wanted.
- **The macOS app back in the releases**, signed and notarised (a Developer ID, from the
  Apple Developer Program), so macOS opens it without asking; and an Intel Mac build, if
  wanted.
- The iPhone app (Flet's iOS build, from the same phone code). A proof build first
  (2026-12-17): unsigned, built on GitHub's Macs by hand (`.github/workflows/ios.yml`),
  tried on the simulator and, through AltStore, on the user's own iPhone
  (docs/install-ios.md). TestFlight waits for the Apple Developer Program.
- The phone's missing parts (boards, notes, upgrades, active games).
