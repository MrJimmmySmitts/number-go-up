# Installing Number Go Up on an Android phone

The phone app works on its own (create a profile on the phone), or with the desktop app: it
copies a profile from your computer once, or gives the computer one made on the phone, then
the two sync over Wi-Fi whenever both are open. Design notes are in
[mobile-and-sync.md](mobile-and-sync.md).

## 1. Install the app

### From GitHub Releases (the usual way)

1. On the phone, open the
   [latest release](https://github.com/MrJimmmySmitts/number-go-up/releases/latest) and
   download `NumberGoUp-<version>-android.apk`.
2. Open the download. Android asks once to allow installing apps from your browser (or
   Files): allow it, then **Install**. You can turn the permission off again afterwards.
3. If **Play Protect** warns about an unknown app, choose **More details**, then **Install
   anyway**. It does that for any app not from the Play Store; there's no need to send it
   for scanning.

It's for 64-bit phones (nearly every phone since 2017). **Updating:** download the newer
release's APK and install it over the old one; your profiles stay.

### A build of your own

You need the APK, `mobile/build/apk/numbergoup.apk` (see [Building](#3-building-the-apk)).

**With a USB cable (adb):**

1. On the phone, turn on **Developer options** (Settings, About phone, tap Build number
   7 times), then **USB debugging**.
2. Plug the phone in and allow the computer when the phone asks.
3. Run:

   ```powershell
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r mobile\build\apk\numbergoup.apk
   ```

**Without a cable:** copy the APK to the phone (a USB file transfer, or a cloud drive) and
open it there. Android asks once to allow installing apps from that source (Files or your
browser); allow it, install, then you can turn the permission off again.

**Updating:** install the newer APK the same way; your profiles stay. Android refuses an
update signed with a different key (a debug build over a release build, or the other way
round). Then uninstall the old app first, which deletes the phone's copy of its profiles.
The computer still has them, so just link the phone again.

## 2. Link the phone to your computer

1. On the computer, open Number Go Up with your profile and choose **Settings**, **Link a phone**.
2. The first time, Windows asks whether to let Number Go Up (or Python, `pythonw.exe` when
   started by double-clicking) through the firewall. Allow it on **private networks**.
   Without that the phone can't find or reach the computer. This only covers a Wi-Fi that
   Windows calls private: if yours is set to public (Settings, Network & internet, Wi-Fi,
   your network), either make it private there, if it's your home network, or allow public
   networks too.
3. On the phone, open Number Go Up, choose **Link to a computer** and type the code the
   computer shows. Each code works once, for 5 minutes.
4. Unlock the profile on the phone with the same password as on the computer.

If the phone says it can't find the computer:

- Check both are on the same Wi-Fi. Guest and some office networks keep devices apart;
  that can't be worked around yet.
- Open **Can't find the computer?** on the phone and type the address shown under the code
  on the computer (such as `192.168.1.20`).

## 3. Building the APK

From the project folder, with Android Studio installed (for the Android SDK) and Windows
Developer Mode on (Flutter needs symbolic links):

```powershell
python tools/build_android.py arm64-v8a
```

- `arm64-v8a` is for current phones; add `x86_64` for the emulator, or leave out the CPU
  types to build for all of them.
- This build is signed with Flutter's debug key: fine for your own phone, but each
  computer's debug key is different.
- The version shown on the phone is the project's (`pyproject.toml`), and the build number
  comes from it, so bump the version before handing out a new APK.
- On Windows, if the build stops with a `UnicodeEncodeError`, set `PYTHONUTF8=1` and
  `PYTHONIOENCODING=utf-8` first.

### A release build, signed with your own key

Sign anything you give to other people with one key of your own, kept forever. Every
update must be signed with the same key.

1. Make the key once (this asks for its passwords; choose your own and keep them safe).
   `keytool` comes with Android Studio, in its `jbr\bin` folder:

   ```powershell
   & "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v -keystore "$env:USERPROFILE\numbergoup-upload.jks" -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   ```

   Keep the `.jks` file outside the project (`.gitignore` refuses `*.jks` anyway) and back
   it up. Losing it means a later version can't install over this one.
2. In the PowerShell window you'll build from, say where the key is. The passwords are
   typed hidden, stay in this window only and aren't saved anywhere:

   ```powershell
   function Read-Secret($prompt) { [Net.NetworkCredential]::new("", (Read-Host $prompt -AsSecureString)).Password }
   $env:FLET_ANDROID_SIGNING_KEY_STORE = "$env:USERPROFILE\numbergoup-upload.jks"
   $env:FLET_ANDROID_SIGNING_KEY_ALIAS = "upload"
   $env:FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD = Read-Secret "Keystore password"
   $env:FLET_ANDROID_SIGNING_KEY_PASSWORD = Read-Secret "Key password"
   ```

3. Build:

   ```powershell
   python tools/build_android.py --release arm64-v8a
   ```

   It stops straight away if a setting is missing or the keystore isn't there.

   For the Play Store, add `--aab`: it builds an Android App Bundle in `mobile/build/aab`
   instead of an APK.

### Your own phone, without typing the password each time

With Developer Mode on, this runs in any PowerShell, administrator or not:

```powershell
task phone:password
task phone
```

`task phone:password` asks for the upload key's password once, checks that it opens
`numbergoup-upload.jks`, and saves it as `numbergoup-signing.secret` in your home folder,
encrypted with Windows' DPAPI: only your Windows account on this computer can read it.
`task phone` then builds the release APK for `arm64-v8a` and installs it over the app on
the plugged-in phone (`adb install -r`, so the phone's profiles stay). Add `-- -NoInstall`
to build only. Run `task phone:password` again if the password changes.

To try a change to the libraries on the phone before it's released, point the build at a
copy of alloworld-kits: `task phone KITS=../../AlloWorldKits/alloworld-kits` (or any
other copy, such as a worktree). The build copies the libraries from there instead of
the installed ones, and says so; nothing is installed, so the next `task phone` uses the
released ones again. The app's own code is the folder's you run it from.

Neither leaves anything running. `task build:android` and `task phone` build without
Gradle's and Kotlin's daemons, which would otherwise sit in the background for hours, and
`task phone` stops the adb server again if it started it. It also stops any of those
that its own run started and that are still going at the end.

### Building on GitHub

The release workflow (`.github/workflows/release.yml`) builds the signed APK for each
version tag. It needs your release key as four of the repository's Actions secrets. Use
the same key as the APKs you've already handed out, or they can't be updated in place.
Add them once on GitHub: the repository's **Settings**, **Secrets and variables**,
**Actions**, **New repository secret**.

| Secret | What it holds |
| --- | --- |
| `ANDROID_UPLOAD_KEYSTORE_BASE64` | The `.jks` file as text (below) |
| `ANDROID_UPLOAD_KEY_ALIAS` | `upload` (the alias you chose) |
| `ANDROID_UPLOAD_KEYSTORE_PASSWORD` | The keystore password |
| `ANDROID_UPLOAD_KEY_PASSWORD` | The key password |

To turn the key file into text, this copies it to the clipboard; paste it as the first
secret's value:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("$env:USERPROFILE\numbergoup-upload.jks")) | Set-Clipboard
```

GitHub keeps secrets encrypted and hides them in the build logs; only the Android job
sees them, and it deletes the key file when it's done. Without them the release still
happens, with only the desktop downloads.

### Or start on the phone

- With no profiles yet, the phone offers **Create a profile**: a name, a password, then a
  recovery key to save (the only way back in if the password is forgotten).
- To add that profile to a computer later: on the computer, open Number Go Up and choose
  **Add a profile from a phone** (under the list of profiles, or on the first-run page). On
  the phone, **⋮**, **Add to a computer**, and type the code it shows. The firewall question
  in step 2 above applies here too. Then unlock the profile on the computer with the
  phone's password; the two sync from then on.

## 4. Using it

- **Today:** press and hold a task until its ring fills to complete it, as on the
  desktop. Add a line to today's journal, or a quick task.
- **Syncing:** the phone syncs by itself when you open the app or come back to it, a few
  seconds after each change, and as you leave the app. It stays quiet unless something
  came in. **Sync** in the top bar syncs now and says how it went.
- **Sound** follows the profile's setting; the speaker button in the top bar turns it on
  or off.
- **Lock** closes the profile.
- **Unlinking:** on the computer, **Settings**, **Link a phone** lists the linked phones with an
  **Unlink** button. Each shows when it last synced and the start of its device id; if two
  share a name (the same phone paired twice), the one that synced last is marked *latest*.
  An unlinked phone is turned away (it says so when it syncs) and is listed under
  **Unlinked phones**: **Let it sync again** lets it back in, with the copy it has, so
  nothing done on it is lost.
