# The Tavern games: design

Status: phases 1 (the new stats), 2 (coin and the Taproom), 3 (the Garden), 4 (the
Forge, with the Taproom's first upgrades), 5 (the Library, with upgrades that need
blueprints), 6 (the Observatory, whose constellations bless the takings), 7 (the
Adventurers' board, whose trophies buy upgrades) and 8 (the hearth fire, whose warmth buys
upgrades) done. Decided on 2026-12-03:

- **The combined Tavern plan.** The Tavern is yours to run. Each stat runs one part of it,
  with its own game and its own meaning for levelling up, and they all feed one slow idle
  core: the **Taproom**.
- **New stats:** Might, Vigour, Wits, Hearth, Spirit, Kinship. They replace the D&D six,
  one to one.
- **Economy:** stat levels unlock content and speed things up; each finished task also
  gives **coin** to spend in the Tavern. Playing is always free and unlimited.
- **First game:** the Garden, built together with the Taproom core.

> **These games are scaffolding.** For now the aim is the structure: one game per stat,
> each feeding the Taproom through the ledger, each with its own page. Almost every game
> here is likely to change, or be replaced, once the whole set is in place and played
> (noted 2026-12-04). Tuning the numbers is a long way off: until then they're only
> placeholders that keep each game working.

## 1. Ground rules

These hold for every game, now and later.

1. **Play is the reward, not the work.** Games never give XP or stat progress. Only real
   tasks do. Otherwise the app would reward playing a game instead of doing the dishes.
2. **No punishment for missed days.** Idle progress fills up to a cap and waits. Nothing
   decays, dies, spoils or is taken away.
3. **Short sessions.** An active round takes 1 to 5 minutes. Every game also has an idle
   side that needs nothing at all.
4. **Stats only go up the game's dials.** A higher stat makes a game richer or faster. A low
   stat never locks anyone out of playing; it only limits how far they can go.
