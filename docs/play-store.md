# Publishing on the Google Play Store

> **On hold** (2026-12-04): the phone app is a free APK on GitHub Releases for now
> ([install-android.md](install-android.md)). This checklist is ready for later. When
> picking it up, also add the App Bundle build back to `.github/workflows/release.yml`
> (`python tools/build_android.py --release --aab`).

A checklist for putting Number Go Up on Google Play, with the answer to each of the Play
Console's forms. Everything here is done by hand in the
[Play Console](https://play.google.com/console); the repository holds the listing text and
graphics (`packaging/play/`) and builds the bundle.

## 1. Before you start

- **A public privacy policy URL.** The app's About links to the policy on AlloWorld's
  site, <https://alloworld.com.au/privacy/number-go-up/> (`PRIVACY_URL` in
  `numbergoup/domain/about.py`), built from `docs/privacy.md`. Use the same URL in the
  Console.
- **The upload key** you already sign release builds with (docs/install-android.md). Keep
  it backed up: it signs every update.
- **A developer account** (below). Allow two weeks or more for the testing rule.

## 2. The developer account

Sign up at the Play Console ($25, once). Choose the account type carefully:

| Type | Needs | Testing rule before going public |
| --- | --- | --- |
| **Personal** | Your ID | A closed test with **at least 12 testers opted in for 14 days in a row**, then an application for production access |
| **Organisation** | A D-U-N-S number for the business (free from Dun & Bradstreet; can take a few weeks), and a website | None |

The developer name shown on the listing is your choice either way: use "AlloWorld", the
registered business name. The account also needs a public contact email.

## 3. Create the app

**Home**, **Create app**:

| Field | Answer |
| --- | --- |
| App name | Number Go Up: Life RPG (`packaging/play/listing/en-US/title.txt`) |
| Default language | English (United States) |
| App or game | App |
| Free or paid | Free (can't be changed to paid later) |
| Declarations | Tick both (Developer Program Policies, US export laws) |

## 4. Set up your app (the Dashboard's tasks)

**Privacy policy:** the public URL from section 1.

**App access:** "All functionality in my app is available without any access
restrictions." (A profile's password is made by the user on the phone; there's no
account or server to log in to.)

**Ads:** No, my app does not contain ads.

**Content rating:** start the questionnaire with your email; category **All Other App
Types** (it's a productivity app, not a game store app). Answer **No** to everything:
violence, fear, sexuality, language, controlled substances, crude humour, gambling
(coin is earned by doing tasks, can't be bought or cashed out, and there's no betting),
users interacting or sharing content (sync is only between the user's own devices),
sharing location, and digital purchases. Expect a rating of Everyone / PEGI 3.

**Target audience and content:** ages **18 and over** only. "Could your store listing
unintentionally appeal to children?" No. (Choosing under-13 ages brings in the Families
policy, which this app isn't built for.)

**News app:** No.

**Data safety:**

| Question | Answer |
| --- | --- |
| Does your app collect or share any of the required user data types? | **No** |
| (Then the summary) | No data collected, no data shared |

That's accurate because nothing leaves the user's devices: no accounts, servers,
analytics or crash reporting. Sync goes directly between the user's own phone and
computer over their Wi-Fi, which Play's definitions don't count as collection. Keep it
true: any feature that sends data off the device means updating this form and
`docs/privacy.md` first.

**Government apps:** No. **Financial features:** My app doesn't provide any financial
features. **Health:** none of the listed health features (it's a general task tracker,
not a health or medical app). **Advertising ID:** No (the app doesn't use it).

## 5. The store listing

**Grow users**, **Store presence**, **Main store listing**:

| Field | From |
| --- | --- |
| App name | `packaging/play/listing/en-US/title.txt` (30 characters at most) |
| Short description | `packaging/play/listing/en-US/short_description.txt` (80 at most) |
| Full description | `packaging/play/listing/en-US/full_description.txt` (4,000 at most) |
| App icon | `packaging/icons/play-store-512.png` (512 × 512) |
| Feature graphic | `packaging/play/feature-graphic.png` (1024 × 500; `tools/make_store_art.py` makes it) |
| Phone screenshots | 2 to 8, taken on the phone (below) |

**Screenshots:** make a demo profile on the phone (not your own; screenshots are
public), complete a few tasks, then take screenshots of **Today**, the **Tavern**,
**Records** and the create-a-profile screen (power and volume-down together). Keep them
in `packaging/play/screenshots/`. Play wants them between 320 and 3840 pixels on each
side, no more than twice as tall as wide; a phone's own screenshots usually fit.

**Store settings:** category **Productivity**; tags such as Habit tracker, To-do list;
your contact email; no website needed.

Wording rules to keep: the title can't mention price or rankings ("free", "best", "#1"),
and the listing must say plainly what the phone lacks (it does).

## 6. The first upload

1. Build the bundle yourself in your admin
   PowerShell with the signing settings set (docs/install-android.md):

   ```powershell
   python tools/build_android.py --release --aab
   ```

2. Check it meets Play's 16 KB memory page rule (it reads every native library):

   ```powershell
   python tools/check_android_build.py mobile/build/aab/numbergoup.aab
   ```

3. **Test and release**, **Testing**, **Internal testing**, **Create new release**. The
   first time, accept **Play App Signing**: Google keeps the key the app is signed with
   for phones, and your key becomes the *upload* key. Upload the `.aab`, name the release
   after the version (`0.3.0`), add notes, and roll it out to yourself and a few people
   by email. Internal testing needs no review wait.

Version codes must go up with every upload. `tools/build_android.py` makes them from the
version (0.3.0 is 300), so bump the version for each new build.

## 7. Testing, then production

1. **Internal testing** (up to 100 people, no review): install from the opt-in link and
   check linking, syncing and giving a profile to a computer on real devices.
2. **Closed testing** (personal accounts): **Testing**, **Closed testing**, create a
   track, add testers (an email list or a Google Group) and promote the release to it.
   At least **12 testers must opt in and stay opted in for 14 days in a row**. Ask them
   to open the app now and then; Play asks about their feedback when you apply.
3. **Production:** **Dashboard**, **Apply for production** (personal accounts) and answer
   the questions about the test. Once approved, promote the release to **Production**.
   Start with a staged rollout (say 20 %) and widen it if nothing goes wrong. Reviews of
   new apps can take several days.

## 8. Each update

1. Bump the version (docs/distribution.md, section 4) and push the tag.
2. Take the `.aab` from the draft Release, run `tools/check_android_build.py` on it, and
   upload it to the internal track; then promote it through closed testing to
   production.
3. If a change touches what the app does with data, update `docs/privacy.md` and the
   Data safety form first.
