# The iPhone app (proof build)

Number Go Up's phone app (the same Flet app as Android's) builds for the iPhone, but only
as a proof for now: it isn't signed, because that needs the Apple Developer Program
(about AUD 149 a year), which is put off. So there's no App Store or TestFlight copy, and
no iPhone download on the releases.

## Building it

An iPhone app can only be built on a Mac with Xcode. GitHub's Macs build it: in the
repository's **Actions**, choose **iPhone proof build**, then **Run workflow**
(`.github/workflows/ios.yml`; it also runs on a pull request that changes the iPhone
build). It makes two things, kept as the run's artifacts:

- **ios-simulator**: the app built for Xcode's iPhone simulator, started there, with a
  screenshot after a minute (`ios-simulator.png`) and the app's log
  (`ios-simulator-log.txt`). The job fails if the app stopped within the minute.
- **ios-unsigned-ipa**: `NumberGoUp-<version>-ios-unsigned.ipa`, for a real iPhone.

On a Mac, `tools/build_ios.py simulator` or `tools/build_ios.py device` does the same
(with `requirements/build-android.txt` installed: the phone's packages, for both).

## Trying it on your own iPhone, from Windows

AltStore signs an app with your own Apple ID (a free one will do) and installs it. Apps
installed this way run for 7 days, then need refreshing (AltStore does it while the
computer is on the same Wi-Fi), and a free Apple ID can have at most 3 at a time.

1. On the Windows computer, install iTunes and iCloud from Apple's website (not the
   Microsoft Store versions), then AltServer from <https://altstore.io>.
2. Connect the iPhone with its cable, trust the computer, and use AltServer (in the
   tray) to install AltStore on the iPhone, signing in with your Apple ID.
3. On the iPhone: **Settings**, **General**, **VPN & Device Management**, trust your
   Apple ID. On iOS 16 and later, also turn on **Settings**, **Privacy & Security**,
   **Developer Mode**, and restart.
4. Copy the unsigned `.ipa` to the iPhone (Files, AirDrop or iCloud Drive), open
   AltStore, **My Apps**, **+**, and choose it.
5. The first time it syncs, the app asks to find devices on your local network: allow
   it.

## What the proof is checking

- That Python, `cryptography` (Flet's iOS build of it) and the libraries run on an
  iPhone at all, and the app starts.
- Syncing. Finding the computer by its Wi-Fi broadcast needs Apple's multicast
  networking permission, which Apple grants only to paid developer accounts, so on an
  iPhone the broadcast is expected to fail: link with the computer's QR code or address
  instead.
- Remember me: its key goes in the iPhone's Keychain (Flet's secure storage).
- Background syncing: an iPhone pauses apps sooner than Android, so syncing by itself
  happens only while the app is open.
