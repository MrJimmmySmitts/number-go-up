# Installing and building the desktop app

Number Go Up is free for Windows, macOS and Linux. Each release on
[GitHub Releases](https://github.com/MrJimmmySmitts/number-go-up/releases) has the
downloads. They don't need Python.

The installers aren't signed yet, so Windows and macOS warn about an unknown publisher the
first time. That's expected; the steps below get past it.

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

1. Download `NumberGoUp-<version>-macos-<type>.dmg` (`arm64` for Apple Silicon, `x86_64` for
   Intel; `universal2` runs on both) and open it.
2. Drag **Number Go Up** onto **Applications**.
3. The first time, right-click (or Control-click) it in Applications and choose **Open**,
   then **Open** again. After that it opens normally. (On recent macOS: if there's no Open
   button, go to System Settings, Privacy & Security, and choose **Open Anyway**.)
4. When it asks to find devices on your local network, allow it if you'll sync a phone.

Profiles are in `~/Library/Application Support/NumberGoUp`.

### Linux

1. Download `NumberGoUp-<version>-linux-x86_64.AppImage`.
2. Make it runnable: `chmod +x NumberGoUp-*.AppImage` (or the file's Properties,
   Permissions), then run it. (Some systems need `libfuse2` for AppImages.)

Or unpack `NumberGoUp-<version>-linux-x86_64.tar.gz` and run `NumberGoUp/NumberGoUp`.
Profiles are in `~/.local/share/numbergoup` (or `$XDG_DATA_HOME/numbergoup`).

### Syncing with a phone

The computer and the phone find each other on your Wi-Fi. If your firewall asks whether
Number Go Up may use the network, allow it on private networks (it listens on TCP port
47474 and UDP port 47475, on your local network only).

## Building

`tools/build_desktop.py` builds for the system it runs on (PyInstaller can't build for
another system). It needs the app's packages plus PyInstaller:

```
python -m pip install cryptography PySide6-Essentials qrcode pyinstaller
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
   - **macOS:** the `.dmg`, with `hdiutil` (part of macOS). Set
     `NUMBERGOUP_TARGET_ARCH=universal2` for Intel and Apple Silicon in one app; that needs
     the universal2 Python from python.org.
   - **Linux:** the AppImage, with
     [appimagetool](https://github.com/AppImage/appimagetool/releases) on PATH (or the
     `APPIMAGETOOL` environment variable naming it), plus the `.tar.gz`. Build on an older
     distribution (such as the oldest Ubuntu LTS still supported) so it runs on newer ones.

`--bundle-only` stops after the smoke test, without the installer tools.

Any copy can run the smoke test: `NumberGoUp --smoke-test report.txt` writes what it did to
`report.txt` and exits with 0 when everything worked.
