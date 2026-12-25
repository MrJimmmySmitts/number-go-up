# Working on Number Go Up

For anyone, person or coding agent, changing this repository. README.md describes the
app and its layout in full; this file says how the work is done here. The tasks are in
`Taskfile.yml` ([taskfile.dev](https://taskfile.dev)): `task --list` shows them.

## The project

Number Go Up is an RPG-style task tracker, journal and note taker: a desktop app
(Qt, PySide6) and an Android companion (Flet) that sync over Wi-Fi. It is free and
offline-only: no accounts, servers or tracking (the privacy policy relies on that).

- `numbergoup/`: the app, in layers. A module imports only from lower layers, never
  from another's private names, with no cycles; `tests/test_architecture.py` enforces
  it. README's "Layout of the `numbergoup` package" has the table. Qt stays in
  `ui_qt/` and Flet in `ui_mobile/`; everything below them is toolkit-free.
- The libraries, in their own repository,
  [alloworld-kits](https://github.com/MrJimmmySmitts/alloworld-kits) (moved out of
  `libs/`), one installable package each, importing no app; pinned here by tag:
  - `arcadekit`: the game core (fixed steps, seeded randomness, replays), vectors,
    collisions, the flipper. No dependencies.
  - `sketchkit`: drawing in a game's own units (`Sketch`, `Fit`, `Palette`, `Camera`),
    with Qt and Flet back ends.
  - `sealbox`: encryption in an app's own `Format`, key files, recovery codes.
  - `arcadeshell`: a game's screens on the desktop (Qt) and the phone (Flet) from one
    `GameSpec`; the app supplies a `GameHost` (`ui_qt/arcade/keeper`, `ui_mobile/views/game_view`).
  - `recordkit`: a game's records, a top 10 for each of its boards.
  - `savekit`: a game's save file, read within a size, a damaged one put aside.
  - `hudkit`: a HUD's and a page's pieces (panels, buttons, words); menukit is built on it,
    which the app pins but doesn't import.
  - `defensekit`: a tower defence game's parts (roads, hordes in layers, waves, aims,
    upgrade paths, placing); The Princess' Tower's, which the app pins but doesn't import.
  - `cardkit`: a pack of cards (cards, numbered deals, piles, runs, fans); The Fortune
    Teller's, which the app pins but doesn't import.
- The games that are products of their own, each in its own repository, pinned here by
  tag: [the-forge](https://github.com/MrJimmmySmitts/the-forge) (`theforge`,
  Brick Breaker: `numbergoup/shelf/bricks` gives it the character's level, what's worn
  and the prize boxes), [greenhouse](https://github.com/MrJimmmySmitts/greenhouse)
  (`greenhouse`, once the Garden Shed: `numbergoup/service/shed` plays the ledger's
  `shed` entries through it, with the character's level as the gardener's; its panel
  and phone screen are the app's pages) and
  [magical-locks](https://github.com/MrJimmmySmitts/magical-locks) (`magicallocks`, once
  Minesweeper: `numbergoup/shelf/mines` gives it the profile's vaults and
  unlocks, and `shelf/locks_controls` the controls picked in Settings),
  [expeditions](https://github.com/MrJimmmySmitts/expeditions) (`expeditions`, once
  Snake: `numbergoup/shelf/snake` gives it the character's level, what's worn and the
  prize boxes), [dungeon-delve](https://github.com/MrJimmmySmitts/dungeon-delve)
  (`dungeondelve`, once Pinball: `numbergoup/shelf/pinball` gives it the character's
  level), [arcane-supplies](https://github.com/MrJimmmySmitts/arcane-supplies)
  (`arcanesupplies`, once the Storefront: `numbergoup/shelf/store` gives it the
  character's level, wide on the desktop and upright on the phone),
  [the-princess-tower](https://github.com/MrJimmmySmitts/the-princess-tower)
  (`princesstower`, new: `numbergoup/shelf/tower` gives it the character's level as the
  princess's, wide on the desktop and upright on the phone) and
  [the-fortune-teller](https://github.com/MrJimmmySmitts/the-fortune-teller)
  (`fortuneteller`, new, solitaire: `numbergoup/shelf/fortune` gives it the character's
  level, which opens card backs, and the back picked, wide and upright too).
  `task setup:forge`, `task setup:greenhouse`, `task setup:locks`,
  `task setup:expeditions`, `task setup:delve`, `task setup:supplies`,
  `task setup:tower` and `task setup:fortune` install them
  editable from beside this repository, to change both.
- `tests/`: the app's tests; `tests/integration/`: phone and computer together. The
  libraries' tests are in alloworld-kits.
- `tools/`: builds, previews, the benchmark, and `tools/audit/`.
- `mobile/`: the Android project. `mobile/src/numbergoup` and the libraries there are
  copies made by the build: never edit them.

## Commands

| When | Task |
| --- | --- |
| Once, and after the requirements change | `task setup` (it also turns on `.githooks/`: every commit is linted and type-checked first) |
| While working | `task fix`, `task test:unit`, `task test -- -k name` (tests run in parallel; `-n 0` runs them one at a time) |
| Before every commit | `task check` |
| Changing a library | In alloworld-kits beside this repository: `task setup:kits` here, change and `task check` there; `task phone KITS=../../AlloWorldKits/alloworld-kits` tries it on the phone before it's released; then release a tag there and move the kits pins here (the games ask for a version range, so they needn't be released too, unless a library's minor version moved) |
| Touching the phone's drawing or a game | `task audit:perf` (and `task profile -- <case>`) |
| Adding or upgrading a package | `task audit:cves` |
| Touching sync, encryption, files or anything run as a command | `task audit:bandit`, `task audit:bandit:notes` |
| An audit | `task audit` (writes `.audit/report.md`) |
| Trying the app safely | `task preview` (a throwaway data folder), `task shots` |
| Changing how a screen looks | `task audit:design`, and `task shots` to look |
| Builds | `task build:desktop`, `task build:android`; `task desktop` (Windows) or `task linux`, and `task phone`, build and install on this computer and the plugged-in phone |
| Releases | `task release:check -- v0.5.0` |

The tasks set `NUMBERGOUP_SILENT=1`. Set it yourself for anything else you run (a
script, a one-off test), so nothing plays sounds. Tests also run with
`QT_QPA_PLATFORM=offscreen`, so no windows open.

On Windows, `task build:android` needs Developer Mode or an administrator's PowerShell
(Flutter makes symlinks); the desktop build doesn't. `task phone` builds the signed APK
and installs it on the plugged-in phone, with the signing password saved once by
`task phone:password` (DPAPI-encrypted in the home folder, never in the repository). Use full paths in the 32-bit PowerShell.

## Code standards

- **One module per concern** (maximum modularisation), with narrow interfaces, so a
  change touches as little as possible. Split a module before it passes about 400
  lines or a class before 25 methods; `task audit:structure` lists those over.
- **Layers.** Put new code in the lowest layer that can hold it. A new top-level module
  goes into `LAYERS` in `tests/test_architecture.py`. A UI component takes a host
  interface from `ui_qt/host.py` listing exactly what it uses, never the main window.
- **Libraries and products stand alone.** Code general enough for another project goes in
  alloworld-kits, with no import from `numbergoup` and its dependencies declared in its
  own `pyproject.toml`; a feature that can be a product (a game) gets a repository of its
  own, which the app imports.
  Pins move to a new tag in `requirements/libs.txt` and `pyproject.toml` together. Keep the app's sealed `Format` values (`numbergoup/sealing.py`)
  exactly as they are: existing profiles depend on them.
- **Style.** PEP 8 at 99 columns, Google-style docstrings (ruff enforces both). Every
  public module, class and function has a docstring saying what it is for and, where
  it isn't obvious, why. A docstring reference (`:class:`, `:meth:`, ...) must name
  something real (`task audit:refs`).
- **Suppressions say why**: `# noqa: S608 - names from SYNCED_TABLES, not from input`
  (`task lint` refuses a bare `# noqa`). A `# type: ignore` names its code
  (`[assignment]`), and says why if that isn't obvious.
- **No dead code.** Delete what nothing uses. If vulture is wrong (Qt calling an
  override, Flet reading an attribute), check it by hand, then `task audit:dead:allow`.
  Vulture counts a name the tests use as used: `task audit:tests-only` lists the app's
  code only the tests reach. A test hook may stay; a feature kept alive by its tests goes.
- **Typed.** mypy checks everything, tests included: no untyped functions.
- **Dependencies are pinned** in `requirements/` (dev tools exactly, with `==`), and
  every import is declared (`task audit:deps`). The phone's packages are the `phone`
  extra.
- **Performance is a feature.** Each phone frame has a time and size budget in
  `tools/bench_frames.py`. Flet sends only what changed, so reuse shapes
  (`ShapeCache`), draw only what is in view, and update single controls, not the
  page.

## Design standards

The UI follows Material Design 3's rules in the app's own colours and fonts:
[docs/design.md](docs/design.md) has them, and `numbergoup/design.py` the tokens.

- **Tokens, not numbers.** Sizes come from the spacing grid (4 px), the type scale and
  the corner sizes; colours from `design.roles(palette)`, never a hex in a screen.
- **Readable.** Text meets WCAG AA in every theme and is never under 11 px; `faint` is
  for outlines and disabled things, never text to read. `tests/test_design.py` checks
  every text colour on every surface it is written on.
- **Pressable things look it.** An action is a real control, with its fill or outline;
  words alone only for a reason of their own (a dialog's Cancel, a link to a page).
- **Adaptive.** A layout is chosen by the width it has (`design.window_size`); grids
  fill their rows evenly and content sizes to itself instead of stretching.
- **Motion can be turned down.** Durations come from the motion tokens, and every
  animation asks `motion.duration` and `motion.moves` at the Animations level (Full,
  Reduced, Off) before it runs, so Reduced moves nothing and Off shows the end at once.
- **Checked.** `task audit:design`, in `task check` and CI, fails on anything off the
  system: a size, corner, margin or gap not from the tokens, or `faint` as text.

## Security standards

The app keeps people's private data, encrypted, and talks to other devices over the
local network, so security is checked like everything else, at every commit.

- **No known vulnerabilities.** Every pinned package is checked against the
  vulnerability databases (pip-audit): by `task audit:cves` whenever a package is added
  or upgraded, and by CI every Monday, as new ones come out for old packages. A finding is fixed by upgrading the pin to the fixed
  version, at once. If there is no fix yet, say so and decide with the user.
- **No unsafe code patterns.** Ruff's `S` rules (bandit's checks) run with every
  lint, and bandit itself runs in `task check` and CI. Anything of medium risk or
  more fails. An exception needs a reason on its line, for both tools:
  `# noqa: S608 - table names from ROW_FIELDS, never input  # nosec B608`.
  `task lint` refuses a bare `# noqa` or `# nosec`.
- **SQL**: values are always parameters (`?`). A table or column name may come only
  from constants in the code (`SYNCED_TABLES`, `ROW_FIELDS`), never from data,
  including data from another device.
- **Data from outside is hostile until checked**: sync messages, key files, profile
  folders, typed codes and addresses. Check its shape and size where it is read
  (`Change.from_dict`, `Hello.from_dict`), and refuse anything else with a reason.
- **Encryption** goes through `sealbox` only: no other crypto, no keys or passwords
  in logs, files or messages, and `secrets`, not `random`, for anything secret
  (`random` is fine for games).
- **Offline only**: no accounts, servers, tracking or outside network calls. The
  privacy policy relies on it.
- **Secrets stay out of the repository**: signing keys, keystores and passwords
  (`.gitignore` covers `*.jks`, `*.keystore` and `*.pem`). CI gives them only to the
  Android release job. The licence signing key and the key lists stay in the seller's
  home folder (`tools/licence_keys.py` refuses to write them here); only its public
  half, `numbergoup/data/licence-public.key`, is committed.

## Testing standards

Every change comes with tests at the level where it can break.

| Level | Where | What it proves |
| --- | --- | --- |
| Unit | `tests/test_*.py` (the libraries' in alloworld-kits) | One module's rules, with no I/O beyond a temporary folder |
| Component | `tests/test_qt_*.py`, `tests/test_phone_*.py` | A screen or service with its real collaborators; Qt offscreen, Flet with `phone_fakes` |
| Integration | `tests/integration/` | Separate parts working together over real sockets and threads: pairing, syncing, giving a profile, a phone game reaching the computer |
| Contract | `tests/fixtures/` | What older versions made still opens: data sealed by the old code (`vault_v1.json`), the old apps' databases (Daybook, NumberGoUp v1), and every old schema ending like a new profile's (`tests/test_schema_upgrade.py`) |
| System | `task smoke`, the release build | An installed bundle makes a profile and opens its window |
| Security | `tests/test_sync_protocol.py`, `tests/test_sync_merge.py` (and sealbox's own, in alloworld-kits) | Hostile input is refused or stays harmless: wrong keys and passwords, damaged key files, reflected and oversized messages, used codes, SQL in synced text |
| Performance | `task audit:perf` | Frame time and bytes sent stay within budget |

The rules:

- Test behaviour through the public interface, not private names.
- A test needs no network beyond localhost and no real profiles. Use temporary
  folders, `ScryptCost(n=2**10)` for keys, and injected clocks (`clock=`, `now=`) so
  dates are fixed.
- A bug fix starts with a test that fails without it.
- Code that reads data from outside gets a test that feeds it something hostile
  (wrong, damaged, oversized, or carrying SQL) and checks it is refused or harmless.
- An integration test drives both ends for real: the desktop's server and responder
  on `127.0.0.1`, the phone's `Companion`, and no mocks between them.
- A change to a sealed format, the schema or the sync messages needs a fixture from
  the old version that must keep opening.
- Tests run in parallel (pytest-xdist), so each stands alone: its own temporary
  folder, port 0 for sockets, nothing shared between tests but read-only data.
- Keep setup cheap: a batch of changes goes in one `Database.transaction()` (they
  nest), which commits and saves once.
- Coverage (`task cov`, with branches) must not fall below the minimum in
  `pyproject.toml` (CI's pull-request check fails under it). The libraries are covered by
  their own tests.
- Coverage shows a line ran, not that a test would notice it change. A rule existing
  profiles depend on (the level curve, titles, coin, what syncs and in what order) is
  pinned by its values, never checked against itself: a test that calls the code to
  work out what the code should return proves nothing.

## The workflow

1. **Plan.** Read the code you'll change and its tests. For anything bigger than a fix,
   say the plan first. Decisions the user hasn't made are theirs to make: ask, even on
   small changes.
2. **Reproduce first.** For a bug report, recreate what the user saw (their day, the
   shape of their data, the screen they used) with a quick script or a failing test
   before changing code. A fix reasoned out without it is a guess.
3. **Change** in small steps, with their tests, keeping the layers. While working, run
   only the tests that matter (`task test -- -k name`, or one file).
4. **Check** once, at the end: `task fix`, then `task check`. Nothing is done until it
   passes. Say so plainly when something fails or was skipped. Run an audit only where
   the change is in its area (`audit:design` for how a screen looks, `audit:perf` for
   the phone's drawing), not by habit.
5. **Hand it over to try.** Once `task check` passes, say what the user can try, how,
   and what to look at (the screen, the steps, what should now be different), using
   README's "Trying a change yourself". Something they can see or use (a screen, a
   feature, a fix, the phone) waits for their word before the commit; tooling, docs and
   other changes with nothing to see go straight on. Never point them at a game
   repository's preview window: they try the app as they'd use it.
6. **Docs.** Update README (layout table, features) and `docs/` with the change.
7. **Commit.** One sensible commit per piece of work: a short summary line, then what
   changed and why. Write the message to a file and use `git commit -F <file>`: on
   Windows, never pass it through a PowerShell here-string or a pipe. Asking for a
   commit includes pushing it. `main` is protected (a ruleset): work goes on a branch
   and reaches `main` by a pull request once CI's one check, "Checks (Linux)" (lint,
   then every test under coverage), passes; `main` can't be force-pushed or deleted.
   CI is kept lean on purpose: a draft or docs-only PR runs nothing, a merge doesn't
   run it again, and Windows, macOS, the frame budgets and the CVE check run every
   Monday or by hand (Actions, Checks, Run workflow), so `task check` locally is the
   real gate. Run the full set by hand before a release.
8. **Versions** have three parts, [Full Release].[Major Update].[Minor Update]
   (`0.12.3`), and never a fourth. Full Release stays 0 until the app is finished:
   1.0.0 is the final version. A feature release bumps the Major Update and resets the
   Minor (`0.12.3` to `0.13.0`); fixes, tuning and small changes bump the Minor Update
   (`0.12.3` to `0.12.4`). Each part goes up to 99. To release, bump `pyproject.toml`, `mobile/pyproject.toml` and
   `numbergoup/domain/about.py`, run `task release:check -- vX.Y.0`, commit, and merge it
   by a pull request; push the tag (on `main`) only when asked. The workflow makes a draft release to check and
   publish.

## Guides

When asked for a guide of any kind (a how-to, roadmap, plan, checklist, or a game or
build guide, even one unrelated to this app), ask first whether it should be made as an
HTML page with a Quest Board quest file (the `guide-quest` skill: the steps embedded as
a quest block, and a matching `.quest.md` beside it, ready to import). Only answer in
chat if the user says no.

## The audit

`task audit` runs every check in `tools/audit/run.py` and writes `.audit/report.md`
(not committed): a summary table, then each check's full output.

| Check | Kind | Looks at |
| --- | --- | --- |
| policy | gate | ruff, formatting, suppression reasons |
| types | gate | mypy |
| refs | gate | docstring references name real things |
| dead | gate | vulture, with its checked allow-list |
| complexity | gate | no function rated D or worse (radon) |
| deps | gate | imports match declared packages, app and each library (deptry) |
| security | gate | no known CVEs in the pinned packages (pip-audit; online), no unsafe code pattern of medium risk or more (bandit) |
| perf | gate | phone frame budgets |
| design | gate | text sizes, corners, margins and gaps off the design system, `faint` as text, desktop and phone |
| coverage | gate | the tests pass and cover enough |
| structure | advisory | long modules, big classes, C-rated functions |
| tests-only | advisory | app functions, methods and classes only the tests use: test hooks, or bloat |
| security-notes | advisory | bandit's low-risk notes: asserts, `random` in games, commands in the tools |

For an audit by request, run `task audit`, then report by area:

- policy compliance
- modularisation and layers
- test coverage, at each test level
- redundant, legacy or hallucinated code
- performance
- dependencies
- security: known CVEs, unsafe patterns, and how hostile input is tested

For each finding give the file and line, why it matters, and the fix. Fix the gates
first. Advisory findings need a judgement: split a module only where the split has a
clear concern. Re-run the audit after fixing, and say what is still open.
