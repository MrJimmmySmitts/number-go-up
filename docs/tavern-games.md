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
- **New stats:** Might, Vigour, Wits, Hearth, Spirit, Kinship. They replace the D&D six,
  one to one.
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

### Snake (built)

Now **Expeditions**, a game of its own in
[expeditions](https://github.com/MrJimmmySmitts/expeditions): the open world below as a
party of adventurers in the wilderness, with the classic beside it and party levels; the
app imports it, with the character's level as the party's
([town-square.md](town-square.md), phase 5d). What follows is how it was built here.

A 24 by 16 grid with walls. The snake starts three cells long in the middle and waits for
the first arrow key, which sets it off that way (any way but straight back). An apple
scores a point and grows it a cell; a new apple appears on a free cell. It moves 8 cells a
second at first and one step faster every 4 apples, up to 20 a second. A wall or its own
body ends the game; filling every cell wins it.

- **Turns are queued**, up to two ahead, so a quick double turn between moves (a U-turn
  into the next row) isn't lost. A turn straight back, or the way it's already going, is
  ignored.
- **The tail moves first**: the head may move into the cell the tail is leaving, unless
  the snake is growing.

### Snake's next version (built)

Built here, then moved with Snake into
[expeditions](https://github.com/MrJimmmySmitts/expeditions) (phase 5d of the Town
Square), where it grew into the open world: the modules named below
(`numbergoup/games/snake_levels/` and the rest) are gone from the app. The app's side is
`numbergoup/shelf/snake`. What follows is the design as it was decided.

Levels bring in **enemies and obstacles**, and the snake gets **stats and abilities** that
change how it meets them. The classic game stays as a mode of its own.

Decided (2026-12-05):

- **Length is health.** Anything solid has health. When the head runs into it, the snake
  **stalls** (it doesn't die), loses length, and does its Bite damage to the thing.
- **A grace window** follows each bump: a fixed time (about 300 ms, the same at any
  speed), counted in the game core's fixed steps so replays stay exact. Turning away in
  the window moves the snake off that way. Pressing on, or **doing nothing, keeps
  bashing**: more damage dealt, more length lost. When the thing's health reaches zero it
  breaks and the snake moves on.
- **A snake that runs out of length** ends the game.
- In a stall, pressing the way the snake already faces means "bash again" (otherwise it
  is ignored, as now).
- **Chip damage and optional gates.** Every bash does at least 1 damage, so anything on
  the way through a level can be broken; a low Bite only costs more length (rule 4).
  Some things also have a **toughness**: a Bite below it does nothing to them. Those
  guard only optional rewards (a shortcut, a treasure crate), never the way forward.
  Unbreakable things (stones) are walls, so every level leaves a way round them.
- **The score is a mix**: points for each apple eaten, each enemy beaten (more for a
  tougher one) and each level cleared, and on clearing a level a **bonus for the length
  left**. So length spent bashing is score given up: going round is often worth it.
  Starting numbers, to be tuned by playing: an apple 1, an enemy its health, a level 10,
  and 1 for each cell left.
- **The snake's stats come from Hearth level only**: lasting, never picked within a run
  and never bought. Doing Hearth tasks is how the snake gets stronger. The ideas so far:
  Bite (damage), Hide (length lost per bump), Reflex (a longer window), Appetite (growth
  per apple), Nerve (enemies notice it later). At Hearth level 1 every level can still be
  cleared (rule 4); which stat rises at which level is still to work out.

- **No power-ups from tasks.** Hearth level alone makes the snake stronger: no one-off
  items such as a Battering Ram or a Patch. With nothing bought or used up, one best
  score is enough (no separate Classic and Kitted bests).
- **An enemy touching the body** (not the head) **bites off a cell**: the snake is one cell
  shorter, taken from the tail so it never splits. The enemy then turns away and can't
  bite again for a moment, so it can't chew the snake down while it sits beside it.

- **The starting cast**, household things for Hearth, drawn as placeholders (a shape and
  a colour each, with pips for health) until the art comes:

  | Kind | Name | What it does |
  |---|---|---|
  | Obstacle | Crate | Breaks; may drop an apple |
  | Obstacle | Stone | Unbreakable: a wall to go round |
  | Obstacle | Dust pile | Breaks easily into crumbs worth points |
  | Obstacle | Locked door | Opens after a number of apples |
  | Obstacle | Cobweb | Not solid; slows the snake for a moment |
  | Enemy | Dust bunny | Wanders at random; weak |
  | Enemy | Beetle | Armoured; walks in straight lines, turning at walls |
  | Enemy | Moth | Flies to the nearest apple and takes it |
  | Enemy | Mouse | Chases the tail and bites it |
  | Enemy | Robot vacuum | The boss: patrols a loop, takes apples, tough |

  Enemies move on the grid with the game's seeded randomness, so a game replays exactly.
  Health and toughness are numbers to tune by playing.

- **Levels: handmade, then generated.** A level is a board, a cast and a goal (eat a
  number of apples, beat every enemy, or reach the door). A short handmade series (about
  five) brings in the cast one thing at a time, ending with the robot vacuum; after it,
  rooms are generated from the cast with the game's seeded randomness, harder as the run
  goes on, without end. A generated room always leaves a way round its stones.

- **Rewards are cosmetic loot boxes**, earned only by playing: never bought, with coin
  or money. A box opens into one cosmetic for Snake, of a rarity from Common to Legendary
  (the same five as tasks), with the odds shown openly. A cosmetic already owned turns
  into **shards**, and shards buy a cosmetic of the player's choosing, so no one chases
  one item for ever. Snake's slots: body skin, head, apple, board theme, trail, crash
  animation (a sound pack waits until there are sounds to choose). Each cosmetic is a placeholder (a coloured swatch with a name,
  slot and rarity) in a catalogue, until artists draw them. Boxes opened and cosmetics
  owned are ledger rows like the Taproom's, worked out rather than stored, so they sync.

Being built, in steps:

1. **The rules** (done): `numbergoup/games/snake_levels/`, toolkit-free and tested. The
   stats from a Hearth level (`stats`: each level above 1 raises the next of Bite, Hide,
   Reflex, Appetite and Nerve in turn, up to each one's most), the cast (`things`), five
   handmade rooms drawn as text maps (`rooms`: Crates, Dust bunnies, Stones, Moths and
   mice, The robot vacuum), generated rooms after them (`generate`), the enemies' moves
   (`enemies`) and the game (`game`). A run starts 6 long, at the first room; a new room
   lays the snake out 3 cells long and it grows into the rest. A grace window is 0.3 s,
   and each point of Reflex adds 0.1 s. Each point of Hide is a quarter chance that a
   bump costs nothing. Running into itself still ends the game, as in the classic,
   but a stalled snake can't turn back into its neck, even after turning into something
   (it faces the way it bumped, so the way it came is read from its body).
2. **On screen** (done): Classic and Levels are Snake's two variants, picked above the
   board on the computer and the phone like Minesweeper's difficulties (`snake_levels.modes`),
   each with its own best; Snake's games noted before it had variants count as Classic's
   (`arcade.scores.FIRST_VARIANT`). `drawing/snake_levels` draws a line above the board
   (the level and room, the goal so far, the length) and the cast as placeholders: stones
   grey, crates amber (a treasure crate purple), doors red until open then green, dust a
   small dot, cobwebs a cross; each enemy a circle with its letter (b, B for a beetle, m,
   r for a mouse, V), ringed red while it rests; dots under anything with more than 1
   health. The cell the snake is stalled on is outlined red and its head amber. Until
   step 3 every run plays as Hearth level 1. The frame benchmark has a `snake levels` case.
3. **Hearth's level** (done): every game is now made from a seed, a variant and the level
   of its stat (`ArcadeService.stat_level`, from the XP earned; the companion's
   `stat_level` on the phone), read afresh for each new game. Only Snake's levels use it
   yet: Hearth's level gives the snake its stats. A line under the board says what Hearth
   gives ("Hearth 3: Bite +1 · Hide +1", or the plain snake at level 1).
4. **Cosmetic loot boxes** (done): each room cleared in Snake's levels earns a box
   (Classic earns none). `games/prizes/catalogue` holds 22 placeholder cosmetics for
   Snake (a name, a slot, a rarity and a colour) across six slots: body, head, apple,
   board, trail and crash. A box's odds, shown in the window: Common 60%, Uncommon 25%,
   Rare 10%, Epic 4%, Legendary 1%; a rarity Snake has none of gives the nearest rarer
   one. A duplicate turns into shards (1, 2, 5, 10 or 25 by rarity), and a cosmetic costs
   five times that (5 to 125). `games/prizes/collection` works out the boxes waiting,
   what's owned, the shards and what's worn from the ledger's `prizes` entries (`box`,
   `open`, `buy`, `wear`), checking each, since they come from other devices too; two
   devices opening the same box before they sync each get one. `service/prizes` adds the
   entries (each after the last, so wearing then taking off keeps its order). A
   **Prizes** button beside the game (with the boxes waiting) opens the window on the
   computer and a pop-up on the phone: open a box, see what it held, and Wear, Take off
   or Buy each cosmetic. Games are now made with a `Player` (the stat's level and what's
   worn); `drawing/snake_look` draws both of Snake's variants in what's worn, from the
   next game. A worn board is softened into the theme so the cells still read.

Still open (ideas from 2026-12-05; nothing chosen yet):

- **Where a run starts**: always at level 1, or at the furthest level reached (sessions
  are short). The open world below may settle it: a run always starts at the den.

### Snake's open world (built)

Decided (2026-12-06): Snake's levels become a roguelike. Bumping, the grace window,
length as health, Hearth's stats, the cast and the prizes stay; the board, the goals and
what lies about change.

- **The grid has no borders.** The world goes on in every way, made of 16 by 16
  **chunks**. Each chunk is made from the run's seed and its own place, so it doesn't
  matter which way the snake comes at it, and a game replays exactly. What changes in a
  chunk (a crate broken, an apple eaten, an enemy moved) stays changed for the run.
- **Never sealed in.** Stones come in clumps and never touch a chunk's edge, so every
  chunk's edge is open and joins its neighbours'; a chunk is made again without a clump
  that would cut any of it off.
- **Harder further out.** A chunk's **ring** is how many chunks it is from the start
  (the larger of across and down). The start is the **den**, a calm handmade chunk;
  each ring further out brings more enemies, then tougher ones (bunnies first, then
  moths and beetles, then mice, then the odd robot vacuum), more stones and fewer
  apples. The snake quickens with the furthest ring it has reached.
- **Food doesn't grow back.** A chunk has its own few apples (and a crate may drop one);
  once eaten they're gone, so staying put slowly costs length, and the run moves out.
  No hunger: length is lost only to bumps and bites.
- **Only what is near moves.** Enemies move only within two chunks of the one the head
  is in (the view and a margin); further off the world waits. The work each step stays
  the same however far the run has gone.
- **A run is how far out you get.** No rooms or goals: the score is apples, things
  beaten, and 10 for each new ring reached. It ends as before: no length left, or
  running into itself.
- **Pickups are timed.** Besides apples (and bread crusts and golden apples, which only
  add length and points), pickups give a short effect, never one for the whole run:
  Hearth stays the only lasting strength. A chilli (bumps cost nothing and bite twice
  as hard), a thimble (the next bites or bumps are blocked), cheese (mice and moths go
  for it instead). Keys open locked doors and chests.
- **Landmarks** take the place of the handmade rooms: set pieces at certain rings (the
  robot vacuum's lair) with a chest. A **prize box** for each new ring reached and each
  chest opened, instead of each room cleared.
- **It replaces Levels.** The open world is Snake's main mode; Classic stays as a mode
  of its own. Levels' bests count as the open world's.

Being built, in phases:

1. **The world's rules** (done), toolkit-free and tested: the snake's own rules split out of the
   levels' game so both can use them (`crawl`), the den and chunk maps (`maps`), chunks
   made by ring with the way-through check (`chunks`), the world keeping what changed
   (`world`), and the game on it (`roam`): apples only, enemies near the head, rings
   scored. A run starts 6 long in the den, at 22 steps a move (about 5.5 cells a
   second), one fewer for each new ring down to 14. A chunk has 1 or 2 crates, up to 1
   dust pile, and from ring 2 up to 1 cobweb and the odd treasure crate; 3 or 4 apples
   in ring 1, one fewer every two rings, down to 1 or 2; up to 1 enemy in rings 1 and 2,
   one more every three rings after (at most 3): bunnies from ring 1, moths and beetles
   from 2, mice from 3, and a robot vacuum in about one chunk in ten from ring 4.
   (Slowed and thinned out on 2026-12-07: the first pace, 14 steps down to 8, was too
   fast to steer, and the first spawns too busy; enemies now take half as long again
   between moves.)
2. **On screen** (done): a view of 24 by 16 cells (`view`) follows the head, moving only
   when the head comes within 7 cells of a side or 5 of the top or bottom, and then just
   enough. Enemies move within two chunks of the head's (one was too few: the view could
   reach a chunk that wasn't moving). `drawing/snake_levels` draws only what's in view,
   with the ring, the furthest ring and the length above it; the chequer stays with the
   screen and the cast is drawn in an order that holds, enemies last, so the phone sends
   little when the view or an enemy moves. **Explore** (the open world) and Classic are
   Snake's variants, Explore first; it keeps Levels' key, so Levels' bests are its own. A
   box for each new ring reached. The old rooms, goals, room generator and levels game
   are gone (the handmade rooms come back as landmarks in phase 4). The frame benchmark
   has `snake explore` (0.21 KB a frame) and `snake explore sliding`, the view moving every
   frame, far past real play (3.3 KB).
3. **Pickups** (done): food is a pickup by cell (`pickups`), and the timed ones give an
   effect counted down a step at a time (`effects`). An apple is 1 point and a cell
   (more with Appetite); a bread crust a cell and no points; a golden apple 5 points
   and 3 cells (more with Appetite). A chilli (8 s) makes bumps cost nothing and the
   Bite twice as hard (a plain snake can break treasure with it); a thimble (12 s)
   blocks the next 3 bites or bumps; cheese (10 s) keeps mice and moths off the snake.
   Each treat is 1 point, and eating one again starts it afresh. A chunk has 0 or 1
   crust (one more from ring 4); a chilli or thimble in about one chunk in five from
   ring 2, cheese from ring 3, and a golden apple in about one in seven from ring 3.
   Moths and the vacuum go for any pickup. The line under the view shows the effects
   on and their seconds (and a thimble's blocks) in place of Hearth's stats.
4. **Landmarks, keys and chests** (done): four handmade chunks (`landmarks`), each with
   one chest and the keys to reach it inside: the stone garden (from ring 2, a walled
   garden with a door), the pantry (from 3, a chest boxed in by crates, its key among
   cobwebs), the mouse hole (from 4, a door within a door, with mice) and the robot
   vacuum's lair (from 5, a walled hall it patrols). From its ring, a chunk is a
   landmark about one time in eight, chosen with its own randomness, so the other
   chunks are made as before. A key is picked up in passing and kept for the run;
   running into a locked door or chest with one uses it and opens it, and without one
   the snake stalls but loses nothing. A chest is 20 points, leaves a golden apple and
   earns a box. Enemies no longer step onto anything (a key or a cobweb would have gone
   under them). The keys held show beside the furthest ring.

### Minesweeper (built)

Now **Magical Locks**, a game of its own in
[magical-locks](https://github.com/MrJimmmySmitts/magical-locks): the same rules as a
magical lock (rune stones to dissipate, seals, traps), a fourth size (the vault) and
arcanist levels that open the bigger sizes; the app imports it, with the character's level
as the arcanist's ([town-square.md](town-square.md), phase 5c). What follows is how it was
built here.

Three difficulties, as in the original: Beginner (9 by 9, 10 mines), Intermediate (16 by
16, 40) and Expert (30 by 16, 99), picked above the field; the last one picked is
remembered. Click a square to uncover it, right-click to flag it. A number says how many of
the eight squares around it are mines, and a square with none opens its neighbours too,
spreading across the empty patch. Uncover every square that isn't a mine to win.

- **The first click is never a mine:** the mines are laid only then, and the clock starts
  then too (flagging first doesn't start it).
- **Chording:** clicking an uncovered number with at least as many flags around it as its
  number (either button) uncovers the rest of its neighbours; a wrong flag sets a mine off.
- **The counter** shows the mines less the flags placed. Winning flags every mine; losing
  shows them all, the one that went off on red, and marks wrong flags with a cross. No
  banner covers the field when it's over (the result is on the status line).
- **The record is the best time** at each difficulty, from wins only; a loss is still
  counted as played. Cabinets that work this way are `timed`; their cards say how many
  games were won.
- **A pause hides the field** (for any timed game), so stopping the clock doesn't buy
  thinking time.

### Brick Breaker (built)

A tall field (28 by 36 units) with a wall of 14 by 8 bricks near the top, a gap above
it, and the paddle near the bottom. The ball waits on the paddle until it's served
(Enter, up or a click), at the start and after each ball is lost. A ball that gets past
the paddle is lost; losing the third ends the game. Clear the wall and a second is built;
clearing that wins.

- **Rows score by height:** two rows each of yellow (1), green (3), orange (5) and red (7),
  so two walls are worth 896.
- **The paddle steers:** straight up off its middle, up to 60 degrees off at its ends,
  at the same speed. A ball never travels flatter than 20 degrees, so it can't bounce
  side to side for ever.
- **Speeding up:** from 15 units a second, one step faster (to 29 at most) after 4 brick
  hits, after 12, and on the first orange brick and the first red one.
- **The paddle shrinks to half** the first time the ball reaches the back wall.
- **The paddle moves** with the arrow keys or A and D, or follows the mouse (quickly,
  but not instantly). The mouse's moves are recorded inputs (`aim`), so replays hold.
- Only the bricks near the ball are tested each step, so a whole game costs little.

### Brick Breaker's next version: the forge (being designed)

Brick Breaker becomes a **forge**: breaking blocks is tempering steel. Each wall is a
blade on the anvil, and the blocks are what goes into it, good and bad. The paddle
already aims the ball (straight up off its middle, up to 60 degrees off its ends), so
"aim for the good, keep off the bad" uses a skill the game has. **The forge is Brick
Breaker's game** (decided 2026-12-05): first, and picked until another is. The classic
game stays beside it as a separate mode, **Classic**, with its own best; Brick
Breaker's games from before count as Classic's.

Decided (2026-12-05):

- **Each wall is a blade with a quality**, from 0 to 100, starting at 50. Every block
  broken moves it up, down or not at all. Clearing the wall finishes the blade with a
  **grade**, shown in the rarity colours:

  | Quality | Grade | Rarity colour |
  |---|---|---|
  | 0 to 19 | Scrap | Common |
  | 20 to 39 | Plain | Uncommon |
  | 40 to 59 | Fine | Rare |
  | 60 to 79 | Superior | Epic |
  | 80 to 100 | Masterwork | Legendary |

- **The cast**, seven kinds, drawn as placeholders (a coloured block with a letter or a
  mark, pips for health) until the art comes. Starting numbers, to tune by playing:

  | Kind | Health | Quality | What it does |
  |---|---|---|---|
  | Plain iron | 1 | 0 | The filler: points, no change to the blade |
  | Pure ore | 1 | +3 | The everyday good block |
  | Carbon | 3 | +8 | Hard, and worth the work |
  | Slag | 1 | -5 | Often in front of the good blocks: break it or go round |
  | Crack | 1 | -3 | Breaking it runs a crack into a block beside it (that block becomes a crack). Left alone, it does nothing |
  | Rust | 1 | -4 | Left alone, it spreads: every so often a plain iron or ore block beside it rusts. Sometimes it's best broken early |
  | Anvil stone | none | 0 | Unbreakable: it shapes the angles |

  A wall is cleared when every breakable block that isn't bad is gone: the bad ones
  may be left standing, so going round them is a real choice.

- **Heat**, the main trade-off. The ball warms up the longer it goes without touching
  the paddle: four levels (cold, warm, hot, white), a level about every 2 seconds, and
  a touch on the paddle cools it to cold. Heat multiplies whatever a block does to the
  blade (x1, x1.5, x2, x3), good and bad alike, so a long rally is a gamble. The ball's
  colour shows its heat.
- **Quench**, the way to soften the bad: a key (down or S; a Quench button on the phone)
  cools the ball to cold at once, for a safe hit on slag that can't be avoided. Three
  quenches a wall.
- **Might's stats**, from Might's level only, as Snake's come from Hearth's: each level
  above 1 raises the next stat in turn, up to each one's most, never picked or bought.

  | Stat | What it does |
  |---|---|
  | Arm | More damage a hit: carbon takes fewer |
  | Grip | A wider paddle |
  | Temper | Heat builds more slowly, so it's easier to hold where it's wanted |
  | Eye | Rust shows where it will spread next, and cracks where they would run |
  | Stamina | A fourth ball (then a fifth) |

  At Might level 1 every wall can still be cleared. Some optional rewards (carbon behind
  anvil stone) can need a least Arm, as Snake's treasure crates need Bite.
- **The score** is the classic's points for each block broken, and for each blade
  finished a bonus for its grade, so quality matters as well as speed.
- **Commissions: handmade, then generated.** Each wall is an order ("a farmer's sickle",
  "the captain's sword") with its own layout, drawn as a text map. A short handmade
  series (about five) brings in the cast one kind at a time; after it, walls are
  generated with the game's seeded randomness, harder as the run goes on, without end.
  A run ends when the last ball is lost.
- **Prizes**: a box for each blade finished at Fine or better, with the same boxes,
  odds and shards as Snake's. Brick Breaker's slots: ball (the spark), paddle (the
  hammer), blocks (the metal's finish), background (the forge), trail and shatter.
- **Later, if wanted**: flux (cleans the slag beside it), brittle iron (falling shards to
  catch), star metal (rare, deep in the wall), tongs (catch and re-aim the ball), the
  whetstone, and reworking a blade.

To build, in steps (all done; since phase 5a of the Town Square the forge is its own game,
[the-forge](https://github.com/MrJimmmySmitts/the-forge), and the modules named below are
its: `theforge.forge`, `theforge.court`, `theforge.drawing`, with the stats raised by
`arcadekit.growth`. The app's side is `numbergoup/shelf/bricks`):

1. **The rules** (done): `numbergoup/games/forge/`, toolkit-free and tested, on a court
   shared with the classic (`games/brick_court`: the field, the paddle, the ball and its
   bounces; the classic's rules are now just its bricks, rows and shrinking paddle).
   The stats from a Might level (`stats`, raised in turn like Snake's, through the shared
   `arcade/growth`): Arm +1 damage, Grip +0.8 paddle, Temper +0.5 s a heat level, Eye
   (1: rust's next spread, 2: cracks' too), Stamina +1 ball, each up to 2. The cast
   (`blocks`), quality, grades and heat (`blade`), five handmade commissions drawn as
   text maps (`commissions`: a farmer's sickle, a kitchen knife, a carpenter's chisel, a
   guard's spear, the captain's sword), generated walls after them (`generate`: deeper,
   cracks from the second, rust from the third, anvil stone in short runs that can't shut
   a block in) and the game (`game`). Where a crack or rust spreads next is chosen ahead,
   so Eye can show it; rust spreads every 6 s with the ball in play. Quench is the down
   key.
2. **On screen** (done): Forge and Classic are Brick Breaker's two variants on the
   computer and the phone (`forge.modes`), each with its own best; Brick Breaker's games
   noted before it had variants count as Classic's (`arcade.variants.CLASSIC`, now shared
   with Snake). `drawing/forge` draws two lines above the wall (the commission and the
   last blade's grade, the spare balls; then the quality as a bar in the grade's rarity
   colour, the grade, the heat and the quenches left), the blocks as placeholders (plain
   iron grey, ore green, carbon blue with dots for its health, slag, cracks and rust in
   reds, anvil stone dark; a letter on each but iron), Eye's warnings outlined amber, the
   ball in its heat's colour (white hot ringed red) and Might's line under the paddle.
   Quench is ↓ or S on the computer and a Quench button on the phone (shown for Classic
   too, where it does nothing). The frame benchmark has a `forge` case.
3. **Might's level** (done with step 2): the game is made with the player's Might level,
   which gives the smith its stats.
4. **Prizes** (done): a box for each blade finished at Fine or better (`forge.modes`;
   Classic earns none). 21 placeholder cosmetics for Brick Breaker in its own six slots:
   ball, hammer (the paddle), metal finish (the blocks), forge (the background), trail
   and shatter (the catalogue's `SLOTS` says each game's, and the Prizes window lists
   them in that order). `drawing/brick_look` draws both variants in what's worn: the
   ball's colour is its cold one (heat still shows), a finish tints the blocks but keeps
   each kind's colour, the forge's colour is softened into the theme, a trail follows the
   moving ball, and a shatter rings each block for 0.3 s after it breaks (the court keeps
   what broke lately, for drawing only).

Still open:

- **Where a run starts**: at the first commission, or further on (as for Snake).

### Pinball (built)

Now **Dungeon Delve**, a game of its own in
[dungeon-delve](https://github.com/MrJimmmySmitts/dungeon-delve): this table as a dungeon
gone down floor by floor, with the classic beside it; the app imports it, with the
character's level as the delver's ([town-square.md](town-square.md), phase 5e). What
follows is how the table was built here.

One table of our own, 20 by 36 units, inspired by the space pinball of the Minesweeper era
but not a copy (no names, layout or art from it):

- **Layout:** rounded top corners; a plunger lane down the right with a one-way gate at its
  top; three pop bumpers in the upper middle; a bank of three targets on the left wall; two
  slingshots above the flippers, with an inlane between each and the side; slopes down to
  the flippers; and the drain between them (about two balls wide, as on a real table).
- **Plunger:** hold down or Enter to pull it back (fully in a second) and let go to launch.
  A weak launch rolls back to try again.
- **Flippers** (left: ←, A or Z; right: →, D or /) swing up in about 0.04 seconds and fall
  back more slowly. They're moving bars (`arcadekit.flipper`, in alloworld-kits): the ball bounces off
  them relative to their motion where it meets them, so the tip hits hardest, and they turn
  in the same small pieces the ball moves in, so a swing can't pass through the ball.
  Holding one up cradles the ball.
- **Scoring:** bumpers 100 and a kick; slingshots 10 and a kick (only on a real hit, not a
  ball rolling down them); targets 500, and lighting all three scores 5,000 and raises the
  multiplier (up to 5x) for the rest of that ball. Three balls; the record is the best score.
- **Nudging** (↑ or W) jolts the ball up and a little to one side. Two nudges close together
  warn ("Careful!"); a third tilts the table: dead flippers, no kicks and no points until
  that ball drains. Each nudge counts for two seconds.
- Gravity is 50 units a second each second, a little livelier than a real table; the ball
  never goes faster than 120. A long game costs about 2.5% of one core.

### Garden Shed (built)

Now the **Greenhouse**, a game of its own in
[greenhouse](https://github.com/MrJimmmySmitts/greenhouse), with gardener levels and new
crops; the app imports it ([town-square.md](town-square.md), phase 5b). What follows is
how it was built here.

A shed that grows in real time, opened full size in place of the panels. Only frames and
placeholders, no art:

- **Layout** (the user's wireframe): seven stands in an arc (left, upper left, two at the
  top, upper right, right) and a wide **Supplies** bench along the bottom middle. Each
  stand shows its pot (a strip of soil once it's filled), a placeholder box for the plant
  that grows taller as it grows (a green "Ripe" box when it's ready), gauges for its water
  and the three nutrients, and its weeds and bugs as words. The middle says more about the
  stand last clicked and what's in hand.
- **Tending:** click a supply to pick it up, then click pots to use it (it stays in hand,
  so a row can be watered in turn); right-click puts it down. With empty hands a click
  looks at a pot, or harvests it once it's ripe. The supplies are seed packets (lettuce,
  carrot, tomato), fresh soil, water, N, P and K feed, pulling weeds and bug spray. Only
  seeds run out: two of each to start, and each harvest gives two back. Planting in an
  empty pot fills it with fresh soil first.
- **Crops:** lettuce ripens in 4 hours and eats mostly nitrogen, carrot in 6 (phosphorus),
  tomato in 8 (potassium). Fresh soil is full of all three; feed tops one up.
- **Health** is the worst of water, each nutrient and the pests, and sets how fast a plant
  grows; below 30% it stops. Water lasts about 5 hours. **Plants never die** (decided
  2026-12-04, keeping ground rule 2): a neglected plant just waits, and grows again once
  it's looked after.
- **Pests:** weeds come 3 to 8 hours after a pot is filled or weeded, bugs 5 to 12 hours
  after planting or spraying, then grow; past half they spread to the stands either side.
  Spray keeps bugs off for 6 hours. Their timing is drawn from the entries, so it's the
  same on every device.
- **The ledger:** every action is an entry (`plant`, `water`, `feed`, `weed`, `spray`,
  `harvest`, `soil`), and the shed is worked out from them and the clock
  (`games/shed/`), so it syncs. The service keeps the last shed and moves it on, only
  starting again for an entry synced in from before it; a pot that's settled (not growing
  and nothing changing) is skipped ahead, so a year away costs about a millisecond.
- The Taproom's card shows what's been harvested and what's growing.

### Storefront (built)

Now **Arcane Supplies**, a game of its own in
[arcane-supplies](https://github.com/MrJimmmySmitts/arcane-supplies): a magic shop kept
for a week, with this single day as its Classic; the app imports it, with the
character's level as the shopkeeper's ([town-square.md](town-square.md), phase 5f). What
follows is how the day was built here.

A day behind a shop counter, our own design inspired by the general loop of shopkeeping
games (no names, layout or art from any). Only frames and placeholders:

- **Layout:** four shelves behind the counter (bread 4c, cheese 6c, candles 9c, rope 12c),
  each showing its stock as pips with an **Order** button below; the counter; the queue
  of customers on the shop floor, each a placeholder box with what they want over it and a
  patience bar; the deal at the front (what they want, what they offer, **Haggle** and
  **Turn away**); the door; and a line with the till, the stars, what just happened and
  the time to closing.
- **Serving:** the customer at the front wants one good and makes an offer. Click its
  shelf to sell it at that offer (or ← → to pick a shelf and Enter). The wrong shelf tries
  their patience.
- **Haggling** (↑ or the button) raises the offer by a fifth of the price, at a little
  patience each time. Everyone has a limit they don't say: most open at the full price and
  will go up to half as much again; some open low (half to four fifths) with a lower limit.
  Asking past it sends them off without buying.
- **Patience:** the front of the queue loses patience steadily, the rest half as fast. A
  customer who runs out walks out and costs a star; at no stars of five the shop shuts
  early. Turning someone away (X or the button, say when their good is sold out) costs
  only the sale. A full queue (five) turns newcomers away.
- **Stock:** shelves start with 4 of each and hold 8. A crate (↓ or Order) adds 4, costs
  the shop about half their price up front, and arrives 3 seconds later; one at a time per shelf.
- **The day** lasts 2½ minutes and gets busier: customers come every 4 seconds at opening
  and every 1.1 by closing, and wait 12 seconds at opening and 7 by closing.
- **Score:** the coin made over the day (the till at closing, less the 20 it opened with);
  the record is the best day. A steady player makes about 200; haggling makes more, at the
  risk of stars.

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
- **Service:** `book.arcade` notes finished games and reads best scores; `book.taproom`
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
  - Minesweeper: tap to flag (and again to unflag), press and hold to uncover, tap a
    number to clear round it; drag to move round the field, pinch to zoom.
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
  worked out game by game, Snake first (its "next version" section).
- Exact numbers: coin per task, takings rate and cap, growth times. Not for a long while
  (2026-12-04): the games come first, and most are likely to change.