5. **Each game is a Tavern panel.** Its compact form shows the idle state ("3 herbs
   ready"). Clicking it opens the game full-screen, and Esc goes back.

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
to a cap (eight hours' worth) and are collected with a click. Takings are slow on purpose:
the real speed-ups come from the stats and the other games.

- **Rooms** are open from the start (decided 2026-12-04: no building cost; all games open
  at the beginning). Each is the home of a game: the Garden, the Forge, the Library, the
  Observatory, the Adventurers' board and the Hearth. Older versions sold rooms for coin; those `buy`
  rows are ignored now, so the coin paid for them is back. Rooms no longer raise the
  takings: upgrades, the kitchen and the Observatory's blessings do.
- **Upgrades** are bought with coin plus materials from the games. The first four (phase 4)
  cost coin and the Forge's fittings; the next three (phase 5) also need the Library's
  blueprints, the next three (phase 7) the Adventurers' board's trophies, and the last three
  (phase 8) the hearth fire's warmth:

  | Upgrade | Coin | Fittings | Blueprints | Trophies | Warmth | Does |
  |---|---|---|---|---|---|---|
  | Oak barrels | 60 | 4 | | | | +1 coin an hour |
  | Deep cellar | 120 | 8 | | | | takings pile up for 4 more hours (12 in all) |
  | Brass taps | 180 | 12 | | | | +2 coin an hour |
  | Iron lanterns | 300 | 24 | | | | +3 coin an hour |
  | Painted sign | 150 | 6 | 3 | | | +2 coin an hour |
  | Fireside snug | 240 | 10 | 6 | | | takings pile up for 4 more hours |
  | Brewhouse | 450 | 30 | 12 | | | +5 coin an hour |
  | Trophy wall | 200 | 8 | | 4 | | +3 coin an hour |
  | Guest rooms | 320 | 12 | 4 | 8 | | takings pile up for 4 more hours |
  | Minstrel's corner | 500 | 20 | 8 | 15 | | +6 coin an hour |
  | Warm rugs | 120 | 4 | | | 12 | +2 coin an hour |
  | Great hearth | 260 | 10 | 4 | | 30 | takings pile up for 4 more hours |
  | Inglenook | 420 | 16 | 6 | 6 | 60 | +5 coin an hour |

  They're `upgrade` entries in the Taproom's ledger, with what was paid (an older device's
  rows have no `blueprints`, `trophies` or `warmth`, which counts as none); a collection records the cap (`hours`)
  it was made under.
- **Hearth level** used to set how many rooms the Tavern had space for. With every room
  open, Hearth has its own game instead: the hearth fire (section 5, phase 8).
- **Character level** sets the Tavern's tier: a roadside shack, then an inn, then a hall,
  following the existing titles (Novice to Legend).

Like coin, the Taproom's state is derived, not stored: upgrades are ledger rows,
and takings are worked out from the time since the last collection (also a ledger row).

## 5. The games

Each stat runs one game. The numbers here are placeholders, not tuning (see the note at
the top): they only keep each game working while the structure takes shape.

### Garden (Vigour) - built (phase 3)
Pure idle. Plant seeds in plots; they grow in real time and wait, ready, until harvested.
Entered through the Taproom (the Garden card's Enter, or the line on the Taproom panel),
not a panel of its own, so the Tavern's grid stays tidy as games arrive.
- **Vigour level:** more plots (2, plus one every two levels, up to 12), growth 3% faster
  per level (up to twice as fast), and rarer seeds.

  | Seed | Vigour | Grows in | Kitchen boost |
  |---|---|---|---|
  | Mint | 1 | 3h | takings +10% for 12h |
  | Lavender | 5 | 8h | takings +25% for 24h |
  | Moonpetal | 10 | 24h | takings +50% for 48h |

- **Harvests** stock the Taproom's kitchen: boosts add up, to at most double the takings.
  Potions for the other games can come with those games.
- **Stored as:** ledger entries, `plant` (plot, seed) and `harvest` (plot). Growth is
  worked out from the time and the current Vigour level, so there's nothing to tick while
  the app is closed, and levelling Vigour speeds up what's already growing.

### Forge (Might) - built (phase 4)
Active. A timing game: a marker sweeps along the anvil; strike (Space or a click) while it's
in the glowing band. Entered through the Taproom (the Forge card's Enter).
- **A piece** takes five strikes. A strike in the band scores 1, in its bright centre (a
  third of the band) 2, and the band moves after each strike. The total makes the piece:
  3 or more Rough, 6 Fine, 9 Masterwork; under 3 it's spoiled and nothing is kept.
- **Fittings** per piece: the metal's worth times the quality (Rough 1, Fine 2,
  Masterwork 3).

  | Metal | Might | Marker | Worth |
  |---|---|---|---|
  | Iron | 1 | 0.6 sweeps a second | 1 |
  | Steel | 5 | 0.85 | 2 |
  | Mithril | 10 | 1.1 | 4 |

- **A daily limit, not a playing limit** (decided 2026-12-03): play as much as you like,
  but only 3 pieces a day are kept, plus one every 3 Might levels (up to 10). Rounds after
  that are practice. The day is local time.
- **Might level:** a wider band (12% of the anvil, +1% a level, up to 30%), more pieces a
  day and the harder metals.
- Fittings pay for Taproom upgrades (section 4); gear for adventurers can come with the
  Adventurers' board.
- **Stored as:** ledger entries, `forge` (metal, quality), one per piece kept. The round
  itself is played in the UI and isn't stored.

### Library (Wits) - built (phase 5)
Active. Sliding-block puzzles (decided 2026-12-04: sliding blocks first; logic grids and
word ladders can come later). Entered through the Taproom (the Library card's Enter).
- **A puzzle** is a square of numbered blocks with one gap; slide them into order with the
  gap last. Clicking a block in line with the gap slides the whole run between them as one
  move; the arrow keys slide the block next to the gap. Boards are mixed by random legal
  moves from the solved board (never undoing the last one), so every puzzle can be solved,
  and a mix that happens to end solved is mixed again.
- **Blueprints** per solve come from the tome:

  | Tome | Wits | Board | Blueprints |
  |---|---|---|---|
  | Primer | 1 | 3×3 | 1 |
  | Treatise | 5 | 4×4 | 2 |
  | Codex | 10 | 5×5 | 4 |

- **A daily limit, like the Forge's** (decided 2026-12-04): solve as many as you like, but
  only 2 solves a day are kept, plus one every 4 Wits levels (up to 6). Puzzles after that
  are practice. The day is local time. Giving up a puzzle costs nothing.
- **Wits level:** bigger tomes and more solves kept a day.
- Blueprints pay for the later Taproom upgrades (section 4).
- **Stored as:** ledger entries, `solve` (tome, moves), one per solve kept. The puzzle itself
  is solved in the UI and isn't stored.

### Observatory (Spirit) - built (phase 6)
Active, but calm: there's no timer and no way to fail. Entered through the Taproom (the
Observatory card's Enter). Decided 2026-12-04: match a faint sketch; blessings help the
Taproom; Spirit reveals the sky, and one constellation is charted a night.
- **A constellation** is a few stars and the lines between them, hidden in a patch of sky
  among 14 stray stars (scattered the same way every time, never on one of its lines). A
  faint sketch beside the sky shows its shape. Click a star, then another to join them: a
  line that belongs stays lit, one that doesn't fades. It's finished when every line is
  drawn.
- **Spirit level** reveals more of the sky, and each constellation blesses the Taproom once
  it's charted:

  | Constellation | Spirit | Blessing |
  |---|---|---|
  | The Tankard | 1 | +0.5 coin an hour |
  | The Lantern | 1 | takings pile up for 1 more hour |
  | The Key | 3 | +0.5 coin an hour |
  | The Harp | 5 | 1 more hour |
  | The Fox | 7 | +1 coin an hour |
  | The Ship | 9 | 2 more hours |
  | The Crown | 11 | +1.5 coin an hour |
  | The Owl | 13 | 2 more hours |
  | The Dragon | 15 | +2 coin an hour |

  Coin an hour is added before the tier's multiplier and the kitchen's boost; hours raise
  the takings' cap. All nine add +5.5 coin an hour and 6 hours.
- **One a night:** one new constellation can be charted a day (local time). Charted ones
  (and the rest, once tonight's is charted) can be traced again any time, for the calm of
  it.
- **Stored as:** ledger entries, `chart` (constellation), one per constellation charted;
  the first of each counts. The tracing itself happens in the UI and isn't stored.

### Adventurers' board (Kinship) - built (phase 7)
Active and short. Decided 2026-12-04: choose-a-path trips rather than timed idle
expeditions; trophies buy new Taproom upgrades; Forge gear comes later. Entered through
the Taproom (the board's card).
- **A trip** goes to a destination and passes a few stops, each a scene drawn from a shared
  pool (a fork in the road, a locked chest, a rope bridge...). At each, choose the sure way
  (1 trophy) or the bold way (2 trophies if it comes off, none if not). Getting there adds
  a bonus. Each stop's outcome is a line of the trip's story, kept in the board's
  **chronicle** (the latest five). Turning back mid-trip costs nothing.

  | Destination | Kinship | Stops | Bonus |
  |---|---|---|---|
  | The old mill | 1 | 2 | 0 |
  | Whispering wood | 4 | 3 | 1 |
  | Sunken crypt | 8 | 3 | 2 |
  | Dragon's peak | 12 | 4 | 4 |

- **Kinship level:** further destinations; more luck (bold ways come off 50% of the time,
  3% more a level, up to 80%); more trips kept a day (2, plus one every 4 levels, up to 6),
  like the Forge's daily limit. Trips after that are practice.
- **Later:** Forge gear for the party (safer or richer trips), more scenes per destination.
- **Stored as:** ledger entries, `trip` (destination, trophies, story), one per trip kept.
  Trophies are capped at the most the destination can give. The trip itself is played in
  the UI and isn't stored.

### Hearth fire (Hearth) - built (phase 8)
Idle and simple. Decided 2026-12-04: Hearth gets a game of its own (replacing its old job
of making space for rooms); stoke any time; warmth buys new Taproom upgrades; it's a sixth
room card (the Hearth's Enter).
- **Stoking** tops the fire up to full: it then burns down over real time (4 hours at
  first), making **warmth** while it's lit. Stoke again any time. When it goes out nothing
  is lost: it just stops making warmth until the next stoke.
- **Hearth level:** the fire burns an hour longer every 3 levels (up to 12 hours) and makes
  more warmth an hour (1, plus 0.1 a level, up to 3).
- Warmth pays for the cosy Taproom upgrades (section 4).
- **Stored as:** ledger entries, `stoke` (hours, rate), one per stoke, with the burn time
  and warmth an hour at that Hearth level. Each stoke's fire burns until its hours run out
  or the next stoke, in the order every device agrees on, so warmth is never made twice.

## 6. How it's built

- **Pure models**, one module per game, with no toolkit, in a new `numbergoup/games/`
  package at layer 1 (beside `tavern`): `coin`, `taproom`, `garden` and later `forge`,
  `library`, `observatory`, `adventurers` (and `upgrades`, the Taproom's). Each is a function of its ledger rows, the stat
  levels and the time, so it can be tested with a fixed clock and reused by the phone app.
- **Storage:** a `ledger` table (game, action, data as JSON, at, plus uid and stamp) in schema 9,
  synced like logs. Games add rows; nothing is updated in place.
- **Service:** a `games` service turns ledger rows plus levels into what each game shows,
  and checks each purchase or action against the rules before writing a row.
- **Qt:** each game is a new `PanelKind` with a compact panel and a full-screen page
  under `ui_qt/games/`. The main window swaps between the Tavern and a game page.
- **Phone:** a Tavern tab with the idle parts only (coin and takings, the Garden, the
  hearth fire). The active games and upgrades stay on the computer for now. The words both
  UIs show live in `numbergoup/wording/`.

## 7. Phases

Each phase is its own release, built, tested and committed on its own.

1. **New stats** (done): renamed, catalogue re-tagged, schema 8 re-tags older profiles.
2. **Coin and the Taproom** (done): the ledger (schema 9, synced; sync protocol 2), coin
   from tasks, takings and collecting, tiers, building rooms; a Taproom panel and page.
   (Since 2026-12-04 every room is open from the start, with nothing to build.)
3. **Garden** (done): planting, growing, harvesting, Vigour scaling, harvests stocking the
   kitchen; a Garden page entered through the Taproom.
4. **Forge** (done): the timing game, metals, qualities, the daily limit and fittings; the
   Taproom's first upgrades (coin and fittings); a Forge page entered through the Taproom.
5. **Library** (done): sliding-block puzzles, tomes, the daily limit and blueprints; three
   Taproom upgrades that also need blueprints; a Library page entered through the Taproom.
6. **Observatory** (done): constellations traced against a faint sketch, Spirit revealing
   the sky, one charted a night, blessings on the Taproom's takings and cap; an Observatory
   page entered through the Taproom.
7. **Adventurers' board** (done): choose-a-path trips, destinations by Kinship, the daily
   limit, trophies and the chronicle; three Taproom upgrades that need trophies; a board
   page entered through the Taproom.
8. **Hearth fire** (done): stoking, burning down, warmth by Hearth level; three cosy
   Taproom upgrades that need warmth; a Hearth page entered through the Taproom.
9. **Phone** (done): a Tavern tab beside Today and Records, with coin, takings and
   Collect, the Garden (plant and harvest) and the hearth fire (stoke). Upgrades and the
   active games stay on the computer; the Taproom, Garden and hearth wording moved to a
   shared `wording` package so both UIs read the same.

## 8. Still to decide

- ~~The look~~: cards and icons, matching the rest of the app (decided 2026-12-03).
- ~~Where the Taproom lives~~: a Tavern panel that opens a full page (decided 2026-12-03).
- ~~What Hearth level does~~: its own game, the hearth fire (decided 2026-12-04).
- Exact numbers: coin per task, takings rate and cap, growth times. Not for a long while
  (2026-12-04): the games come first, and most are likely to change.
