# Installing and building the desktop app

Number Go Up is free for Windows, macOS and Linux. Each release on
[GitHub Releases](https://github.com/MrJimmmySmitts/number-go-up/releases) has the
downloads. They don't need Python.

The installers aren't signed yet, so Windows warns about an unknown publisher and macOS
says it can't check the app the first time. That's expected; the steps below get past it.

## Installing

### Windows

1. Download `NumberGoUp-<version>-setup.exe` and run it.
2. If **Windows protected your PC** appears, choose **More info**, then **Run anyway**.
3. It installs for you only (no admin password) and adds Number Go Up to the Start menu. Tick
   the box for a desktop shortcut too, if you like.

Updating: run the newer installer; it replaces the old version. Uninstalling (Settings,
Apps) leaves your profiles alone: they're in `%APPDATA%\NumberGoUp`.

Rather not install? `NumberGoUp-<version>-windows-x64.zip` holds the same program: unzip it
anywhere and run `NumberGoUp.exe`.

### macOS

For Macs with Apple silicon (M1 and later), on macOS 12 or newer. The Mac app is new: it's
built and smoke-tested on GitHub's Macs, and not yet tried widely on real ones.

1. Download `NumberGoUp-<version>-macos-arm64.dmg` and open it.
2. Drag **Number Go Up** onto **Applications**.
3. Open it from Applications. The app isn't signed with an Apple Developer ID yet, so the
   first time macOS says it can't check it. Close that, open **System Settings**,
   **Privacy & Security**, scroll down to the message about Number Go Up and choose
   **Open Anyway**, then confirm. After that it opens normally.
4. On macOS 15 and later, the first sync asks whether Number Go Up may find devices on
   your local network: allow it, or the phone can't sync.

Updating: drag the newer version onto Applications and replace the old one. Profiles are
in `~/Library/Application Support/NumberGoUp`, which neither updating nor deleting the
app touches. Remember me keeps its key in your login Keychain; after an update, macOS may
ask once whether the new copy may use it (choose **Always Allow**).

### Linux

1. Download `NumberGoUp-<version>-linux-x86_64.AppImage`.
2. Make it runnable: `chmod +x NumberGoUp-*.AppImage` (or the file's Properties,
   Permissions), then run it. (Some systems need `libfuse2` for AppImages.)

Or unpack `NumberGoUp-<version>-linux-x86_64.tar.gz` and run `NumberGoUp/NumberGoUp`.
From the source, `task linux` builds it and installs it for you, with a launcher and an
entry in your apps menu (see the README's Desktop builds).
Profiles are in `~/.local/share/numbergoup` (or `$XDG_DATA_HOME/numbergoup`).

#### Troubleshooting: it closes by itself on Linux

Version 0.7.0 can crash ("Segmentation fault") on Linux desktops that use Wayland, which
most now do, Ubuntu's among them: it faded its windows in a way Wayland doesn't support.
Later versions don't. On 0.7.0, start it on X11 instead (through XWayland, which
Wayland desktops include):

```
QT_QPA_PLATFORM=xcb ./NumberGoUp-0.7.0-linux-x86_64.AppImage
```

Under Wayland, a window's contents fade in as it opens rather than the whole window
(Wayland doesn't let an app fade its window), and the mini window can't be pinned on
top; everything else is the same.

### Syncing with a phone

The computer and the phone find each other on your Wi-Fi. If your firewall asks whether
Number Go Up may use the network, allow it on private networks (it listens on TCP port
47474 and UDP port 47475, on your local network only).

## Building

`tools/build_desktop.py` builds for the system it runs on (PyInstaller can't build for
another system). It needs the app's packages plus PyInstaller:

```
python -m pip install -r requirements/build-desktop.txt
python tools/build_desktop.py
```

1. PyInstaller bundles the app into one folder (`packaging/numbergoup.spec`), in
   `dist/bundle`.
2. The bundle runs its own smoke test (`NumberGoUp --smoke-test`): it makes a throwaway
   profile, opens the main window off screen and closes it. A bundle that fails isn't
   packaged.
3. It makes the installer in `dist/`:
   - **Windows:** `NumberGoUp-<version>-setup.exe` with
     [Inno Setup 6](https://jrsoftware.org/isdl.php) (`winget install JRSoftware.InnoSetup`;
     the script is `packaging/windows/numbergoup.iss`), plus the zip.
   - **Linux:** the AppImage, with
     [appimagetool](https://github.com/AppImage/appimagetool/releases) on PATH (or the
     `APPIMAGETOOL` environment variable naming it), plus the `.tar.gz`. Build on an older
     distribution (such as the oldest Ubuntu LTS still supported) so it runs on newer ones.
   - **macOS:** `Number Go Up.app` (the spec's `BUNDLE` step, with
     `packaging/icons/numbergoup.icns`), then `NumberGoUp-<version>-macos-<arch>.dmg`
     with `hdiutil`, which every Mac has: the app beside a link to Applications. It's
     built for the Mac's own CPU type (GitHub's are Apple silicon). PyInstaller signs it
     ad hoc, which Apple silicon needs; a Developer ID signature and notarising come later.

`--bundle-only` stops after the smoke test, without the installer tools.

Any copy can run the smoke test: `NumberGoUp --smoke-test report.txt` writes what it did to
`report.txt` and exits with 0 when everything worked.
