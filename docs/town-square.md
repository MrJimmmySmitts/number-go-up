# The Town Square: design

Status (2026-12-09): phases 1 to 6 are built (the Town Square, coin, Side Quests; the
Adventurer's Board and panels placed more than once; the Calendar; the Coffers; the games,
each its own product; the phone's Town Square, board and Side Quests). The Calendar and the Coffers were set aside (2026-12-08): they needed
more work and aren't essential, so their panels weren't placed (`SET_ASIDE`), while their
data kept and synced. Both are back, redesigned (2026-12-10, below): the Calendar around
what's coming up, the Coffers around savings goals. The default layout is phase 2's, with
the Calendar and the Coffers wide in a fifth row. The home page stops being a tavern and becomes the **Town Square**. This replaces the Tavern plan in [tavern-games.md](tavern-games.md) where the two
differ; the games' own rules there still hold.

## 1. Decisions (2026-12-07)

- **The home page is the Town Square.** Its panels sit on the same grid as before.
- **Stats are legacy.** Tasks keep their stats in the database and in sync, so older phones
  keep working and the stats can come back in another form. Nothing on screen shows them, and
  completing a task no longer trains one. The routine survey's default tasks keep theirs,
  unseen. *(Reversed 2026-12-10: the stats are back. Each task's XP is shared evenly
  between its stats, each stat has a level, and the cards show the stats' emblems; see
  README's "Stats". The games still take the character level.)*
- **Coin is the reward.** Every task pays coin by its rarity, as before. Tasks still give
  XP to the one character level, which stays for progression.
- **The Taproom becomes Side Quests**: a panel of the games as cards, turned a page at a
  time like the task boards. The Taproom's takings, upgrades and tiers are gone (removed
  2026-12-10), with their ledger entries kept so nothing paid is lost. Coin shows in the title bar and
  waits for something new to buy.
- **The games take the character level** in place of a stat's: Snake's open world and the
  Forge grow stronger with it, as they did with Hearth and Might.
- **XP once per completion.** A task gives its rarity's XP once, not once for each of its
  old stats (it's stored under its first stat, so the data keeps its shape).
- **Adventurer's Board.** Daily tasks, weekly duties and challenges share one panel, with a
  toggle between the three views. Any panel can be placed more than once, so the three can
  still be kept apart. (Replaced by the Bounty Board on 2026-12-11: phase 7.)
- **Calendar**: tasks due and done, journal days, and events of your own (a new synced
  table).
- **Coffers**: a monthly budget, with income and spending by category and what's left, kept
  in the encrypted profile and synced.
- **The phone comes later.** It keeps working as it is while the desktop changes; it gets
  the Town Square in a phase of its own.

## 2. The games

| Was | Becomes | What changes |
|---|---|---|
| Garden Shed | **Greenhouse** | The name |
| Brick Breaker | **The Forge** | The name (the Forge is already its main mode) |
| Minesweeper | **Magical Locks** | Look and words: dissipate the arcane energies without triggering the trap |
| Snake | **Expeditions** | A party of adventurers in single file is the snake; the open world is the wilderness |
| Pinball | **Dungeon Delve** | New rules: complete quests and hit combos to go deeper and score more |
| Storefront | **Arcane Supplies** | A new game: keep a magic shop stocked, and balance reputation with factions (the mage guild, the townsfolk, the town guard) against illicit magical goods |

Dungeon Delve and Arcane Supplies get a design of their own, agreed before they're built.

## 3. Phases (each one is a commit, with tests)

1. **The Town Square and coin (built).** The home page renamed (its layout is still saved
   as `tavern.layout`, and Side Quests as `taproom`, so saved layouts keep working); stats
   off every screen and marked legacy; coin shown on each card, for each completion and in
   the title bar; the Taproom panel became Side Quests, its page with the takings,
   upgrades and tiers gone; games take the character level. The phone is unchanged but for
   the stat labels.
2. **Adventurer's Board, and panels placed more than once (built).** Each placed panel
   gets its own name (layout format 3: `board`, `board-2`, ...); the board and Side Quests
   can be placed again from **Add panel** in Unlock Mode, and a copy removed while another
   stays. Each board remembers its view in the setting `board.<name>.view`, and builds a
   view only when it's first shown. Saved layouts convert: the three task panels become
   three boards named `daily`, `duties` and `challenges`, each on its old view. The
   default layout has one board, and Side Quests is wide in the bottom right. (Copies
   went with phase 7: each panel is placed once.)
3. **Calendar (built).** A new `events` table (schema 10: a day, a time or all day, a
   title), synced as `event` changes (protocol 3, so both devices need this version); the
   database itself refuses an event of any other shape, so one from another device can't
   slip in. `tests/fixtures/schema_v9.sql` is a profile from before, which must keep
   opening. The panel shows a month beside the picked day: events, duties due from today
   on (every-day tasks aren't marked, or every day would be), tasks done and journal
   bullets, linking to the journal. The default layout puts it beside the board, with the
   journal wide below, and Notes and Side Quests small; a saved layout gets it in the first
   free space.
   **Redesigned (2026-12-10).** The panel had a cramped month beside the day; now it
   lists what's coming up (the next two weeks' events and day notes, by day) with **+ Event**
   (a small window: title, day, time) and **Full calendar**, a page in the panels' place
   like the Greenhouse's: a big month whose days show their events and notes, and the
   picked day at the side, to add, change and delete them. **Day notes** are new: bullets on
   a calendar day, kept apart from the journal (which records what happened), so they can
   be written ahead. A new `day_notes` table (schema 12: a day, a position, the text, at
   most 200 characters), synced as `day_note` changes (protocol 5); the database refuses a
   note of any other shape. `tests/fixtures/schema_v11.sql` is a profile from before, which
   must keep opening. The panel comes back from `SET_ASIDE`, and the default puts it wide
   in a fifth row.
   **Events editable everywhere (2026-12-16).** Changing an event was hidden in the
   picked day's right-click menu. Now clicking an event wherever it shows (Coming up, also
   in the mini window, the month's days, the picked day) opens the event window on it, to
   change its title, day and time or delete it (pressed twice); right-click still offers
   the quick changes and a delete. On the phone, Coming up's events open their form too.
4. **Coffers (built).** Two new tables (schema 11): `budget_categories` (the plan: a name,
   income or spending, and an amount a month) and `budget_entries` (money in or out on a
   day, under its category's name, with a note). Both sync, as `budget_category` and
   `budget_entry` changes (protocol 4); amounts are whole cents, and the database refuses
   anything of another shape (a fraction of a cent, a negative or huge amount, a bad day or
   flow). Entries name their category rather than point at it, so an entry from another
   device, or one whose category was deleted, still shows, as not in the plan; renaming a
   category takes its entries along. The same name planned on two devices adds up. No
   currency is named. `tests/fixtures/schema_v10.sql` is a profile from before, which must
   keep opening. The panel has three views (Month, Entries, Plan) and turns the months; the
   default layout puts it small in the top right, beside a small Add tasks, and a saved
   layout gets it in the first free space.

   **Redesigned around growth (2026-12-10).** The panel opens on **savings goals**: a card
   each (a bar, saved of the target, what's left and, with a day, how much a month reaches
   it), **+ Add** to put money towards one, and **New goal**. Under them is the month's
   growth: income less spending less what went to goals is **free to grow**, with **Send to
   goal** and quick **+ Income** / **+ Expense** (a category and an amount; a new category
   is planned at nothing). The old Month, Entries and Plan views sit behind **Money ›**.
   Two new tables (schema 13): `budget_goals` (a name, a target in cents, an optional day)
   and `budget_contributions` (money put towards a goal on a day, naming the goal as
   entries name their category, so renaming a goal takes its money along and deleting it
   frees that money). Both sync, as `budget_goal` and `budget_contribution` changes
   (protocol 6), and the database refuses any other shape. `tests/fixtures/schema_v12.sql`
   is a profile from before, which must keep opening. The panel comes back from
   `SET_ASIDE`, and the default puts it wide beside the Calendar.
4a. **Quest Board (built, 2026-12-10).** A panel (and a phone tab) for big jobs as quests:
   stages of steps, each with details, ticked off for XP (15 a step, 40 more for a finished
   stage, 150 for the whole quest), counted in the character's level and taken back when
   un-ticked. Quests are made by hand or imported from a **quest file** (`.quest.md`, a
   Markdown checklist, chosen over XML as easy to write by hand and to make from a guide, and
   read with no extra package); the import refuses anything else (size, UTF-8, at most 400
   steps, each field's length) naming the line. A quest exports as the same file. Two new
   tables (schema 14): `board_quests` (named so, as schema 2's `quests` were tasks) and
   `quest_steps` (naming their quest by uid, with a stage, a position, a title, details and
   the day done). Both sync, as `quest` and `quest_step` changes (protocol 7), and the
   database refuses any other shape. `tests/fixtures/schema_v13.sql` is a profile from
   before, which must keep opening. The default puts the panel wide in a sixth row; a saved
   layout gets it in the first free space. Guides become quests with
   `task quest:from-html` (`tools/quest_from_html.py`): a guide's own
   `<script type="text/x-quest+markdown">` block, or else its headings and lists; the
   `guide-quest` Claude skill gives every guide it writes such a block and its quest file.
4b. **Quest Craft and milestones (built, 2026-12-13).** The Quest Forge (a goal and five
   answers picking one of six templates) was clunky and left nothing to shape until the
   quest existed, so it's gone: its six plans are general quests in the Quest Tome, and
   **Quest Craft** drafts a quest by hand instead: an overall goal, then milestones and
   their steps, added and removed freely (`domain/quest_craft`). It reshapes a quest
   already on the board too: steps keep their ids, so what's ticked, their details and
   notes stay with them, and removing a ticked step asks first (`QuestStore.reshape`, one
   transaction). Stages are called **milestones** on every screen, and every milestone is
   a checkpoint: reached once all its steps are done, sealing the later milestones on its
   own track until then (a track is a road of its own, so two run side by side). The
   separate checkpoint steps went: a step's `gate` column is no longer read or set (it
   stays in the schema and in sync, for older devices), quest files' `Checkpoint:` and
   `!` marks are read as plain steps, and checkpoints' extra 25 XP went with them. No
   schema, sealed format or sync message changed.
4c. **Any order, milestone steps and critical (built, 2026-12-15).** Sealing every later
   milestone held up work that could run side by side, so steps are ticked in any order
   and only three things lock one (`domain/quest_board.lock`, a `Lock` saying what to do
   first): a **milestone step** (the `gate` column again, `Checkpoint:` in files) waits
   for the rest of its milestone; a **critical step** (`critical`, schema 17, synced;
   `Critical:` in files) waits for the steps above it in its milestone; a **critical
   milestone** (`{critical}` in its heading, kept in the quest's stage settings) seals the
   later milestones on its track until it's reached. Profiles' old checkpoints (`gate` 1)
   are milestone steps again; quests imported after the marks were dropped get them back
   from the step's menu. An older device's changes leave `critical` out, so merging keeps
   what's stored (`sync.changes.ADDED_FIELDS`).
5. **The games**, one at a time, each also a product of its own (decided 2026-12-08): a
   standalone game in its own public repository, with its own progression, for the
   desktop and Android, which this app imports and supplies with the character's level,
   cosmetics, coin, prize boxes and synced scores. The shared libraries live in
   [alloworld-kits](https://github.com/MrJimmmySmitts/alloworld-kits).
   - **5a. The Forge** (Brick Breaker), done: the libraries moved to alloworld-kits
     (v0.1.0); the game screens became a library there, `arcadeshell` (v0.2.0), each
     game one `GameSpec` in `numbergoup/shelf/`; The Forge is its own game in
     [the-forge](https://github.com/MrJimmmySmitts/the-forge) (the rules, drawing, smith
     levels, local best scores and blades, the classic and forge modes, desktop and APK
     builds); and this app imports it (`theforge`), giving it the character's level as
     the smith's, what's worn as its trim, and a prize box for each blade Fine or
     better. Brick Breaker keeps its cabinet, so its scores stay its own.
   - **5b. Greenhouse** (the Garden Shed), done. Decided 2026-12-08:
     - Its own repository, `greenhouse`, with the rules, drawing and words, a desktop
       window and an Android app. It replays the app's shed entries exactly (the pests'
       times are drawn from each entry), so saved gardens don't change.
     - **Gardener levels** of its own: harvests give experience; levels open more stands
       and new crops. In the app the character's level does that, as with the smith; a
       stand already in use stays open, and a level never changes what's replayed.
     - The app calls it the **Greenhouse** now, on both UIs; its ledger key stays
       `shed`, so gardens and sync are untouched. It earns nothing in the app yet.
     - The save code The Forge and the Greenhouse share (the save folder on each
       platform, writing whole, putting a damaged file aside) moves to alloworld-kits
       as `savekit`.
     - Built: `savekit` in alloworld-kits v0.4.0, The Forge moved onto it (0.1.1), and
       [greenhouse](https://github.com/MrJimmmySmitts/greenhouse) (0.1.0), with three new
       crops (bean, pepper, pumpkin) and three stands open to start, one more a level. The
       app's own shed code is gone: its service, page and phone screen use the
       Greenhouse's tracker, panel and screen. The Forge (v0.1.1) and the
       Greenhouse (v0.1.0) are pinned by their release tags.
   - **5c. Magical Locks** (Minesweeper), done. Decided 2026-12-08:
     - Its own repository, `magical-locks`, with Minesweeper's rules as a magical lock:
       rune stones to dissipate, the energy round each, seals for traps. Placeholder
       shapes in violet, until there's art.
     - **Arcanist levels** of its own: each lock opened earns experience by its size,
       and levels open the bigger sizes: the padlock from the start, the chest at 3, the
       door at 6, and a new size, the vault (30 by 24, 150 traps), at 8. A size not yet
       open is closed, saying when it opens; one opened before stays open.
     - In the app the character's level is the arcanist's, and a size won before (from
       the synced records) stays open. The cabinet is called **Magical Locks** now; its
       key stays `mines` and the first three sizes keep the difficulties' keys, so the
       best times carry on. It earns nothing in the app yet.
     - 2026-12-18 (Magical Locks 0.6.0): progress was too fast, so levels no longer open
       sizes. Twelve sizes (a trinket first), each opened by winning the one before a few
       times (3 to 15), in any mode; the app gives the game its wins by variant from the
       synced records. A guided tutorial comes first in the list.
     - 2026-12-23 (Magical Locks 0.16.0): every size is open from the start, so the app no
       longer gives it the wins. The Vault is the main mode.
     - Built: [magical-locks](https://github.com/MrJimmmySmitts/magical-locks) (0.1.0),
       pinned by its release tag (v0.1.0). The app's own Minesweeper rules and drawing
       are gone; `shelf/mines` makes its locks.
   - **5d. Expeditions** (Snake), done. Decided 2026-12-08:
     - Its own repository, `expeditions`: Snake's open world as a party of adventurers
       in single file, each cell an adventurer (the leader in front; a ration recruits
       one, a bump or a bite loses the last). The whole cast is the wilderness's: supply
       caches, boulders, brambles, locked gates and vines; wolf pups, giant beetles,
       crows, goblin thieves and the troll; rations, berries, feasts, battle tonics,
       shields and trinkets; the camp, and the standing stones, the abandoned camp, the
       goblin warren and the troll's lair. The rules are unchanged. The stats are Might,
       Armour, Reflex, Renown and Stealth.
     - **Classic** stays beside Explore, with its own best.
     - **Party levels** of its own: each expedition earns a point for each ring reached
       and 2 for each chest (the classic earns none), up to level 13, every stat at its
       most.
     - In the app the character's level is the party's, the cosmetics worn are its
       outfit (Snake's slots are named Party, Leader, Rations, Ground, Trail and Fall),
       and each new ring and chest still earns a prize box. The cabinet is called
       **Expeditions** now, with a compass; its key stays `snake`, and Explore keeps the
       levels' key, so the best scores carry on.
     - Built: [expeditions](https://github.com/MrJimmmySmitts/expeditions) (0.1.0),
       pinned by its release tag (v0.1.0). The app's own Snake rules and drawing are gone;
       `shelf/snake` makes its games.
   - **5e. Dungeon Delve** (Pinball), done. Decided 2026-12-08:
     - Its own repository, `dungeon-delve`: the same table, now a dungeon. The bumpers
       are monsters, the targets runes, the slingshots spiked walls, and a new piece at
       the top middle is the stairs: a door until the floor's quest is done, then a hole
       that takes the party a floor deeper (1,000 × the floor left).
     - **Floors on one table.** Each floor draws a quest, seeded: slay (8 strikes, 2 more
       a floor, up to 20), runes (light all three; twice from floor 4, three times from
       floor 7), clear the lair (every monster twice, once more every third floor) or,
       from floor 3, show your skill (a given combo). Every hit scores × the floor, which
       replaces the rune multiplier; the floor carries over between balls; 3 balls.
     - **Named combos**, each shot within 3 s of the last (a spiked wall never breaks
       one), × the floor: Ambush (three different monsters, 3,000), Smite (one monster
       three times, 1,500), Warding (the three runes, 5,000), Charge (a spiked wall then a
       monster within 1 s, 1,000), Descent (a rune then the stairs, twice the floor's
       bonus).
     - **Levels help, never score more**: a ball saver (2 s a level past the first, up to
       10), quests a little easier every second level, a fourth ball at level 8. On its
       own, 1 XP a floor gone down.
     - **Classic** is the old table, unchanged, with its old best. No prizes yet.
     - In the app the character's level is the delver's. The cabinet is called **Dungeon
       Delve** now, with crossed swords; its key stays `pinball`, and its earlier games
       count as Classic's.
     - Built: [dungeon-delve](https://github.com/MrJimmmySmitts/dungeon-delve) (0.1.0),
       pinned by its release tag (v0.1.0). The app's own Pinball rules and drawing are gone;
       `shelf/pinball` makes its games.
   - **5f. Arcane Supplies** (the Storefront), done. Decided 2026-12-08:
     - Its own repository, `arcane-supplies`: a magic shop kept for **a week** of seven
       90-second days, with an untimed evening between each. The week is one game; the
       score is the coin made over it.
     - **By day**, sell from the shelves, haggle, rush a crate (×1.5, here in 3 s) or turn
       a customer away. **In the evening**, change the shelves' wares, order crates for
       the morning, see the standings and the heat, and buy from the smuggler if they call.
     - **Wares**: eight lawful ones (6c to 35c) open by level, the phoenix feather also
       needing the guild's trust; two illicit ones (shadow dust, cursed relics) only from
       the smuggler. **Shelves**: 3, and one more at levels 3, 5 and 7.
     - **Three standings and the heat**: the guild, the townsfolk and the guard, 0 to 100
       from 50 (a sale +3, a walkout −6, a huff −2, turned away −1), set how often each
       comes and what they'll pay. Each illicit sale adds 10 heat (it cools 10
       overnight); a guard at the counter with the heat at 50 (30 if the guard thinks
       little of you) inspects: contraband is taken, the shop fined 25 a ware, guard
       standing −20. Guard standing at 0 shuts the shop and ends the week.
     - **Levels**: 1 XP a day traded and 1 for each faction at 75 or more at the end, up
       to level 7. Tuned with a bot: honest play rises with the level, and smuggling
       pays a little more on average for a much wider spread
       ([its design](https://github.com/MrJimmmySmitts/arcane-supplies/blob/main/docs/design.md)).
     - **Classic** is the old Storefront, unchanged, with its old best. No prizes yet.
     - In the app the character's level is the shopkeeper's. The cabinet is called
       **Arcane Supplies** now, with a crystal ball; its key stays `store`, and its
       earlier games count as Classic's.
     - Built: [arcane-supplies](https://github.com/MrJimmmySmitts/arcane-supplies) (0.1.0),
       pinned by its release tag (v0.1.0). The app's own Storefront rules and drawing
       (and so the app's `drawing` layer) are gone; `shelf/store` makes its games.
6. **The phone** (built): the Town Square, the Adventurer's Board and Side
   Quests on Android. The Calendar and the Coffers stayed off the phone while they were set
   aside on the desktop; both came to it on 2026-12-10 as tabs of their own, and the Quest
   Board the same day (six tabs: Town Square, Calendar, Coffers, Quest Board, Side Quests,
   Records), with all the desktop's panels do. Decided 2026-12-08:
   - **Three tabs: Town Square, Side Quests, Records** (they were Today, Tavern and
     Records).
   - **Town Square**: the character's level, today's journal and quick add, as the Today
     tab had, above the Adventurer's Board. Coin shows in the top bar, as in the desktop's
     title bar.
   - **The Adventurer's Board**: a Daily / Weekly / Challenges switch, as on the desktop.
     - *Daily*: today's daily tasks, held to complete, as now.
     - *Weekly*: the week's duties not yet done, each marked Today, its day, or Missed. Today's
       can be held, and (since 2026-12-13) a missed one too, after a warning: done late, it
       counts for the day it was missed. One missed at the end of a week stays
       into the next, until it is due again.
     - *Challenges*: today's challenges, held to complete, with a button that deals a new
       set (the same set as the desktop's, from the same day and reroll).
     - Done today stays at the foot, with Undo.
     - The phone remembers its view on its own, so the desktop's boards keep theirs.
   - **Coin on the phone**: each task shows the coin it pays, and completing one says so
     (`+60 XP · +🪙 6`).
   - **Side Quests**: the games as cards, each with its record and Play, as the Tavern's
     games were. The Taproom's takings, tiers and Collect leave the phone, as they left the
     desktop in phase 1; their ledger entries keep.
   - Steps, each a commit with tests: (6a) Side Quests and coin in the top bar (built:
     the Tavern tab is Side Quests, the Taproom's words are gone from the app, and the
     games' icons are with the arcade's words); (6b) coin on tasks and completions (built); (6c)
     the Town Square tab and the board's three views (built: the view is kept in the
     phone's own setting `phone.board.view`, and a new set of challenges syncs, as its
     reroll count is shared).

## 7. The Bounty Board (built 2026-12-11)

The task panel and Add tasks were two panels, and the board's switch hid two of its three
views at any time. They are one panel now, the **Bounty Board**, in three columns:

1. **Dailies / Weeklies / Monthlies / Yearlies**, a switch over one scrolling list (no
   pages), with a quick-add box on top. The choice is the setting `bounty.list`. (First
   since 2026-12-13; it was second. Monthlies and Yearlies since 2026-12-16.) Since
   2026-12-17 the Dailies are the mini window's (Duties today, Daily, Done today with
   Undo, the done ones read by `pocket.today.done_items`), so the two never disagree.
2. **The Main Quest or the challenges.** With a Main Quest (and the full version), its
   title, progress, the milestone it's on and that milestone's steps, ticked off where they are;
   a small switch peeks at the challenges. With none, today's challenges.
3. **Tools**: search and the filters (for this run only since 2026-12-17: kept between
   launches, a forgotten filter hid most of the dailies; the line over the list names
   them, with Clear filters), a new task, the routine
   survey (seven questions: every day, would like to, weekly, monthly, yearly, now and
   then, challenging), one question, and Start fresh.

The columns follow the board's own width: three from `THREE_COLUMNS` (two task cards
and the tools, about 670 px), two from `TWO_COLUMNS` (about 500 px), and the list alone
below that. Decided without the user's answer, as the recommended defaults: the switch
for the challenges, the list alone when small, and the phone stacked the same way.

Each panel is placed once at most (layout format 4), named by its kind. Any panel can be
taken away (**✕ Remove**) and put back (**Add panel**, which greys out those showing).
Format 4 stores the kinds the app had when it was saved (`seen`), so a panel taken away
stays away while one new to the app is still added. Older layouts keep the first of each
kind where it was (the first task board becomes the Bounty Board) and drop the copies and
the old Add tasks panel (`routine`), leaving its cells empty.

## 8. Folding panels, and the phone's order (2026-12-17)

The user's choices:

- **The phone's order:** the Character, the Bounty Board (with Done today), the Journal,
  then **At a glance** (Coming up, the latest note and the Coffers). Each section folds to
  its title with a tap on it, kept on the phone in `phone.square.folded`.
- **The board's list on the phone** shows `phone.board.limit` tasks (3, 5, 8, 12 or All;
  five at first, chosen on the Theme screen), then **Show all (N more)** and **Show
  fewer**. A search shows every task found; adding a task shows the whole list, so it's
  seen arriving.
- **On the desktop** every panel folds with the ▾ at the start of its banner, to a bar
  with its name; a click on the bar opens it. The panels below a folded one, in the
  columns it covers, move up by what it gave back (`square.fold.fold_places`); nothing
  moves sideways, empty cells stay empty, and a panel covering two columns rises only as
  far as both allow. Stacked panels close up the same way. Unlock Mode opens every panel
  while they're arranged and folds them again after. Folds are kept in `square.folded`,
  one set for the wide and narrow layouts alike, on this computer only.
- **Mini view's Tasks page** folds as the phone does: the Character to its level line
  (the arrow beside it), the Bounty Board (quick add, the switch, the rows and Done today)
  to its banner. Kept in `mini.folded`, the mini window's own. Its other pages are one
  panel each, filling the window, so they don't fold.
- **Mini view's list switch** (Daily to Challenges) keeps every label whole: when the
  five won't fit side by side, as at its narrowest, they wrap onto two rows (three and
  two), each row filling the width.
