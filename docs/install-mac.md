# The Mac test build

There's no Mac download on the releases: there's no Mac here to try one on. GitHub's Macs
make a test build instead, for testers who have one.

## Making it

In the repository's **Actions**, choose **Mac build**, then **Run workflow**
(`.github/workflows/mac.yml`; a pull request that changes how the Mac app is built runs it
too). The run keeps two artifacts:

- **mac-dmg**: `NumberGoUp-<version>-macos-arm64.dmg`, to send to the tester.
- **mac-screenshot**: the screen after the app was opened from the disk image.

## Installing it

For Macs with Apple silicon (M1 and later; Apple menu, **About This Mac** says which), on
macOS 12 or newer.

1. Open the `.dmg` and drag **Number Go Up** onto **Applications**.
2. Open it from Applications. The app isn't signed with an Apple Developer ID, so the first
   time macOS says it can't check it. Close that, open **System Settings**,
   **Privacy & Security**, scroll down to the message about Number Go Up and choose
   **Open Anyway**, then confirm. After that it opens normally.
3. On macOS 15 and later, the first sync asks whether Number Go Up may find devices on
   your local network: allow it, or the phone can't sync.

Updating: drag the newer version onto Applications and replace the old one. Profiles are in
`~/Library/Application Support/NumberGoUp`, which neither updating nor deleting the app
touches. Remember me keeps its key in your login Keychain; after an update, macOS may ask
once whether the new copy may use it (choose **Always Allow**).
