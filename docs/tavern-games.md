# The Tavern games: design

> **Superseded in part (2026-12-07)** by [town-square.md](town-square.md): the home page is
> the Town Square, the stats are legacy, the games take the character level and are the
> Side Quests, and the Taproom's takings and upgrades are legacy (their code went on
> 2026-12-10; what they earned and cost still counts in the coin). The games' own rules here
> still hold.

Status (2026-12-05): **the games have been redone.** The first set (the Garden, the Forge,
the Library, the Observatory, the Adventurers' board and the hearth fire) was scaffolding
and is gone. In its place are six well-known kinds of game, each done properly and fun in
its own right, one per stat. Phase 0 (the shared arcade core) and phases 1 to 6 (Snake,
Minesweeper, Brick Breaker, Pinball, the Garden Shed and the Storefront) are done; bringing
them together (linking them to the Taproom and the stats) is next (section 7).

Still standing from the first plan (decided 2026-12-03):

- **The combined Tavern plan.** Each stat has its own game, and the Tavern's slow idle core
  is the **Taproom**.
- **New stats:** Might, Vigour, Wits, Hearth, Spirit, Kinship. They replaced the D&D six,
  one to one. (The D&D names came back in schema 15: see section 2.)
- **Coin:** each finished task gives coin to spend in the Taproom. Playing is always free
  and unlimited.

**Not linked yet** (decided 2026-12-04): the games don't pay into the Taproom and the
stats don't change the games. That link, through resources and content added to the
games, waits until the stat system has been reworked. For now the games keep only scores.

## 1. Ground rules

These hold for every game, now and later.

1. **Play is the reward, not the work.** Games never give XP or stat progress. Only real
   tasks do. Otherwise the app would reward playing a game instead of doing the dishes.
2. **No punishment for missed days.** Idle progress fills up to a cap and waits. Nothing
   decays, dies, spoils or is taken away. (So the Garden Shed's plants never die: a
   neglected plant only stops growing. Decided 2026-12-04.)
3. **Short sessions.** A game takes a few minutes.
4. **Stats only go up the game's dials** (once linked). A higher stat will make a game
   richer. A low stat never locks anyone out of playing.
5. **Each game has a page.** The Taproom's page lists the games; Play opens one in place of
   the Tavern's panels, and Esc goes back. (Each may get a Tavern panel later.)
6. **No art yet.** Games are drawn with plain frames and placeholders until their
   mechanics are right; theming comes after.

## 2. The stats

| New | Covers | Was |
|---|---|---|
| **Might** | Exercise, movement, sport | Strength |
| **Vigour** | Sleep, food, water, medication, hygiene | Constitution |
| **Wits** | Work, study, reading, learning | Intelligence |
| **Hearth** | Chores, errands, admin, bills | Dexterity |
| **Spirit** | Rest, mindfulness, journaling, therapy, hobbies | Wisdom |
| **Kinship** | Friends, family, calls, kindness | Charisma |

**Moving over.** The database keeps storing the first names (`strength`, `dexterity` and
so on) as fixed keys: each old stat became exactly one new one, so saved tasks, logs, XP and
levels read the same with no rewriting, and an older phone still syncs with a newer computer.
Only the names, tags (MGT, VIG, WIT, HRT, SPR, KIN), descriptions and title-guessing changed.

Schema 8 re-tags the built-in tasks that fit a different stat better: admin and money
moved from Wisdom (now Spirit) to Hearth, crafts and hobbies from Dexterity (now Hearth) to
Spirit, sports from Dexterity to Might, and so on (`numbergoup/data/retag-v8.txt`). A task
is changed only if it still has the stats it was given, and past XP stays where it was
earned. Done in phase 1.

**The D&D names came back (schema 15, 2026-12-11).** The stats are Strength (STR),
Dexterity (DEX), Constitution (CON), Intelligence (INT), Wisdom (WIS) and Charisma (CHA),
in D&D's order. Each renamed stat went back to the name it had always been stored under,
so nothing was rewritten, except that Hearth had no D&D twin: its chores, cooking,
repairs, garden and pets stay on Dexterity, and its admin and money tasks (by their
category) moved to Intelligence. A task the user had put on another stat is left alone, and
past XP stays with the stat that earned it. `retag-v8.txt` keeps the tags of its time.

## 3. Coin

Each finished task gives coin: the task's rarity XP (before streak bonuses) divided by
ten, rounded up, so a Common task gives a little and a Legendary one a lot. The Taproom
also earns a slow trickle on its own (section 4).

**Sync-safe by construction.** The balance is never stored. It's worked out:

- coin earned = the sum over all logs (each log knows its task's rarity), plus Taproom
  takings collected;
- coin spent = the sum of a **ledger** of purchases, one row per purchase, each with a
  uid like any other synced row.

Logs and ledger rows merge by union in the existing sync, so two devices can never
disagree about the balance once synced. Undoing a task takes its coin back (the balance
can't go below zero for spending, but a later undo can leave it negative until the next
task).

## 4. The Taproom (the idle core)

The Taproom is the heart of the Tavern. It earns **takings** over real time, which pile up
to a cap (eight hours' worth) and are collected with a click. Takings are slow on purpose.

- **Games.** Its page lists the six games, each with its stat and best score; a game not
  built yet says "Coming soon".
- **Upgrades** are bought with coin alone (since 2026-12-04; the games' materials went with
  the old games):

  | Upgrade | Coin | Does |
  |---|---|---|
  | Oak barrels | 60 | +1 coin an hour |
  | Deep cellar | 120 | takings pile up for 4 more hours (12 in all) |
  | Brass taps | 180 | +2 coin an hour |
  | Iron lanterns | 300 | +3 coin an hour |

  They're `upgrade` entries in the Taproom's ledger, with the `price` paid. Entries for
  upgrades no longer sold are ignored, so what was paid for them is back, as for the rooms
  older versions sold. A collection records the cap (`hours`) it was made under.
- **Character level** sets the Tavern's tier: a roadside shack, then an inn, then a hall.

Like coin, the Taproom's state is derived, not stored: upgrades are ledger rows,
and takings are worked out from the time since the last collection (also a ledger row).

## 5. The games

| Game | Stat | Cabinet key | What it is |
|---|---|---|---|
| Snake | Hearth | `snake` | The classic: eat, grow, don't run into yourself. |
| Minesweeper | Wits | `mines` | The classic: first click is never a mine, clearing spreads, flags, chording, three difficulties. |
| Brick Breaker | Might | `bricks` | The classic: where the ball meets the paddle sets its angle, two walls, three balls. |
| Pinball | Spirit | `pinball` | One simple table of our own (inspired by the space pinball of the Minesweeper era, not a copy): flippers, plunger, bumpers, slingshots, nudging. |
| Garden Shed | Vigour | `shed` | Full screen: pot seeds, water, keep the soil's three nutrients up, manage weeds and bugs. |
| Storefront | Kinship | `store` | A simple shop: customers visit and need serving (inspired by the general loop of *Probably Stolen*). |

Snake, Minesweeper and Brick Breaker come first and are made just like the originals:
the mechanics perfected first, theming later.

Each game is now a repository of its own, and its design is there: what it is now in
`docs/design.md`, and how it began here, the sections that were in this file, in
`docs/origins.md` (moved on 2026-12-10).

| Game here | Now | Its design |
|---|---|---|
| Snake | [Expeditions](https://github.com/MrJimmmySmitts/expeditions) | [design](https://github.com/MrJimmmySmitts/expeditions/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/expeditions/blob/main/docs/origins.md) |
| Minesweeper | [Magical Locks](https://github.com/MrJimmmySmitts/magical-locks) | [design](https://github.com/MrJimmmySmitts/magical-locks/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/magical-locks/blob/main/docs/origins.md) |
| Brick Breaker | [The Forge](https://github.com/MrJimmmySmitts/the-forge) | [design](https://github.com/MrJimmmySmitts/the-forge/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/the-forge/blob/main/docs/origins.md) |
| Pinball | [Dungeon Delve](https://github.com/MrJimmmySmitts/dungeon-delve) | [design](https://github.com/MrJimmmySmitts/dungeon-delve/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/dungeon-delve/blob/main/docs/origins.md) |
| Garden Shed | [Greenhouse](https://github.com/MrJimmmySmitts/greenhouse) | [design](https://github.com/MrJimmmySmitts/greenhouse/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/greenhouse/blob/main/docs/origins.md) |
| Storefront | [Arcane Supplies](https://github.com/MrJimmmySmitts/arcane-supplies) | [design](https://github.com/MrJimmmySmitts/arcane-supplies/blob/main/docs/design.md), [origins](https://github.com/MrJimmmySmitts/arcane-supplies/blob/main/docs/origins.md) |
| (new) | [The Princess' Tower](https://github.com/MrJimmmySmitts/the-princess-tower) | [design](https://github.com/MrJimmmySmitts/the-princess-tower/blob/main/docs/design.md) |
| (new) | [The Fortune Teller](https://github.com/MrJimmmySmitts/the-fortune-teller) | [design](https://github.com/MrJimmmySmitts/the-fortune-teller/blob/main/docs/design.md) |

## 6. How it's built

- **Rules** live in `numbergoup/games/` at layer 1, with no toolkit: one module per game,
  each built on the **arcade core** (`games/arcade/`):
  - `core`: a game is an `ArcadeGame` that moves on in fixed steps (120 a second), only
    while it's being played. Its randomness comes from a seed, and every input is noted
    with the step it came on, so `replay` plays a game again exactly (for tests, and
    perhaps bug reports). A `Stepper` turns real time into steps, skipping ahead after a
    stall rather than racing.
  - `vector`: 2D vectors (`y` grows downwards, as on screen).
  - `collide`: a ball against walls (segments), boxes and round posts, for Brick Breaker
    and Pinball. A move goes in pieces no longer than half the ball's radius, so a fast
    ball can't pass through anything.
  - `flipper`: Pinball's moving flippers.
  - `scores`: each finished game is a `played` entry in the ledger (`arcade` game) with its
    cabinet, score, variant (such as a difficulty), length and whether it was won; best scores (or, for a timed
    game, best times) are worked out from those, so they sync.
  - `cabinets.Cabinet` names the six games, each with its stat.
- **Storage:** the `ledger` table (schema 9), synced like logs. Nothing is updated in place.
- **Service:** `book.arcade` notes finished games and reads best scores (and each
  variant's top 10, a `recordkit` board, for the records that pop up after a win or a
  place, and for Records, which lists each board's best through `shelf/records`);
  `book.taproom`
  handles coin, takings and upgrades.
- **Qt** (`ui_qt/arcade/`): a `GameView` runs a game in real time (about 60 frames a
  second), maps keys onto the game's controls (arrows or WASD, Enter, X), sends clicks in
  the game's units, pauses on Space and whenever it loses focus or is hidden, and starts again
  on Enter once a game is over. A `Sketch` draws frames, fills, circles, lines, text and
  labelled placeholder boxes in the theme's colours, scaled to fit. An `ArcadePage` holds
  the way back, a score bar (the game's counter, best score or
  time, time, any difficulties, Pause, New game) and the view. Each built
  game adds a `GameSpec` (how to make, draw and control it) to `shelf.SHELF`. A spec can
  also say when its note shows (`waiting`, such as a ball waiting to be served) and where
  (`banner_at`), and whether the game follows the mouse (`follows_mouse`).
- **Since 2026-12-08** (phase 5a of `docs/town-square.md`) the screens above, the desktop's
  and the phone's, are alloworld-kits' `arcadeshell`, and each game is one toolkit-free
  `GameSpec` in `numbergoup/shelf/` that both read (keys by name, the phone's touches and
  help beside them). The app supplies the host: `ui_qt/arcade/keeper` and
  `ui_mobile/views/game_view.PhoneKeeper` keep variants, records, finished games and prize
  boxes in the profile, and add the Prizes button. The rest of this section is how it was
  built.
- **Drawing** (`drawing/`, layer 6) is shared: each game's `draw` works through the
  `Sketch` interface, which Qt's sketch and the phone's canvas sketch both give.
- **Phone:** the Tavern tab has the Taproom's coin and takings, and the six games with
  their records; those built for the phone have Play (section 6a).

## 6a. The games on the phone

Decided 2026-12-05: every game gets a phone version before the games are linked to the
Taproom and the stats. The rules are shared unchanged (they have no toolkit), so a game
plays the same on both, and scores, best scores and the Garden Shed sync as they do now.

- **Upright.** The phone stays in portrait for every game. Snake, Minesweeper, Brick
  Breaker and Pinball fit as they are; Minesweeper's bigger fields are zoomed and moved
  round (see the changes after phase 12). The **Garden Shed** and the **Storefront** get portrait layouts of
  their own: the Shed's seven stands as a grid with the Supplies bench along the bottom;
  the Store's shelves two by two above the counter, the deal and the queue.
- **Shared drawing.** Each game's drawing moves from `ui_qt/arcade/` to a toolkit-free
  module that draws through a small `Sketch` interface (boxes, circles, lines, text,
  placeholders). Qt and Flet each give it a sketch, so a game is drawn by the same code on
  both. A layout that differs (the Shed's and the Store's) is a value the drawing and the
  game's clicks both read; the Store's rules take their layout instead of fixed boxes.
- **The phone's game screen** (`ui_mobile/arcade/`): a Flet canvas inside a gesture
  detector, a loop that steps the game with the same `Stepper` and redraws about 60 times
  a second (fewer if the phone can't keep up), the score bar's figures, Pause and New
  game, and a way back. It pauses when the app goes to the background.
- **Touch controls**, per game:
  - Snake: four arrow buttons under the board (turns queue as with keys); tap to start.
  - Minesweeper (Magical Locks): the first tap uncovers; after that, tap to flag (and
    again to unflag), press and hold to uncover, tap a number to clear round it; drag to
    move round the field, pinch to zoom. The desktop plays the same way since Magical
    Locks 0.3.1 (arcadeshell in alloworld-kits v0.5.2): a click flags, a click held for
    half a second uncovers, and a double click on a finished lock starts another.
    Since Magical Locks 0.3.3 (alloworld-kits v0.5.4) the phone draws the lock only when
    it changes (its spec's `look`), so a still lock costs nothing a frame and a drag
    only moves it until new stones come into view. Since Magical Locks 0.4.0
    (alloworld-kits v0.9.0) the map is a screen of its own behind a Map button (M on
    the desktop), not a corner of the play, which took two thirds of a big lock's
    frame on the phone; the desktop drags and zooms with the wheel, and repaints only
    when the lock changes. It has modes (Standard, five lives, a trap resetting what
    isn't solved; Zen; Hardcore, as before) and three bigger locks, up to the archive.
    Since Magical Locks 0.6.0 (alloworld-kits v0.11.0) there are twelve sizes, the
    trinket first, each opened by clearing the one before it a set number of times (ten
    of the smallest, down to one of the biggest, since 0.7.2); a
    guided tutorial on a fixed 8 by 8 lock comes first; a drag goes past the lock's edge
    until it's in the middle, with a gold rim where it ends (0.6.2 redraws it after a
    pinch); a lock that fits doesn't zoom; and a closed size has a lock by its name and
    says what opens it in the banner (0.6.3). Since Magical Locks 0.8.0 (arcadeshell 0.8)
    a lock zoomed out too far to touch is drawn plainly, its stones in runs of one
    colour as the map has them, with no numbers. Since 0.9.0 notes sit in the middle of
    the screen for a second and a half, a vault's zones have five lives in Standard,
    middle zones have runes, and there is a fourth charm, the dowsing rod; since 0.10.0
    the scrying stone finds one trap, and a trap a charm finds stays sealed for good.
    Since 0.13.0 (arcadeshell 0.9.3) Classic and The Vault are picked first and the
    difficulty from a list, all three in one row; every sector of a vault pays a charm,
    used from a row of buttons under the lock; and a paused game carries on at a tap.
    0.14.0 (arcadeshell 0.9.4) adds The Hourglass, a run against the clock; its runs are
    practice (`practice_text`), noted nowhere, until its numbers settle. The shards its
    sectors earn, and those poured into the crystals of its jewellery box, are ledger entries
    under `locks` (`shards`, `fill`: `service/glass.py`), so they sync, and add up.
    Since 0.15.0 (arcadeshell 0.9.7) each mode has a tutorial, a practice lock that
    explains each move and can't be lost; the app keeps the list of modes by the play,
    where the game alone has a menu of them.
    Since 0.16.0 (arcadeshell 0.9.8) the controls are Minesweeper's own: a click opens and a
    right-click seals, or on the phone a tap and a press and hold. The app keeps Hold to
    open, the way before, as a setting of each device (`shelf/locks_controls.py`). Every
    size is open from the start, The Vault is what it opens at once a lesson's done
    (`opens_next`), and a Compendium beside the title says what the words mean.
    (0.10.0 also gave the game its own title menu, which the app leaves out: it takes
    the game through `magicallocks.embed`.)
    And every phone game's loop keeps to 60 frames a second: a late wake-up is made up.
  - Brick Breaker: slide along a strip under the play area to move the paddle; tap to serve.
  - Pinball: touch and hold the left or right half of the screen for each flipper; a
    Launch button below the table pulls the plunger while held; a Nudge button.
  - Garden Shed: tap a supply, then tap pots; tap the supply again (or Put down) to put it
    down; with empty hands, tap a pot to look at it or harvest it.
  - Storefront: tap a shelf to sell, the deal's buttons to haggle or turn away, and Order.
- **The Tavern tab** lists the six games with their best scores, as the Taproom page does
  on the computer; Play opens one.
- **Frame rate** is the risk: Flet redraws a canvas by sending its shapes across, so the
  groundwork phase measures it on the user's phone with Snake before the moving games.
  The game screen shows the frames drawn a second, faintly, for that.
- **Built (phase 7):** `ui_mobile/arcade/` holds the phone's shelf (`PhoneSpec`: the
  shared rules and drawing plus touch controls and words), `PhonePlay` (a game's clock,
  pausing, swipes and taps, with no Flet so the desktop's tests play it) and the canvas
  sketch; `views/game_view.GameScreen` runs the loop (an async task on the page, about 60
  frames a second), shows the counter, best and time, Pause and New game, and notes a
  finished game through the companion. Play on the Tavern tab opens it, with a back arrow
  to the Tavern; it pauses when the app goes to the background. Snake is on the phone:
  swipe to set off and to turn (a long drag can make several turns).
- **Built (phase 8):** Minesweeper on the phone. A tap uncovers (or chords, on a number);
  a press and hold flags; the **Flag mode** switch makes taps flag instead (it stays on
  for the next game). The three difficulties are buttons over the field, the one last
  picked remembered on the phone (the same setting as the computer's). Expert, 30 by 16,
  is drawn turned on its side: a `Turned` sketch (`drawing/sketch.py`) swaps across and
  down, and taps are swapped back. A game against the clock shows its best time, as on
  the computer, and a pause hides the field.
- **Built (phase 9):** Brick Breaker on the phone. A finger sliding anywhere on the play
  area moves the paddle to sit under it (only how far across counts, so the finger needn't
  cover the paddle), as the mouse does on the computer; a tap serves (and moves the
  paddle there). A spec says `steers` for a game a finger steers this way.
- **Built (phase 10):** Pinball on the phone. Holding the left or right half of the table
  holds that flipper; each half is its own gesture detector over the canvas, so two
  fingers hold both flippers at once, and a finger that slides still holds (a pan's down,
  end and cancel press and let go). Under the table, **Launch** pulls the plunger while
  held and launches on letting go; **Nudge** nudges when tapped. A spec lists such
  buttons (`TouchButton`: a label, a control, held or tapped) and says `halves`.
- **Built (phase 11):** the Garden Shed on the phone. Its layout and drawing moved to
  `drawing/shed/` and became values: `WIDE` (the computer's arc, bench and words) and
  `TALL` (the stands only, two to a row, the last in the middle). The phone's screen
  (`views/shed_view.ShedScreen`, not a `PhoneSpec`: it has no game clock) says the
  picked-out stand and what's in hand in words above that wrap, scrolls the stands, and
  keeps the Supplies bench below as a grid of buttons. Tap a supply to pick it up (again
  to put it down), then tap pots to use it; with empty hands a tap looks, or harvests a
  ripe plant. It looks at the shed every second while it's up. The shelf lists it in
  `PHONE_PAGES`, and the companion gains `shed()` and `tend(act)`.
- **Built (phase 12):** the Storefront on the phone. The Store's layout became a value
  (`games/store_layout`: `StoreLayout`, its `Box`es and the status's places): `WIDE` is
  the computer's, as it was, and `TALL` stacks the shelves, their Order buttons, the
  counter, the deal (with big Haggle and Turn away buttons for a thumb), the queue and two
  status lines, leaving the door out. `Store(seed, layout)` reads taps from its layout and
  the drawing draws it. On the phone it's a `PhoneSpec` played by taps; all six games are
  now on the phone.
- **Changed after playing them (between phases 12 and 13):** the controls of Snake and
  Brick Breaker moved under the play area, so a finger doesn't cover the game. Snake has
  four arrow buttons, each pressed the moment a finger touches it (`pad`); swiping is
  gone. Brick Breaker has a strip to slide along (`slides`, in place of steering on the
  play area): how far along it the finger is, is how far across the paddle goes, its ends
  holding the paddle against the walls; a tap on it serves. In both, a tap on the play
  area once the game's over starts a new one and plays on (`restarts`), and New game is
  called Reset (`new_label`). A tap sets Snake off, on the phone and the computer.
- **Minesweeper's controls, after Infinite Minesweeper's (also between phases 12 and 13):**
  a tap flags a covered square, or takes its flag off; a press and hold uncovers it; a tap
  on a number clears round it once at least that many of its neighbours are flagged (on
  the computer too: "at least", not "exactly"). The field is zoomed and moved by a
  `Camera` (now `sketchkit.camera`, no Flet): drag to move it, pinch to zoom round
  the fingers. Zoom is pixels a square: from where the whole field fits up to 72, and
  taps only count from 36 up (below that, "Zoom in to play"). A game opens at the larger
  of fits-whole and tappable, in the middle, and can't be moved past its edges. While it
  doesn't all fit, a map of the whole field (`drawing/mines.overview`) sits in the top
  right corner, the part in view outlined. The Flag mode switch and turning Expert on its
  side (`Turned`) are gone.
- **How to play is behind a help button:** a question mark in a circle beside each game's
  buttons (and the Shed's Supplies) opens a pop-up with the controls, a line each, cleared
  by OK (`views/help.py`). A spec's `controls` became those lines.
- **Frame rate, measured and fixed (between phases 12 and 13):** on the phone, Snake ran
  slow and Minesweeper's Expert field under a frame a second. Each frame made every shape
  afresh, so Flet sent the whole picture every frame (about 200 KB for Expert, and 100 ms
  of the computer's time just to work out and pack the change; far more on a phone). Now
  the canvas sketch collects plain marks (now `sketchkit.flet.marks`) and leaves
  out what's out of sight; a `ShapeCache` (`shapes.py`) gives an unchanged mark last
  frame's shape again, so Flet sends only what changed, and nothing for a still frame.
  The screen updates only the canvases and figures that changed. A zoomed game is drawn
  on a canvas the game's size, moved (not redrawn) when it's dragged; the map and the
  note sit on a second canvas over it. The map draws a box for each run of same-coloured
  squares, and each square's count is worked out once. The frame loop sleeps only what's
  left of the frame. On the computer, a frame went from 110 ms to 3 ms for Expert (a
  drag, 25 ms to 4 ms) and from 11 ms to 2 ms for Snake.

## 7. Phases

The first plan's nine phases (the stats, coin and the Taproom, then a game a phase, then the
phone) are done; its games were then replaced. The redo:

0. **Shared groundwork** (done): the arcade core, collisions, scores in the ledger, the game
   page and view; the old games, their pages, services, words and upgrades' materials taken
   out, on the computer and the phone.
1. **Snake** (done): the classic rules, queued turns, speeding up; plain cells on a chequered
   board.
2. **Minesweeper** (done): the classic rules, three difficulties, chording, best times; a
   pause hides the field.
3. **Brick Breaker** (done): the classic rules, two walls, speeding up, the shrinking
   paddle; keys or the mouse; the first real use of the collisions.
4. **Pinball** (done): gravity, moving flippers, the plunger, bumpers, slingshots, targets
   and a multiplier, nudging and tilting, one simple table.
5. **Garden Shed** (done): the simulation in real time, the wireframe layout, potting,
   watering, feeding, treating pests, harvesting.
6. **Storefront** (done): a queue of customers with patience, stock and prices, serving,
   restocking, simple haggling.
7. **Phone groundwork and Snake** (done; the frame rate measured and fixed afterwards, see
   section 6a): shared drawing (the `Sketch` interface, Qt's moved
   onto it), the phone's game screen and loop, the Tavern tab's games, swipes; Snake on
   the phone, and the frame rate measured on the user's phone.
8. **Phone Minesweeper** (done): taps, long-press flags, the Flag button, the Expert field turned
   (the last two since replaced by zooming and moving the field).
9. **Phone Brick Breaker** (done): dragging the paddle, tapping to serve.
10. **Phone Pinball** (done): the flipper halves, Launch and Nudge.
11. **Phone Garden Shed** (done): its portrait layout and taps.
12. **Phone Storefront** (done): its portrait layout (the Store's layout made a value) and taps.
13. **Bringing it together**: link the games to the Taproom and the (reworked) stats, Tavern
   panels and theming.

## 8. Still to decide

- ~~The look~~: cards and icons, matching the rest of the app (decided 2026-12-03).
- ~~Where the Taproom lives~~: a Tavern panel that opens a full page (decided 2026-12-03).
- ~~Which stat owns which game~~: the table in section 5 (decided 2026-12-04).
- ~~Whether Garden Shed plants can die~~: no, they stop growing (decided 2026-12-04).
- How the games link to the Taproom and the stats: after the stats are reworked. Being
  worked out game by game, Snake first (its "next version" section, now in Expeditions' `docs/origins.md`).
- Exact numbers: coin per task, takings rate and cap, growth times. Not for a long while
  (2026-12-04): the games come first, and most are likely to change.
