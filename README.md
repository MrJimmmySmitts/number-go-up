# Number Go Up

RPG-style life task tracker, journal and note taker. Qt (PySide6) + SQLite, plus the
`cryptography` package for encrypting each profile's data.

The source is public to read, not open source: building, changing or handing out copies
of the app, or getting round its licence check, needs AlloWorld's written permission
(collaborators and testers have it).

© 2026 AlloWorld, all rights reserved: see the [end-user licence](LICENSE). It collects
nothing: see the [privacy policy](docs/privacy.md). Plans for the Play Store and desktop
installers are in [docs/distribution.md](docs/distribution.md).

## Install
Windows and Linux downloads (no Python needed), and how to build them:
[docs/install-desktop.md](docs/install-desktop.md). The Android app:
[docs/install-android.md](docs/install-android.md): a signed APK on each GitHub Release.
The iPhone app is a proof build for now, unsigned, built on GitHub's Macs by hand:
[docs/install-ios.md](docs/install-ios.md). So is the Mac app, for testers:
[docs/install-mac.md](docs/install-mac.md).
The Play Store is on hold; its checklist is ready in [docs/play-store.md](docs/play-store.md)
(the listing and graphics are in `packaging/play/`).

Troubleshooting: if 0.7.0 closes by itself on Linux (Wayland), start it with
`QT_QPA_PLATFORM=xcb`; later versions don't need it. See
[docs/install-desktop.md](docs/install-desktop.md#troubleshooting-it-closes-by-itself-on-linux).

## Run from source
Needs Python 3.11+ and:
```
python -m pip install -r requirements/app.txt
```
(from this folder: it installs `cryptography`, `PySide6-Essentials` and `qrcode`, and the
libraries from [alloworld-kits](https://github.com/MrJimmmySmitts/alloworld-kits), at the release pinned; it needs `git`)

Double-click `NumberGoUp.pyw`, or `pythonw NumberGoUp.pyw`, or `python -m numbergoup`.
The launcher only imports the `numbergoup` package beside it, so keep the two together.
If a package is missing, the app says which and how to install it.

## The Town Square
After you log in, the app opens on **The Town Square**, its home page: maximised the first
time, then on the monitor and as it last was (maximised, snapped to half the screen with
Windows' Snap or a Linux desktop's tiling, or wherever it was left). **Mini view** swaps it
for a small always-on-top window, on the same monitor, with a row of icons along its foot, one
page each: **Tasks** (the phone's Town Square, laid out and worded the same, as both read
`numbergoup/pocket`: your character and stats, quick add, the board's Daily / Weekly /
Monthly / Yearly / Challenges and Done today; the character and the board each fold, by
the arrow beside the level or a click on the board's banner, and stay folded in Mini
view), **Notes**, **Journal**, **Calendar** (Coming up), **Quests**
(the Quest Board) and **Coffers**. The last five are the Town Square's own panels in their
compact form, so they work the same in both; the full calendar opens in full view. A
quest clicked on **Quests** opens as its checklist right there, scrolled to the milestone
of the first step still to do, to tick off: **‹ Quests** (or Esc) goes back to the list,
and **⤢ Full page** opens the quest's full page, in full view. Narrow, the Quest Board
keeps **⚒ Craft** and puts Tome and Import in **More ▾**, so no button's words are
cut. A page the full version adds offers the unlock while it's locked. The page you
were on is remembered, and what you type is saved when you change page or leave. Its
**⤢ Full view** brings the full window back on the monitor Mini view is on, ⋮ pins it on
top, and its close button quits the app, as the full window's does. Mini view has a frame
of its own: drag its top bar to move it, and let it go near the left or right edge of a
monitor to dock it there (flush to the edge, as high as it was let go), anywhere else to
float it free; drag its sides or foot to resize it. Where it sits is remembered (on
Wayland the desktop places it, and it doesn't dock: apps can't place their own windows
there). The title bar shows your coin and
has Records, Unlock Mode, Settings (sound, volume, music, Theme, Animations, Magical Locks controls, Link a phone)
and Mini view; in a narrow window the buttons show only their symbols. A window under
1200 px wide, or not clearly wider than it's tall (snapped to half a screen), shows the
**two-column layout**, the Town Square's second layout: at first the wide one poured into
two columns, in order, and arranged in Unlock Mode on its own from then on (no panel is
wider than two columns there). Under 600 px the panels stack in one column and scroll.
Every panel **folds** to its title bar with the ▾ at the start of its banner: the panels
below it, in its columns, move up, and a click on the folded bar opens it again. Folds are
kept on this computer; Unlock Mode opens every panel while you arrange them. (The plan for the Town Square is in
[docs/town-square.md](docs/town-square.md).)

**Records** keeps every record in one place, on the computer and the phone alike, in
tabs. **Bests** has today's tasks done (with Undo, on the computer), then the **streaks** (days running with a
task, a journal bullet or a quest step; each task's streak in days and each weekly duty's
in weeks, a week counting once the duty is done in it), the **personal bests** (the best
day for XP and for tasks, the longest journal, tasks logged), the **Quest Board**'s records
(quests finished, milestones reached, steps done, the most steps in a day, and the quests
finished last) and the **Side Quests**' (each game's best at each variant, from the same
top 10 the game shows, with how many games were played, and won against the clock; the
Greenhouse keeps none). **Numbers** counts everything: the words you've written (how
many, how many different, the most in a day, your favourite word, the longest real word,
the one with the most vowels and the languages you write in, guessed from their scripts
and everyday words), when you get things done (early bird, night owl or day walker, your
favourite hour, your earliest and latest task, your busiest weekday), what you do **in
the app** (clicks and taps, with the most in a day, keys pressed on the computer, times
opened and minutes open, pages and windows opened) and the all-time
totals (days active, XP, journal bullets and notes, events, quest steps, money entries,
games and time played). **Charts** shows
the last 30 days, 12 months or all time as bars: tasks done, XP earned, XP by stat and
tasks by rarity (stacked), and journal words, and once the Coffers are used, income
against spending and each goal's savings as they grew. Every bar's tooltip says what's
in it (on the phone, tap a bar and it's written under the chart); all time goes by month, or by year past three years. Everything is worked out from what syncs, so both devices agree;
the words are counted again only once the writing changes. What's done in the app is
counted as it happens, only how many, never which key or what was clicked: each device
keeps a row a day of its own counts (saved every minute, before a sync and on closing),
which syncs, and the totals add every device's up. A total going past a mark is
celebrated too (clicks and keys from 1,000, minutes from 100). Counting is on until it's
turned off ("Count clicks, keys and time in the app", in Settings on the computer and More
on the phone): a shared setting, so off on one device is off on both, and what's been
counted is kept.
**Secrets** are things done that the app never mentions until you do them: each is
announced the moment it's found, in a pop-up that stays, with a shower of coins, and
Records lists every one, `???` until found. They're checked against what syncs (your
writing, when tasks and journal bullets were done, what's done in the app), a moment
after each change and every minute; one found stays found (a synced row named after
it), and one found on the other device comes in already found. Each pays a one-off
**100 XP and 25 coin**. (Charts comes later.)

The panels (Character, the Bounty Board, Journal, Notes, Side Quests, the Quest Board,
the Calendar and the Coffers) sit on a grid 4 columns wide; 4 rows fill the screen, and
the square scrolls when panels reach further down. The **Bounty Board** holds the tasks,
in three columns:

- **Dailies / Weeklies / Monthlies / Yearlies**, a switch over one scrolling list of cards:
  the day's tasks, the week's duties on their days, the month's tasks on their day of the
  month, or the year's on their dates. A task repeats one way at a time: right-click it ›
  **Schedule** for weekdays, **Every day**, **Monthly…** (a day of the month; a day a
  month lacks, such as the 31st, falls on its last day) or **Yearly…** (a date; 29
  February falls on the 28th in other years), or pick them in the new task window.
  Monthly and yearly tasks also show under Duties today on their day, and on the
  calendar. The Dailies are the mini window's: **Duties today**, then **Daily**, then
  **Done today** with **Undo**. Press and hold a card to complete it. A box above the
  list adds a task as you type it (Enter adds it, Common, its stats guessed from its words).
  Once every daily is done, **Also done today?** suggests a few more everyday things from
  the built-in list that aren't your tasks yet (never the weekly, monthly or yearly ones;
  the same on the computer and the phone,
  **🎲 Other ideas** for others): tick one off and it earns its XP and coin and joins your
  tasks, though not your dailies. A weekly duty that was missed (**MISSED FRI**) can still
  be held until it is next due, even into the next week: it asks first, then counts for
  the day it was missed, with its full XP and coin. Monthly and yearly tasks are done late
  the same way (**MISSED 20 NOV**), until they are next due; a date before one was
  scheduled was never due. Duties due later wait for their day.
- **The Main Quest**, if there is one: its title (a click opens it), a progress bar, the
  milestone it's on and that milestone's steps, each with an open ring to click when it's done
  (drawn like the task cards' rings). A small switch
  beside it peeks at today's **Challenges**, which fill the column when there's no Main
  Quest, with **⟳ New set** to roll them again.
- **The tools**: search (it switches to the Dailies), the category and rarity filters
  (they start afresh each launch; while one is on, the line over the list says so, with
  **Clear filters**),
  **＋ New task…** (the full window, with the search's words), **Routine survey**, **One
  question**, and **⟲ Start fresh…** at the bottom.

The columns follow the board's width: all three from about 670 px, the list and the
quest column from about 500 px, and only the list below that.

**Finishing a task** is built to feel good. As the hold fills there's a snap, then a
chime, a clink for each coin and ticks as the XP counts up, with more on top the rarer the
task: a shimmer, a harp run, a brass hit or a full fanfare. Tasks finished within three
minutes of each other climb a **combo**, each one a step higher up the scale (from three
in a row the chips say "combo ×3"). About one task in twenty is a **critical** and pays
double coin; which ones is worked out from the task and the day, so the phone and the
computer agree. The first task of the day gets a welcome, and finishing every task on
Daily tasks **clears the board** with a cascade, a celebration and a shower of coins.
Epic and Legendary tasks flash the screen (at Full Animations only).

**Streaks pay.** A task kept up day after day (the journal too) earns more XP and coin,
by its streak counting today: +10% at 3 days, +20% at 7, +30% at 14, +50% at 30, +75% at
60, +100% at 100 and +150% at 365, with no cap beyond. Each card shows its streak and
tier (▲12 +30%), and its tooltip the next tier. The coin bonus counts from 16 December 2026; coin
earned before stays as it was. **Breaking a record** pays a one-off 50 XP and 10 coin, once
a day for a record (a longest streak pays as it reaches a tier's days). That XP and a
secret's count towards the character level, not a stat.

**Nothing pays twice.** A task pays once a day by its title, so deleting it and making it
again (or a copy) logs it for nothing that day. A quest step pays once, ever, by its
quest's title, milestone and its own title: the first quest to tick it off claims it, so a
quest imported again, added from the Quest Tome again or copied ticks off for nothing, with
no milestone or quest bonus and no second prize box. Un-ticking and ticking a step of the
same quest takes its XP back and gives it again, as before. The claims are ledger entries,
so the phone and computer agree once synced.

**What's shown** depends on what was done, the same on the computer and the phone
(`wording/moments`): a task or a step is told where it was done (the chips, or a line on
the phone) with a few coins bursting out of it; a milestone, every daily done, a new record,
a level-up, a critical and Epic or Legendary loot pop up for a few seconds with more
coins; a whole quest finished pops up until it's put away. **Streaks** are celebrated as
they begin (the second day, or week for a weekly duty) and at 3, 7, 14, 30, 50, 100, 200,
365 days and on (a weekly duty at 4, 8, 12, 26, 52 weeks...): the day streak, the journal's,
the Quest Board's and the task's own. **Numbers going up** are celebrated at 10, 25, 50,
100, 250, 500, 1,000 and on: tasks done, quest steps done, quests finished, journal bullets,
words written and days active. A streak of 30 days or a total of 1,000 brings a shower of
coins; a year's streak or a total of 100,000 pops up until it's put away. More records
count as broken too: the longest journal and quest streaks, the most journal bullets and
the most quest steps in a day. A journal bullet is celebrated as a task is, on the phone
too. The coin is pixel art
(`data/coin.png`), drawn wherever coin shows: the title bar, the cards' chips, the
rows, toasts and tooltips, on both devices. In a burst the coins, a little smaller, spring
up, turn over and fall as they fade; at Reduced Animations one coin shows
and fades without moving, and with Animations off there are none. Opening a prize box, dealing new
challenges and being turned down have sounds of their own too. Every sound is made in code
when it's first needed, so there are no recordings to ship.

**Sound packs** play every effect in another voice, and are won by levelling up: Tavern
(bells, coins and brass) from the start, **Arcane** at level 5 (a ghostly octave above,
with echoes), **Forge** at level 10 (lower, ringing on an anvil) and **Chiptune** at
level 15 (crushed to an old console's few steps). The level-up celebration says when one
is won. Settings ▸ **Sound pack** picks one (those still to win show their level); on the
phone, a long press on the sound button moves to the next. The choice stays on the device.

The **Notes** panel holds the note being written, a title and bullets on paper in the
note's colour, with the saved notes beside it (under it when narrow). The bullets are
one text, so a selection runs across them as in any editor: drag, Shift-click or
Shift and the arrows, or Ctrl+A for the whole note; what's highlighted is what Ctrl+C
copies. **Tab** puts a bullet (or every bullet selected) one level under the one above,
up to three levels under the top, and the bullets under it move with it; **Shift+Tab**,
or Backspace at a bullet's start, brings it back out. Enter starts a bullet at the same
level (on an empty one, it comes out a level). Copied bullets keep their levels: other
apps get a Markdown list (`- Fruit`, then `  - apples`), and pasting into a note gives
bullets again, under the bullet the cursor is in; a list copied from elsewhere (with
`-`, `*`, `•` or numbers, indented by spaces or tabs) pastes as bullets too. Right-click
for Cut, Copy, Paste, Select all and Delete bullet. Levels are saved with the note,
sync, and show on the phone, which keeps them when a note is changed there. A version
from before levels shows the words and keeps them.

The **Journal** panel's bullets work the same way: the day is one text, selected, copied
and pasted across bullets, with **Tab** and **Shift+Tab** for levels (bullets copy
between the journal and notes with their levels). Each bullet is still saved as its own
entry a moment after typing stops: only the bullets that changed are saved. Only the top
bullets count towards the day's tier ("3 bullets + 2 under"). Right-click a bullet to add
it to the task catalogue, **move** it to another day, or **delete** it, the last two
taking the bullets under it too. The phone shows each bullet at its level, keeps it when
a bullet is changed there, and moves or deletes the bullets under one with it.

The **Calendar** panel shows what's **coming up**: the next two weeks' events and day
notes, under Today, Tomorrow, Mon 14 Dec and so on. **+ Event** adds one quickly (what, the
day, and a time such as 9:30 or 7pm, or none for all day). **Click an event** wherever it
shows (Coming up, here or in the mini window, the month's days, or the picked day) to open
it in the same window and change its title, day and time, or delete it (**Delete**, then
**Delete it**); right-click it for a quick delete and, on the full calendar, quick renaming,
retiming and moving. **Full calendar**, or a click on a note, opens the calendar in the
panels' place: a month of days, each showing its events
and notes ("+2 more" when there are many) and marks for the weekly duties still due (○),
the tasks done (✓) and the journal (✎). Click a day to see it whole at the side: add events
there, click one to change or delete it, and write **notes** on the day
(bullets of their own, apart from the journal: "bring the forms", "book the vet"), changed
with a double-click. The day's duties, tasks done and a link to its journal follow. Esc or
the way back returns to the Town Square. Events and notes sync with your phone like
everything else. A new profile has the Calendar and the Coffers wide just below the first
screen, and the Quest Board under them.

**The Coffers** are about growing your money. It opens on your **goals**: set one with
**New goal** (a name, a target and, if you like, a day to reach it by), and each shows its
bar, what's saved and what's left, and, with a day, how much a month reaches it in time.
**+ Add** on a goal puts money towards it; right-click one to change or delete it (deleting
frees what was put towards it). Below the goals is the month: what came in, what went
out, what went to goals, and what's **free to grow**, with **Send to goal** to put it
towards one, and **+ Income** and **+ Expense** for money in or out under a category (a new
category is planned at nothing). Small, it uses shorter words and leaves out the figures.

**Money ›** turns to the monthly plan and its money (and **‹ Goals** back). Under **Plan**, list what comes in each month (wages)
and what goes out (rent, groceries), each with its amount a month. **Month** shows what's
left (the month's income so far less its spending) and each category's bar against its
plan; pick a category and type an amount (and a note, if you like) to put money in or out,
on today or, for another month, its first day. **Entries** lists the month's money, newest
first; right-click one to change its amount, note, day or category, or delete it. Renaming
a category takes its entries along, in every month; deleting one keeps its entries, shown
as not in the plan. Amounts have two decimals and no currency, so it works in any. The
budget syncs with your phone like everything else. Small, it leaves out the totals and notes.

The **Quest Board** is for big jobs that take weeks: launching a coffee cart, an IT plan, a
move. A quest is an overall goal, its **milestones** on the way and their steps in order,
each step with details if you like (who to call, where to look). **⚒ Craft** opens **Quest
Craft**, where you draft one by hand: the goal and what it's for, then a card for each
milestone (its name, a day to reach it by if you like, and its steps), adding and removing
milestones and steps freely (Enter in a milestone's last step adds the next), with what's
still missing said as you go; **⚒ Craft it** adds it. **📜 Tome** opens the **Quest Tome**,
ready-made quests to add as your own (starting a side business, moving house, running a 5K,
an emergency fund, a language, decluttering, a big trip, and six general ones: launch
something, learn a skill, get fitter, save or pay off, make a big change, make something);
**Import** adds one from a **quest file** (`.quest.md`, a Markdown checklist: `# Title`,
`## Milestone`, `- [ ] Step`, details indented under it) or straight from an **HTML guide**.
Each quest shows its steps done, a bar and the next step; click it to open its page in the
panels' place, where you tick steps off (+15 XP each, +40 for reaching a milestone, and for
the whole quest +150 or 5 a step, whichever is more, counted in the character's level;
un-ticking takes it back), add steps with **+ Step**, right-click one to change it, keep
your own notes on it or delete it, **Export** it as a quest file, **⚒ Craft** it again to
reshape it (rename it, add or remove milestones and steps, move a step to another; what's
ticked stays ticked, and removing a ticked step, which takes its XP, asks first) and
**Delete** it. Esc or the way back returns to the Town Square. Import and Export open in
the folder last used for a quest file on this computer; the first time, in **Documents\Number
Go Up\Quests**, made then, so your quest files have a home.

Steps are ticked **in any order**, and a milestone is reached (◆) once all its steps are
done. Three things lock a step (🔒, its box greyed, its tooltip, or the line under it on the
phone, saying what to do first):

- a **milestone step** (◆, the milestone's checkpoint, such as "Name cleared") waits for the
  rest of its milestone;
- a **critical step** (‼) is done in order: it waits for the steps above it in its milestone;
- a **critical milestone** must be reached first: the milestones after it on its track stay
  sealed until then.

Right-click a step (on the phone, tap it) to tick **Milestone step** or **Critical**. A
milestone can have a day to reach it by, a **track** (one word, such as `cart` or `it`) and
be **critical**: right-click its heading. Each track is a road of its own: a critical
milestone seals only the later ones on its own track, so two tracks run side by side, and
when a quest's milestones have tracks, a picker shows one track at a time. Steps before a
quest's first milestone are in none. Web addresses in a step's details are links, opened in
the browser. In a quest file your notes are indented lines starting `> `, a milestone's
settings follow its name (`## M3 Find the trailer {critical, cart, due 2027-02-01}`), and a
step's marks start its words: `- [ ] Checkpoint: Trailer bought` (or `Milestone:`, or `!`
as older files have it) and `- [ ] Critical: Sign the lease`, or both.

One quest at a time can be the **Main Quest** (**☆ Make it the Main Quest** on its page, the
star on the phone): its current milestone's steps then lead the Bounty Board, and its next
step shows first on the phone's Town Square, with **Done** to tick it off there, so a big
job moves a step a day among the everyday ones. It's marked ⚔ on the Quest Board, syncs
with the phone, and stops being the Main Quest once it's finished. Its steps earn the
quest's XP but don't count towards the day streak; they keep a quest streak of their own
in Records.

Ticking a step off bursts a few coins out of it, with its XP. Reaching a milestone pops
up its name for a few seconds with a bigger burst; finishing the quest is celebrated with
a pop-up that stays until it's clicked and a shower of coins, and earns a trophy (🏆 on the Quest Board, counted under its title) and a
prize box for one of the games (once per quest, the same game on every device).
Quests sync with your phone, which has a Quest Board tab of its own; quest files are
imported on the computer.

Import reads an HTML guide itself; to keep a quest file beside one, run
`task quest:from-html -- "guide.html"`: it writes `guide.quest.md` there. A guide can carry its quest in a
`<script type="text/x-quest+markdown">` block (the `guide-quest` Claude skill adds one to
every guide it writes, and writes the quest file too); one without is read from its
headings and lists.

**Unlock Mode** covers the panels so they can be arranged: drag one to move it, and drag
its bottom-right corner or pick a size on it to resize it (the corner snaps to the nearest
size). Each panel is on the square once at most: **✕ Remove** takes one away, and **Add
panel** puts it back in the first free space (a panel already showing is greyed out there).
**Lock layout** saves the layout to the profile; **Reset layout** goes back to the default,
every panel showing. Layouts saved before the Bounty Board keep their first task board as
it, and drop the copies and the old Add tasks panel. Every panel can take every size, in grid cells (columns by rows), each shown
with a small picture in the size menu:

| Size | Cells |
|---|---|
| Small | 1 × 1 |
| Wide | 2 × 1 |
| Long | 1 × 2 |
| Banner | 4 × 1 |
| Square | 2 × 2 |

Dropping a panel on another makes them trade places, each keeping its size; anything still
in the way moves down, as it does when a panel grows. Once panels reach below the screen,
rows left wholly empty close up, and the spare row to drop into appears only while a panel
is being dragged. Panels one row tall or under 600 px wide show a compact version (no
search box, skills or saved-notes list, for example).

### Themes

A theme is two choices: a very dark, flat **background** (**Midnight**, Abyss, Deep
violet, Deep sea or Obsidian) and a **highlight** (**Gold**, Arcane, Moonlight,
Emerald or Ember). Every panel opens with a banner, its title on a band tinted with
the highlight over a line in it, and the buttons, bars and level ring are in the
highlight too. There are no gradients: depth comes from flat steps of tone (window,
panel, card). Settings ▸ **Theme…** picks them, showing each choice at once; Midnight
and Gold are the default. The theme belongs to the device: on the phone, the menu's
**Theme** screen picks its own background, highlight, Animations level and Magical Locks controls.

## Setting up your tasks: the routine survey
A new profile starts with no tasks. Instead it opens on the **routine survey**: seven questions
that help you recall your routine, asked one at a time.

| Question | What its answers become |
|---|---|
| What are the tasks that you do every day? | Due every day (Common) |
| What are some tasks that you would like to do every day? | Due every day (Uncommon: a little more XP while the habit forms) |
| What things do you like to get done every week? | Weekly duties, on the day you pick for each (Saturday if you don't) |
| What things come round once a month? | Monthly tasks, on the day of the month you pick for each (Uncommon) |
| What do you need to do once a year? | Yearly tasks, on the date you pick for each (Rare): renewals, check-ups, birthdays and anniversaries |
| What are things you like to do occasionally? | Unscheduled: search for them, and they're dealt as Challenges |
| What things do you find challenging to do? | Rare (more XP), pinned to Daily tasks |

Type an answer (Enter adds it), or pick from the **ideas**: 267 default tasks, about 50 for
each question and a dozen or more for the monthly and yearly ones
(`numbergoup/data/catalogue.txt`), covering the things most routines share, in as many
columns as the window's width fits. A weekly, monthly or yearly idea starts on its usual
day (the rent on the 1st, the tax return on 31 October, the flu jab on 1 April: yearly
dates follow the Australian year); anything else monthly or yearly starts on today's date,
so it's first due a month or a year from today. Each answer's button says when it's first
due (**Yearly on 16 Dec · first 16 Dec 2027**) and picks another day or date. A monthly or
yearly task made by the survey is due from tomorrow, so nothing falls due as it's added. A default task keeps its own rarity,
category and stats; anything typed gets the question's rarity, with its category and stats
guessed from the words. **Next** adds the page's answers as tasks.
**Skip for now**, at the bottom in the middle, keeps what's on the page and leaves the rest;
a profile with no tasks at all is then given a handful of starters, so there's something to
do.

**The spotlight tour** follows a new profile's survey, finished or skipped, once on each
computer. The window dims but for one part of it at a time, each panel the layout places
and then the coin, Records, Unlock Mode, Settings and Mini view, with a card beside it
saying what it's for. A panel below the fold is scrolled to. **Next ›** (→, Enter or Space)
and **‹ Back** (←) move along, **Skip tour** (Esc) leaves at any stop, and **Done** ends it
at the last. The hole glides from stop to stop at Full Animations and jumps at Reduced and
Off. **Settings › Take the tour** runs it again any time.
Magical Locks has a tour of its own the first time it's played, of its modes on sample
locks, on the computer and the phone. To test it again: press T while the Settings menu is
open, or tap the phone's Theme heading five times, and **Replay modes tour** shows.

The survey can be run again any time from the Bounty Board's tools, whole (**Routine
survey**) or one question at a time (**One question**), and it only ever adds what's new:
an answer you already have a task for is left as it is, and ideas you have are ticked. A
default task you once deleted comes back with its history. A profile made on the phone gets the starters, since the
phone has no survey yet.

**⟲ Start fresh**, at the bottom of the Bounty Board's tools, clears
every task (after a warning that says how many) and opens the survey, to make a new set. It works like deleting
each one: your level, stats, XP, coin, Records and journal stay, and linked phones clear
them at the next sync. Any default task can be picked again, with its history.

## Coin and Side Quests
Tasks are the work; coin and the games are the reward. Games never give XP or coin: only
real tasks do.

- **Coin.** Every finished task pays coin by its rarity: its XP divided by ten, rounded up
  (1 for Common up to 40 for Legendary), raised by its streak's tier (any bonus adds at
  least 1), shown on each card and in the title bar. Undoing a task takes it back. Records
  broken and secrets found pay one-off coin too. Tasks still give XP too, for your one character level.
- **Side Quests.** The games, as a panel of cards a page at a time (like the task boards),
  each with its record; the whole card is the button (a pointing hand, a › by the name, and
  a highlight on hover), and it fits the panel's height: Expeditions (once Snake), Magical Locks (once Minesweeper), The Forge (once Brick Breaker),
  Dungeon Delve (once Pinball), the Greenhouse (once the Garden Shed), Arcane Supplies (once the Storefront), The Princess' Tower and The Fortune Teller. They're being re-themed for the Town Square in turn
  (Expeditions, Magical Locks, The Forge, Dungeon Delve, the Greenhouse and Arcane
  Supplies). Your character level makes the games that grow (Expeditions and the forge) stronger, and helps in Dungeon Delve.
  **Expeditions** (once Snake) is ready: lead a party of adventurers in single file out
  into the wilderness. **Explore**, its main mode, is a roguelite with no borders: the
  world goes on in every way and gets harder each ring further out from the camp where a
  run starts. The party is your health, so running into something costs the adventurer at
  the back (turn away, or keep going to bash it), wolves, crows and goblin thieves take
  stragglers, and rations don't grow back, so keep moving. Besides rations there are
  berries and feasts, and pickups that help for a few seconds, their time shown under the
  view: a battle tonic (bumps are free and the party hits twice as hard), a shield (the
  next three blows or bumps are blocked) and a trinket (goblins and crows keep off).
  Further out, now and then a chunk is a handmade **landmark** (the standing stones, the
  abandoned camp, the goblin warren, the troll's lair) with a chest behind locked gates
  and the keys to reach it; a gate costs nothing to run into. **Classic** is the old
  snake game: steer with the arrow keys or WASD, pick up rations to grow, and don't hit
  the walls or yourselves. Each new ring reached and each chest opened earns a **prize
  box**: **Prizes** opens it into a cosmetic for the party (placeholder colours for now),
  shows the odds, and lets you wear what you own or buy one with the shards a duplicate
  turns into. It's a game of its own too, in
  [expeditions](https://github.com/MrJimmmySmitts/expeditions).
  **Magical Locks** (once Minesweeper) is ready too: a click opens a rune stone and a
  right-click seals a trap (on the phone, a tap and a press and hold), or pick Hold to open
  in Settings ▸ Magical Locks controls (the phone's Theme screen), where a click seals and a
  held click opens. Click a number to open the rest round it, and double-click a finished
  lock for another. **Compendium** says what every word, charm and rune means. After the
  Tutorial it opens at The Vault, until you pick another mode, The Hourglass or Classic, and
  in Classic a size: the trinket,
  padlock, coffer, chest, strongbox, door, vault, reliquary, sanctum, citadel, labyrinth or
  archive (the big ones solved a sector at a time; drag and turn the wheel to move and
  zoom, past the lock's edge until it's in the middle, with a gold rim where it ends; a lock
  that fits doesn't zoom; Map, or M, shows the whole lock to jump to a place); and a difficulty: Standard (five lives: a trap resets what isn't solved
  and the traps there are dealt again), Zen (no end of lives) or Hardcore (one trap and
  it stays shut); beat your best time in each. Paused, a click on the lock (or a tap)
  carries on. The first click always opens a safe
  patch, and no lock needs a guess. Twelve sizes, from the trinket up, all open from the start. Open from
  the start, a mode of its own, is **The Vault**, the Vault of the Ancients: a map of 81 walled zones, each with
  lives of its own, guardians, rune sectors and timed ones, and keys and relics
  hidden in it, played over many sessions. Every sector solved gives a charm (a special one
  three), used in one touch from the buttons under the lock (or the keys 1 to 4).
  **The Hourglass**, the third mode, is a run against the clock, outward from the middle with
  three lives, a charm or a bonus from each sector and an upgrade to pick at each level; each sector is also a shard, poured into
  the empty crystals of a **jewellery box** for a better start to the next run (it syncs). It's being tuned, so its runs aren't noted yet. Each device keeps its own vault in the profile
  (the relics found sync), and **Charms** and **Abandon vault** show beside its name. New to it?
  Each mode has a **tutorial**, first in its list of sizes: a practice lock that can't be lost, where a
  card says what each move did and why, with the stones it means ringed or glowing, and
  **Show me a move** lights the next one the numbers prove. On the computer, rest the pointer on
  a stone there, or on a figure over the lock, for what it is. **The Forge** (once Brick Breaker) too: move the paddle
  with the arrow keys or the mouse, serve with Enter, ↑ or a click, and clear two walls
  with three balls (that's its **Classic** mode; **Forge** is its main game). The forge
  makes each wall a blade: break ore and carbon to raise its quality and keep off slag,
  cracks and rust; the ball heats up away from the paddle, making every block count more,
  and ↓ or S quenches it. Your level makes the smith stronger, and each blade of Fine
  or better earns a prize box for The Forge. **Dungeon Delve** (once Pinball) too: ←
  and → (or Z and /) flip, hold ↓ or Enter to pull the plunger and let go to launch, and ↑
  nudges (too often and it tilts). In **Delve**, its main mode, the bumpers are monsters,
  the targets runes and the slingshots spiked walls; each floor's quest (slay so many
  monsters, light the runes, clear the lair, or make a given combo) opens the stairs at
  the top, and a ball dropped down them takes the party a floor deeper. Everything scores
  times the floor, and shots made one after another make named combos (Ambush, Smite,
  Warding, Charge, Descent). Your level helps without scoring more: a ball saver, easier
  quests, and a fourth ball at level 8. **Classic** is the old table, with Pinball's old
  best. It's a game of its own too, in
  [dungeon-delve](https://github.com/MrJimmmySmitts/dungeon-delve). The **Greenhouse**
  (once the Garden Shed, now a game of its own) opens full size and grows in real time: pick
  up seeds, water, feed or pest control from the Supplies bench and click pots to use it,
  and click a ripe plant to harvest it. Plants never die; neglected ones just stop growing.
  Your level is the gardener's: three stands to start, one more each level, and new seeds
  (beans, peppers, pumpkins) as you go. **Arcane Supplies** (once the Storefront) is a
  magic shop kept for a week of seven short days. By day, click the shelf with what the
  customer at the front wants to sell it, haggle for more (too much and they leave), rush
  a crate when a shelf runs dry, or turn them away. The mage guild, the townsfolk and the
  town guard each think better of the shop for good service, and come more and pay more
  for it. In the evening, choose what goes on the shelves, order crates for the morning,
  and decide whether to buy from the smuggler: illicit wares pay well but raise the heat,
  and a guard who finds them fines you. Your level opens more shelves and dearer wares.
  **Classic** is the old single day, with the Storefront's old best. It's a game of its
  own too, in [arcane-supplies](https://github.com/MrJimmmySmitts/arcane-supplies).
  **The Princess' Tower** is a tower defence game: the princess would rather not be
  rescued, so her baby dragons (Ember, Frost, Moss, Storm and Hoard, each with two upgrade
  paths) see off the knights walking the road to her door, thirty waves of them, on one of
  three grounds. Your level hatches Storm and Hoard and brings a little coin. It's a game of
  its own too, in [the-princess-tower](https://github.com/MrJimmmySmitts/the-princess-tower).
  **The Fortune Teller** is solitaire: Klondike, turning one card or three, and FreeCell,
  with a tarot deck's suits. Every deal can be won. Click a card to send it where it goes,
  or drag it; undo as far back as you like, ask for a hint, and let Finish tidy up at the
  end. The fastest win at each is kept, and your level opens new card backs. It's a game of
  its own too, in [the-fortune-teller](https://github.com/MrJimmmySmitts/the-fortune-teller).
  Clicking a card (or Enter on it) opens the game in place of the panels: Space pauses (so does switching away), Enter
  starts again once it's over, and Esc goes back. Best scores and times are kept and sync:
  each game keeps a top 10 at each variant (fastest wins, or highest scores), and a game that
  wins or places pops it up, the new game marked and any other variant's a pick away
  (`recordkit`, from alloworld-kits).
- **Legacy: the Taproom.** The Taproom's takings, upgrades and tiers are gone. What they
  earned and cost in older versions still counts in your coin.

Coin is never stored as a total: it's worked out from the logs and the games' **ledger**
(entries are only ever added; the one-off rewards are entries too, each named by what it
was for, so one synced twice pays once), so a phone and computer always agree once synced. A sync
between this version and an older phone app is refused until the phone is updated.

## The full version

Number Go Up is free to use for tasks, the journal, notes, the character and syncing.
A licence key, bought once, unlocks the **full version**: the Quest Board, the Coffers,
the Calendar and the eight games of Side Quests. Settings ▸ **Full version…** on the
desktop (or Full version in the phone's menu) is where the key is pasted.

- One key unlocks the profile on the computer and every linked phone: the key syncs
  with the profile, and each device checks it itself, offline.
- Until it's unlocked, those parts are **view only**: what's in them still shows, and
  can be scrolled, but nothing can be added or changed. Nothing is ever deleted.
- Keys are signed by the seller and checked against a public key in the app; no
  account, server or internet connection is involved. See
  [docs/licensing.md](docs/licensing.md) for how keys are made and sold.

## Stats
Every task trains one or more of six stats, each an area of daily life. Completing a task
shares its XP evenly between its stats (a 25 XP task with two stats gives 12 to one and 13
to the other), so the stats always add up to the XP earned from tasks, and each stat has its
own level, shown beside the character's (on the phone, under it). A new task gets its stats
guessed from its title; the new-task window's **Trains** row and the task menu's **Stats**
change them. Changing a task's stats leaves the XP it already earned where it was. The games
don't use the stats yet.

Each task card shows its stats' **emblems** in their colours (a dumbbell, a hammer, a heart,
a book, a sparkle, two people), with its category's picture in the corner; the phone's rows
show them at the right. On a tall panel the cards stack in rows, so more show a page.

| Stat | Covers |
|---|---|
| Strength (STR) | Exercise, movement and sport |
| Dexterity (DEX) | Chores, cooking, repairs, the garden and pets |
| Constitution (CON) | Sleep, food, water, medication and hygiene |
| Intelligence (INT) | Work, study, reading, admin and money |
| Wisdom (WIS) | Rest, mindfulness, journaling and hobbies |
| Charisma (CHA) | Friends, family, calls and kindness |

Before December 2026, XP was stored under a task's first stat only, so older completions
count towards that one. The stats are D&D's six attributes. For a while (schemas 8 to 14) they were
called Might, Vigour, Wits, Hearth, Spirit and Kinship, but the database always stored the
D&D names, so older profiles and synced phones need no rewriting. Schema 8 re-tagged built-in
tasks that fit a different stat better (`data/retag-v8.txt`), unless you had changed their
stats yourself. Schema 15 moved admin and money tasks from Hearth, which became Dexterity, to
Intelligence; a task you had put on another stat stays where it is, and past XP stays with
the stat that earned it.

## Profiles and encryption
Several people can use one computer, each with their own profile and password.

- Each profile has a random 256-bit data key that encrypts its database and backups with
  AES-256-GCM. The data key is stored in `keys.json`, sealed twice: under a key stretched
  from the password with scrypt (~128 MB), and under a key from the recovery code.
- The recovery code is shown once, when the profile is made. Either the password or the
  recovery code unlocks the profile; "Forgot password?" uses the code to set a new password.
- While a profile is open its database is decrypted in memory and written back, encrypted,
  after every change. A lock file stops the same profile opening twice.
- Profile names are not secret: they're listed in `profiles.json` for the picker.
- **Remember me** (`remember.py`), ticked on the unlock page, opens one profile on this
  device without its password: its data key (never the password) is kept by the
  operating system through `sealbox.device`, Windows' DPAPI (a file in `remembered/`,
  sealed to this Windows account and bound to the profile's id), the Secret Service on
  Linux or the login Keychain on a Mac (`keyring`), and the phone's Android Keystore (`ui_mobile/device_keys`, over
  `flet-secure-storage`). `remember-me` names the profile; neither syncs or travels with
  a copy. Where nothing protects secrets, the box isn't shown. Lock profile (Settings) or
  the phone's Lock, unticking it, or deleting the profile forget it. A kept key that's
  damaged, foreign, the wrong size or not the profile's is forgotten too, and the login
  says why; a profile already open elsewhere stays remembered. Changing the password
  keeps it (the data key doesn't change).
- With no profiles yet, the create screen offers to bring in data from before profiles:
  an unencrypted `numbergoup.db`, or Daybook's database. Nothing is copied unless the box
  is ticked. Once the encrypted copy is checked, the unencrypted copy and its backups
  are deleted; the app then offers to delete Daybook's own unencrypted files too (only
  its known files). Daybook's data is brought in once: a `daybook-imported` note in the
  data folder stops it being offered again.

Data folder: `%APPDATA%\NumberGoUp` on Windows (`NUMBERGOUP_DATA_DIR` overrides it):

```
profiles.json                 names and ids
profiles/<id>/keys.json       sealed data key
profiles/<id>/numbergoup.ngu  encrypted database
profiles/<id>/backups/        encrypted daily backups (last 7)
remember-me                   the profile Remember me opens (its id)
remembered/<id>.dpapi         its data key, sealed by Windows to this account
sounds/                       generated sound effects, shared
```

## Check
The checks are tasks in `Taskfile.yml`, run with [Task](https://taskfile.dev) (`task --list`
shows them all); `AGENTS.md` says how the work is done here: the code and testing
standards, the workflow and the audit. The tools are pinned in `requirements/dev.txt`, and
the builds' in `build-desktop.txt` and `build-android.txt`: `task setup` installs them all, from the repository's root (with the libraries at their pinned
release; `task setup:kits` installs them editable from a copy of alloworld-kits beside
this repository instead, to change a library and the app together). GitHub Actions
(`.github/workflows/checks.yml`) runs one job on a pull request, on Linux: `task ci:lint`,
then `task cov` (every test under coverage); a draft or a docs-only change runs nothing,
and a merge doesn't run it again. Every Monday, and by hand, it also runs `task ci:test`
on Linux, Windows and macOS (with the frame budgets) and `task ci:security` (known CVEs).

```
task check              # before every commit: lint, types, references, dead code, every test
task test:unit          # the quick tests; task test:integration for phone and computer together
task cov                # the tests under coverage, with branches
task audit              # every audit check, into .audit/report.md
task audit:security     # known CVEs (pip-audit) and unsafe code patterns (bandit)
task shots              # screenshots of every screen, in two themes
```
The code follows PEP 8 strictly, through ruff (lines and docstrings up to 99 characters, Google-style docstrings on everything public); `pyproject.toml` has the rules. mypy checks the tests as strictly as the app. Coverage counts branches too. Every file uses LF line endings, which `.gitattributes` enforces.

### Running the checks on Linux

CI runs the tests on Ubuntu as well as Windows, so the checks and the audit run on Linux as
they are. You need Python 3.12 (3.11 at least), git, [Task](https://taskfile.dev/installation/)
and an internet connection: the libraries and games install from their public GitHub tags, and
the CVE check (pip-audit) asks the vulnerability databases. Nothing needs signing in.

```sh
git clone https://github.com/MrJimmmySmitts/number-go-up.git && cd number-go-up
sh tools/install_linux_qt_libs.sh        # once: the system libraries Qt needs (apt-get, sudo)
python3.12 -m venv .venv && . .venv/bin/activate
task setup                               # the app, the tests, the audit and the builds, pinned,
                                         # and the commit hook (.githooks/: lint and types)
task check                               # every gate CI runs, then every test
task audit                               # every audit check, into .audit/report.md
```

- Work in the venv: the tasks call `python`, which many systems only have inside one.
  Without it, name the interpreter: `task audit PYTHON=python3`.
- `tools/install_linux_qt_libs.sh` is for Ubuntu and Debian. On another distribution,
  install the same libraries (listed in the script) with its own package manager.
- The tests run Qt offscreen and play no sounds, so they need no desktop: SSH is fine.
- The perf check's frame times have loose budgets, but a very slow machine may still go
  over them. On a Mac the times are shown but never fail (`times_count` in
  `tools/bench_frames.py`): GitHub's Mac runners stall the odd frame by more than any
  budget allows, and Linux and Windows check the phone's drawing. The sizes sent are
  exact, the same on every machine, and count everywhere.
- The Android build (`task build:android`, `task phone`) isn't part of the checks.

`tests/fixtures/` holds earlier releases (Daybook v5, v6, Number Go Up v1); the upgrade tests use them to build old databases. Don't edit them. `tests/checks.py`, `tests/qt_fakes.py` and `tests/phone_fakes.py` are shared helpers, not tests themselves. A window's parts are typed `X | None` until it's built, so tests reach for them with `present(...)` from `checks.py`, which fails the test clearly if the part isn't there.

## Layout of the `numbergoup` package
One module per concern, in layers. A module imports only from lower layers (or from its own
package); `tests/test_architecture.py` enforces this, plus no import cycles and no use of
another module's private names.

| Layer | Package / module | What's in it |
| --- | --- | --- |
| 0 | `domain/` | Records and rules, one module per concept: `constants`, `errors`, `text`, `skills` (the six stats, guessing them from a title, sharing XP between them), `rarity`, `streaks` (runs of days, and of weeks for weekly duties, and the streak tiers' bonus), `rewards` (the one-off rewards for records and secrets, kept in the ledger by key), `milestones` (the marks a streak or a total is celebrated at, and how big), `fanfare` (what a change is celebrated for: streaks and totals reaching a mark, records broken), `words` (words written: the favourite, the longest real word, the most vowels, the languages), `hours` (when tasks get done: early bird or night owl, the favourite hour), `charts` (Records' charts as numbers: the periods, the day, month or year buckets, sums and running totals, round axis tops), `usage` (the counters of what's done in the app, read safely from a synced row, added up), `secrets` (every secret: its name, what finds it, its check over the facts), `journal` (a day's bullets, at levels, and its tier from the top ones), `categories`, `schedule` (weekly duties' days), `dated` (monthly and yearly tasks: their dates, periods and names), `duties` (which duties a weekly, monthly or yearly list shows, and which are done), `tasks`, `routine` (the routine survey's questions, and the day a monthly or yearly answer starts on), `progress` (what a change earned, with criticals, the day's first task and a cleared board), `combo` (tasks finished close together climbing a scale), `notes` (a note's colour and bullets, and their levels, kept in each bullet as leading tabs), `outline` (bullets at levels, for notes and the journal: the levels' rules, a bullet's branch, a bullet as a line), `outline_text` (bullets as a Markdown list to copy out, and pasted lists read back as bullets), `outline_matching` (which saved bullets an edited outline's lines are, so saving changes only what changed), `events` (calendar events, and typed times), `calendar` (a month's dates, what's on a day, naming days from today), `day_notes` (bullets on a calendar day), `money` (typed amounts, kept in cents), `budget` (categories, entries, a month against the plan), `goals` (savings goals, money put towards them, a month's growth), `quest_board` (quests, their milestones (stages) and steps, what locks a step (a milestone step, a critical step, a critical milestone sealing the later ones on its track), the XP they earn), `quest_stages` (a milestone's day, track and whether it's critical, kept as checked JSON), `quest_file` (quest files: reading, checking and writing the Markdown), `quest_guide` (an HTML guide read as a quest: its quest block, or its headings and lists), `quest_claims` (which quest a step's XP belongs to, so a copy can't pay twice), `quest_records` (the Quest Board's records: quests finished, milestones reached, steps done, the best day and the quest streak), `quest_craft` (Quest Craft's draft: a goal, its milestones and their steps, checked, and a quest on the board made a draft to reshape), `window_place` (where a window sits on which monitor, kept relative to it, and Mini view docking left, right or free), `clock` (change stamps for sync), `settings` (which settings sync), `about` (the version and what About says; must match `pyproject.toml`) |
| 1 | `catalogue` | Loads the default tasks (the routine survey's ideas, with a weekly one's usual day, a monthly one's day of the month and a yearly one's date) from `data/catalogue.txt` (edit tasks there, not in code) |
| 1 | `quest_tome` | The Quest Tome's ready-made quests, read from the quest files in `data/quests/` (add or edit them there) |
| 1 | `palette` | The themes (five backgrounds by five highlights, as sketchkit's `Palette`), rarity, stat and note colours, shared by the UI and tools |
| 1 | `emblems` | The stats' emblems, drawn with any sketchkit `Sketch`, so the desktop's cards and the phone's rows show the same pictures |
| 1 | `square/` | The Town Square's layout (no toolkit): `layout` (the grid, four columns or a narrow window's two, sizes, kinds of panel, named placements, the default), `arrange` (moving, resizing, taking a panel away and putting it back, and pouring a layout into two columns), `stored` (saving it, with the panels seen so one taken away stays away, and reading older formats), `fold` (folded panels: kept, checked when read, and where the panels go when some are) |
| 1 | `games/` | The games' rules (no toolkit): `ledger` (entries), `coin` (with criticals, worked out from the task and the day), `taproom` (the coin an older version's Taproom left in the ledger), `cabinets` (the eight games), `arcade/` (`scores`: finished games, best scores, each variant's top 10 (a `recordkit` board); `variants`: the classic's key; `player`: what a player brings to a game, their level and what's worn), `prizes/` (`catalogue`: the cosmetics, odds and shards; `collection`: boxes, cosmetics, shards and what's worn, worked out from the ledger); the games are built on the `arcadekit` library, Snake is Expeditions' own game (`expeditions`), Pinball is Dungeon Delve's (`dungeondelve`), the Storefront is Arcane Supplies' (`arcanesupplies`), The Forge (once Brick Breaker) is its own game (`theforge`), the Greenhouse is its own (`greenhouse`), and so is Magical Locks (`magicallocks`, once Minesweeper) |
| 1 | `sealing` | The app's sealed format (magic bytes, recovery-key label) for the `sealbox` library, which does the encryption |
| 1 | `licensing` | The full version: its licence keys' style (sealbox's `licence`), the `Feature`s it unlocks, checking a key against `data/licence-public.key`, blocked serials |
| 1 | `motion` | The Animations levels (Full, Reduced, Off) and the motion tokens: how long an animation runs at each level, and whether it may move |
| 1 | `pictures` | The app's own pixel art in `data/` (no toolkit): the coin, drawn wherever coin shows, and Magical Locks' icon |
| 2 | `coin_burst` | The coin burst for both UIs (no toolkit): how big a coin is drawn, and where each coin flies, turns and fades |
| 2 | `design` | The design system's tokens (Material 3's rules, [docs/design.md](docs/design.md)): spacing, type scale, corners, window size classes, colour roles and WCAG contrast |
| 2 | `storage/` | `database` (the core: plain or encrypted, `connection`, `transaction()`, backups), `schema` (schema v22: its tables and columns), `upgrade` (opening a database at it: a new one, or migrating one from any earlier version), `retag` (moving built-in tasks onto the new stats), `stamps` (uids, change stamps and tombstones, for sync), `legacy` (Daybook's data and JSON file), `old_data` (data from before profiles: found without copying, brought into the first profile only when asked, once; Daybook's files deleted if the person agrees), `files`, `lock` (the OS lock that keeps a profile open in one window), and one store per area: `journal`, `tasks`, `logs`, `notes`, `events` and `day_notes` (the calendar's), `budget` (its categories and entries), `goals` (savings goals and what's put towards them), `quest_board` (the Quest Board's quests and steps), `settings`, `ledger` (the games), `tallies` (what Records' Numbers count from: your own writing, when tasks were logged, the totals; read only), `chart_rows` (what Records' charts add up: XP, tasks, journal writing and money, by day; read only), `usage` (what's done in the app: a row a day per device, named `<device>@<day>`), `secrets` (the secrets found: a row each, named `secret-<key>`), `vaults` (Magical Locks' Vaults of the Ancients in play, by mode: this device's, never synced) |
| 3 | `sync/` | Merging two copies of a profile: `changes` (rows as plain data, read since a stamp), `merge` (newest stamp wins, tombstones), `peers` (linked devices and how far each has synced); over Wi-Fi: `channel` (sealed messages), `handshake`, `session`, `pairing` (one-time codes, invites), `listener` (a computer's port, one connection at a time, holding a one-time code), `server` (the desktop), `client` (the phone), `receiver` (the computer taking a profile made on a phone), `discovery` (UDP) |
| 4 | `profiles` | `ProfileStore`: create, unlock, recover, change password, delete, import, locking; opening with a data key |
| 5 | `remember` | Remember me: one profile opened on this device without its password, its key kept by the OS (`sealbox.device`); bad keys forgotten with a reason |
| 4 | `service/` | One service per area: `journal`, `tasks`, `rewards` (paying the one-off rewards, and adding them up), `routine` (the routine survey, and taking one default task as yours), `challenges`, `suggestions` (once the dailies are done: default tasks to do too, dealt for the day), `notes`, `calendar` (each day's events and notes, duties due, tasks done and journal; what's coming up; adding events and notes), `budget` (the plan, money in and out, a month), `goals` (setting goals, putting money towards them, a month's growth), `quest_board` (quests crafted, reshaped or imported, steps ticked off), `progress` (the character level from tasks and quests, records, what a change earned), `numbers` (Records' Numbers: the words written, when tasks get done, the app, the totals; the words' numbers kept until the writing changes), `charts` (Records' Charts: what's been done, earned, written and saved, over a period), `usage` (counting what's done in the app in memory, saving it in batches, milestones), `secrets` (finding secrets newly met and keeping them; the writing's checked only once it changes), `coin` (the balance, from tasks done and the old Taproom's ledger), `arcade` (finished games, best scores, the level games are made with), `shed` (the Greenhouse, over its own `greenhouse` package: its entries in the ledger, the character's level as the gardener's), `prizes` (earning boxes by playing or finishing a quest, opening them, buying and wearing cosmetics), `vaults` (Magical Locks' vaults in play on this device, and the relics found, noted in the ledger under `locks`, which syncs), `glass` (The Hourglass's shards and crystals, in the ledger), `locks_tour` (when Magical Locks' tour of its modes is due), sharing a `hub` (clock, change notifications, preferences). `book.Book` builds them: `book.journal`, `book.tasks`, ..., and `merge`s a linked device's changes; `replica` makes a `Book` one end of a sync; `turned_away` (unlinked phones: turned away, listed, let sync again); `licence` (the full version: the key kept as a shared setting, what's unlocked) |
| 4 | `sound/` | Generated effect WAVs, volume, `SoundPlayer` (with the combo), and `DesktopOutput` (the phone plugs in its own output); `synth` (notes, noise, sweeps, brass and the mixer), `effects` (each moment's sound, and a task's layered completion by rarity, combo step, critical and first of the day), `packs` (the sound packs: the levels they're won at, and each one's voice) |
| 5 | `music` | The town theme: `MusicPlayer`, its quiet volume curve and ceiling, and its outputs (`WindowsMusic` over MCI, `MacMusic` over `afplay`, `CommandMusic` over `mpg123` or `ffplay`) |
| 5 | `wording/` | Words and icons shared by both UIs (no toolkit): `coin` (amounts with the coin sign, and splitting words at it so each UI draws the coin's picture there), `moments` (how something done is shown: inline, a brief pop-up or a lasting one, its words and its coins), `late` (the warning before a missed duty is done late), `arcade` (with the games that have a picture of their own) (the games' icons, finished games, records; times are arcadeshell's `clock_text`), `prizes` (the Prizes window's words and rows), `budget` (goals, growth, a month's lines and entries), `quest_board` (a quest's progress, next step and milestones, Quest Craft's words, finding links in details), `tips` (the Tooltips levels), `licence` (the full version: what it adds, a locked part's line), `records` (what Records says: its sections' tiles and lines, a streak's words), `numbers` (Records' Numbers tab: its tiles, and the tabs' names), `charts` (Records' charts: titles, the periods, bar labels and tooltips), `chart_colours` (each chart's series' colours: the stats' and rarities' own), `secrets` (Records' Secrets tab: what found each, or `???`), `tour` (the spotlight tour's stops and their words) |
| 6 | `pocket/` | The pocket view, the phone's Town Square and the desktop's mini window, as plain data (no toolkit): `today` (the character and today), `board` (the Bounty Board's Weeklies, Monthlies, Yearlies and Challenges, as plain rows), `words` (what both say: the rows' second line, the summary, the empty boards), `records` (the phone's Records screen, Bests, Numbers and Secrets, in sections), `glance` (the Town Square's widgets: Coming up, the latest note and the Coffers this month), `square` (the phone's Town Square: its sections, which are folded, and the board list's limit) |
| 7 | `shelf/` | The built games, for both UIs (no toolkit): one arcadeshell `GameSpec` per game (`snake` (Expeditions' spec in Snake's cabinet, with the character's level, what's worn as the outfit and the prize boxes; Explore keeps the levels' key), `mines` (Magical Locks' spec in Minesweeper's cabinet, and where it opens next: The Vault, once a lesson's done), `locks_controls` (its Controls setting, Standard or Hold to open, kept on each device), `bricks` (The Forge's spec in Brick Breaker's old cabinet, with the character's level, what's worn and the prize boxes), `pinball` (Dungeon Delve's spec in Pinball's cabinet, with the character's level as the delver's; its old games count as Classic's), `store` (Arcane Supplies' spec in the Storefront's cabinet, wide, and `PHONE` upright, with the character's level as the shopkeeper's; its old games count as Classic's), `tower` (The Princess' Tower's spec in its own cabinet, wide, and `PHONE` upright, with the character's level as the princess's), `fortune` (The Fortune Teller's spec in its own cabinet, wide, and `PHONE` upright, with the character's level, which opens card backs, and the back picked, kept on each device), with the keys and the phone's touches and help), `named` (a spec's key, name, icon and clock, from its cabinet), `vaults` (Magical Locks' `VaultKeeping` over the profile: a vault read and checked, written when something lasting happens, every 30 seconds, and when the game is left); `SHELF` (the desktop's), `PHONE_SHELF` (the shop, the tower and the cards upright), `OWN_PAGES` (the Greenhouse), `cabinet_of`; `records` (each game's best at each variant, from its top 10, and how many were played and won, for Records) |
| 8 | `ui_qt/` | The Qt (PySide6) UI: `style`, `field_style` (fields, drop-downs and dialogs, on the theme's own backgrounds), `app_icon` (the window and taskbar icon), `display` (what the display system allows: under Wayland, no window opacity or pinning on top), `placement` (reading and restoring a window's place on a monitor), `host` (the small interfaces components get instead of `MainWindow`), `widgets/` (one widget per module, such as `elided`, a one-line label cut short, `coins`, the coin burst, `bar_chart`, Records' bar charts with a tooltip on every bar, `row_list`, a scrolling column of rows, `view_switch`, a row of choices, wrapping onto more rows when its labels won't fit, `ring_button`, an open ring clicked when a step is done, and `tip`, the themed tooltips), `character`, `stat_levels` (the stats' levels on the character sheet), `start_fresh` (clearing every task after a warning, then the survey), `gallery/` (`task_card` (a tile of the stats' emblems beside the task), `card_grid` (an even grid of cards filling its width, paged when they overflow; Side Quests uses it), `dots`), `bounty/` (the Bounty Board: `board` (its three columns, by width), `task_list` (Dailies / Weeklies / Monthlies / Yearlies and quick add), `quest_column` (the Main Quest's stage and steps, or the challenges), `suggestions` (Also done today?, once the dailies are done), `tools` (search, filters, new task, the survey, Start fresh)), `editors/` (`outline_editor` (bullets as one text, for notes and the journal: selecting across bullets, Tab and Shift+Tab for levels, copying and pasting with levels), `journal_outline` (the journal's: saved bullet by bullet as typing stops, and each bullet's menu), `journal_panel`, `notes_panel`), `routine/` (`answers` (each with its weekday, or its monthly day or yearly date), `survey` (the page)), `hold`, `pictures` (the app's pictures as pixmaps, and the coin drawn in rich text: labels, chips and tooltips), `rewards` (the chips, sparks, coins and toasts of something done), `task_menu`, `phone_link` (the sync listener and pairing codes), `profile_taker` (taking a profile made on a phone), `runner` (database work on the UI thread), `smoke` (the window part of the smoke test), `windows/` (`login` (with Remember me; `login_card` its building blocks), `records` (every record in one place; `records_parts` its tiles and rows, `records_charts` its Charts tab), `mini` (the window: its top bar, pages and icon bar, and where it sits), `mini_frame` (its own frame: dragged by the top bar, resized by its edges), `mini_tabs` (the icon bar), `mini_tasks` (the Tasks page: the phone's Town Square, its character and board folding), `mini_rows`, `mini_pages` (the other pages: the panels in compact form, and the host they use there) and `mini_parts` (with `FoldHeading`, a banner that folds its section), `link_window` ("Link a phone"), `new_task_dialog`, `dated_picker` (a monthly day or a yearly date)), `quests/` (`card`, `panel`: Side Quests), `calendar/` (`panel` (Coming up, with + Event and Full calendar), `upcoming` (the next two weeks by day), `event_dialog` (adding an event quickly, or changing or deleting one), `event_edit` (opening an event from wherever it shows, and its right-click menu), `page` (the full calendar, in the panels' place), `board` and `day_cell` (the month and its days), `agenda` (the picked day: its events, then the routine), `notes` (the day's notes)), `budget/` (`panel` (Goals and Money), `goals` (the goals view), `goal_card`, `goal_dialog`, `growth` (the month's growth and free to grow), `money_dialog` (quick income and expense), `money` (the month, entries and plan), `rows` (a category's line, an entry, a planned category), `month`, `entries`, `plan`), `quest_board/` (`panel` (the quests, Craft, Tome and Import, More when narrow), `checklist` (a quest's milestones and steps to tick in the panel itself: the mini window's), `quest_row`, `page` (a quest's milestones and steps, in the panels' place), `step_row`, `marks` (a step's Milestone step and Critical ticks in its menu), `dialogs` (a step, a milestone's day, track and whether it's critical), `tome` (the Quest Tome's window), `craft` (Quest Craft's window), `craft_parts` (its milestone cards and step lines), `files` (importing and exporting quest files, starting in the Quests folder, then the last one used)), `arcade/` (`keeper` (arcadeshell's game host over the book: variants, records, finished games, prize boxes, Magical Locks' vaults), `page` (arcadeshell's game page, with the way back, Prizes, and Magical Locks' Compendium, Charms and Abandon vault), `prizes` (a game's Prizes window), `locks_tour` (Magical Locks' tour of its modes), `locks_tips` (its tooltips, on the page all the games share)), `shed/` (`page`: the Greenhouse's own panel, with the way back), `square/` (`title_bar` (with the coin and Add panel), `settings_menu` (with Take the tour, which is arcadeshell's), `hidden_action` (a menu's action shown by a key, for testing), `grid` (placing and scrolling the panels, folded ones too, and asking for the layout its shape calls for), `slot`, `fold_bar` (a panel's fold arrow, and the bar it folds to), `size_icon` and `arranger` for Unlock Mode, `music_controls` (Settings' music switch and slider), `motion_menu`, `pack_menu`, `tips_menu` and `controls_menu` (Settings' Animations, Sound pack, Tooltips and Magical Locks controls)), `tips` (the Tooltips level, and taking out the flavour at Useful only), `main_window/` (the main window's parts: what it holds (`panels`, `pages`, `layout`, `phones`, `status`, `days`, `completion`, `frame`, `window_slot`, `counting` (clicks, keys, minutes and windows, counted from the application's events)) and what it is made of (`refreshing`, `unlocking`, `navigation`, `task_actions`, `side_windows`, `touring` (starting the spotlight tour and gathering its stops))), `app` (the main window, The Town Square, put together from them), `main` (start-up); `licence/` (`dialog`: the Full version window, `locks`: which panels it unlocks, `view_only`: holding back clicks in a locked panel) |
| 8 | `ui_mobile/` | The Android (Flet) UI: `companion` (profiles, pairing, syncing, coin and the games' records, no Flet; joined from `companion_parts/`: `open_profile`, `linking`, `everyday`, `games`, `vaults` (Magical Locks' vaults on this phone, and the relics), `diary` (the Calendar's), `purse` (the Coffers'), `quest_log` (the Quest Board's), `licensing` (the full version's), `writing` (the Journal's and the notes')), `autosync` (syncing by itself, no Flet), `quests` (what the screens show, no Flet), `paths`, `device_keys` (Remember me's key in the Android Keystore, over `flet-secure-storage`), and `views/` (the Flet screens: `app` (joined from `app_parts/`: `core`, `screens`, `syncing`, `sound`, `counting` (taps, screens and minutes, counted as Flet's events pass)), `host`, `places` (the screens' places and the five tabs holding them), `tab_group` (a tab's screens and the switch between them), `sync_mark` (the top bar's sync button: turning, a tick, or a warning, instead of pop-ups), `row_motion` (`Fresh`: a row added or changed arrives lit, one deleted fades and slides away), `gain_float` (a task's XP and coin rising off it), `login_view`, `create_view`, `link_view` and `give_view` (over `code_entry`: typing a computer's code), `square_view` (the Town Square), `character_card` (its Character card), `fold_view` (the fold rows and banners, and Show all), `glance_view` (its widgets), `journal_view` (the Journal: any day's bullets at their levels, its tier, and each bullet's menu), `notes_view` (the notes as cards, and one note to write in), `board_view` (its board's switches and badges), `calendar_view` (the Calendar: Coming up and the month), `calendar_month` (the month's grid and its picked day), `event_form`, `budget_view` (the Coffers: Goals and Money), `goals_view`, `money_view` (the month, entries and plan), `budget_forms`, `quest_board_view` (the Quest Board: the quests, and one quest's steps to tick), `quest_forms` (a step and its marks, a milestone's day, track and whether it's critical), `quest_craft_view` (Quest Craft), `main_quest_card` (the Main Quest's milestone and its steps on the Town Square), `quest_tome_view` (the Quest Tome), `forms` (pop-up forms and the day picker), `quests_view` (Side Quests), `game_view` (arcadeshell's game screen, with a `PhoneKeeper`: the companion as its host, Prizes, and Magical Locks' vaults, Compendium, Charms and Abandon vault), `prizes_view` (a game's Prizes pop-up), `shed_view` (the Greenhouse's own screen, over the companion), `licence_view` (the Full version screen, and a locked tab's banner), `records_view` (Bests, Numbers, Charts and Secrets), `bar_chart` (a chart of Records' on a canvas, a tapped bar saying what's in it), `hold`, `pictures` (the coin in a line of words, the games' pictures), `moments` (the sound, message and coins for something done), `suggestions_view` (Also done today?, once the dailies are done), `steady_rows` (a scrolling list's rows, kept across redraws so only what changed is sent), `emblems` (the stats' emblems on a small canvas, and the stats' levels), `sound_output`) |
| 9 | `smoke` | `--smoke-test`: checks an installed copy works (a throwaway profile, the main window off screen; its Qt part is `ui_qt/smoke`) |
| 10 | `main` | Start-up: check the packages are installed, then open the Qt UI (or run the smoke test) |

### Libraries ([alloworld-kits](https://github.com/MrJimmmySmitts/alloworld-kits))
Code meant for other projects too lives in its own repository, [alloworld-kits](https://github.com/MrJimmmySmitts/alloworld-kits), one package per
folder, each with its own `pyproject.toml`, README and tests, importing nothing from any
app (its own tests check). They moved there from `libs/` on 2026-12-08, with their history:

| Library | What's in it | Needs |
| --- | --- | --- |
| `arcadekit` | A 2D arcade game core: `core` (`ArcadeGame`: fixed steps, seeded randomness, replays; `Stepper`), `vector`, `collide` (a ball against walls, boxes and posts), `flipper`, `growth` (stats raised in turn by level) | nothing |
| `sketchkit` | Drawing in a game's units: `sketch` (the `Sketch` interface, points), `fit`, `palette`, `camera`; back ends `qt` (`QtSketch`) and `flet` (`CanvasSketch`, marks, and the `ShapeCache` that sends only what changed) | PySide6 or Flet, for a back end |
| `sealbox` | Envelope encryption: `seal` (AES-256-GCM in an app's `Format`, `Sealer`, HKDF), `keys` (`KeyFile`: a data key under a password and a recovery code), `licence` (licence keys signed with Ed25519, checked offline), `device` (secrets kept by the OS: DPAPI, the Secret Service) | `cryptography` (`keyring` on Linux) |
| `savekit` | A game's save file: `place` (the save folder on each platform), `jsonfile` (read within a size, written whole, a damaged file put aside), `check` (checking what's read, `DamagedError`) | nothing |
| `recordkit` | A game's records, a top 10 for each of its boards: `entry` (one finished game), `ranking` (fastest win or highest score), `board` (a top 10, and where a new game would place), `book` (every board, as it goes in a save), `words` (a time, a score, a place, a date as read) | savekit |
| `arcadeshell` | A game's screens round an `arcadekit` game: `spec` (`GameSpec`: one game for the desktop and the phone, keys by name), `play` (`Play`: the clock, pausing, notes, mouse, keys and touches, no toolkit), `records`, `host` (`GameHost`: what an app supplies); back ends `qt` (`GameView`, `ScoreBar`, `GamePage`) and `flet` (`GameScreen`, its board and help) | arcadekit, sketchkit; PySide6 or Flet, for a back end |

The app pins one release of them by its git tag (`requirements/libs.txt` and
`pyproject.toml`: `v0.61.0`); a new release of the kits means moving the tag in both. The
Android build copies them, from wherever they're installed, beside the app's code. Each
feature of the app is meant to become a product of its own in the same way (the plan is in
[docs/town-square.md](docs/town-square.md), phase 5).

### Games of their own
| Game | Repository | Here |
| --- | --- | --- |
| The Forge (`theforge`) | [the-forge](https://github.com/MrJimmmySmitts/the-forge): Brick Breaker's forge and classic, with its own smith levels, saves and builds for Windows, Linux and Android | `shelf/bricks`: in Brick Breaker's old cabinet, with the character's level as the smith's, the cosmetics worn as its trim, and a prize box for each blade Fine or better |
| The Greenhouse (`greenhouse`) | [greenhouse](https://github.com/MrJimmmySmitts/greenhouse): the Garden Shed's rules, with gardener levels, new crops, its own save and builds for Windows, Linux and Android | `service/shed`, `ui_qt/shed/page`, `ui_mobile/views/shed_view`: over the ledger's `shed` entries (synced), with the character's level as the gardener's |
| Magical Locks (`magicallocks`) | [magical-locks](https://github.com/MrJimmmySmitts/magical-locks): Minesweeper as magical locks (rune stones, seals and traps), twelve sizes from the trinket to the archive's twelve thousand stones (the big ones in sectors), The Vault and The Hourglass, a tutorial for each, a compendium of its words, standard or hold-to-open controls, Standard, Zen and Hardcore modes (a trap costs a life and resets what isn't solved), a map screen, locks that need no guess, its own save and builds for Windows, Linux and Android | `shelf/mines`: in Minesweeper's cabinet (its key and records; the games before modes count as Hardcore's), opening at The Vault once a lesson's done; `shelf/locks_controls`: its controls, picked in Settings on each device; `shelf/vaults`, `service/vaults`: the Vault of the Ancients kept in the profile on each device (the phone and the computer each have their own), its relics synced, and the game's own Compendium, Charms and Abandon vault on both |
| Expeditions (`expeditions`) | [expeditions](https://github.com/MrJimmmySmitts/expeditions): Snake's open world as a party of adventurers in the wilderness, and the classic, with party levels, its own save and builds for Windows, Linux and Android | `shelf/snake`: in Snake's cabinet (its key and records), with the character's level as the party's, the cosmetics worn as its outfit, and a prize box for each new ring and chest |
| Dungeon Delve (`dungeondelve`) | [dungeon-delve](https://github.com/MrJimmmySmitts/dungeon-delve): Pinball's table as a dungeon gone down floor by floor (quests, the stairs, named combos), and the classic table, with delver levels that only help, its own save and builds for Windows, Linux and Android | `shelf/pinball`: in Pinball's cabinet (its key and records; its old games are Classic's), with the character's level as the delver's |
| The Princess' Tower (`princesstower`) | [the-princess-tower](https://github.com/MrJimmmySmitts/the-princess-tower): a tower defence game of baby dragons against knights come to rescue a princess who'd rather they didn't (three grounds, five dragons with two upgrade paths each, nine ranks of knight in layers, thirty waves, built on alloworld-kits' `defensekit`), with princess levels that hatch dragons, its own save and builds for Windows, Linux and Android | `shelf/tower`: in its own cabinet (`tower`), wide on the desktop and upright on the phone, with the character's level as the princess's |
| The Fortune Teller (`fortuneteller`) | [the-fortune-teller](https://github.com/MrJimmmySmitts/the-fortune-teller): solitaire at a fortune teller's table (Klondike turning one card or three, and FreeCell, dealt only from deals a solver has won, with undo, hints and a finish, built on alloworld-kits' `cardkit`), with levels that open card backs, its own save and builds for Windows, Linux and Android | `shelf/fortune`: in its own cabinet (`fortune`), wide on the desktop and upright on the phone, with the character's level as the teller's and the card back picked kept on each device |
| Arcane Supplies (`arcanesupplies`) | [arcane-supplies](https://github.com/MrJimmmySmitts/arcane-supplies): the Storefront as a magic shop kept for a week (three factions' standings, evenings to restock, a smuggler and the guard's heat), and the classic single day, with shopkeeper levels that open shelves and wares, its own save and builds for Windows, Linux and Android | `shelf/store`: in the Storefront's cabinet (its key and records; its old games are Classic's), wide on the desktop and upright on the phone, with the character's level as the shopkeeper's |

The app takes each game through its `embed` module (`theforge.embed`,
`greenhouse.embed`, `magicallocks.embed`, `expeditions.embed`, `dungeondelve.embed`,
`arcanesupplies.embed`, `princesstower.embed`, `fortuneteller.embed`): the game without its own title menu, save, keeper or apps,
each checked by the game's own `tests/test_embed.py`. What is drawn by a toolkit stays
where it is (Magical Locks' `desktop.vaultbar` and `phone.vaultbar`, and `glassbar` and `compendium` beside each, the Greenhouse's
panel and screen), as do the games' drawing modules the tests look at.

Each is pinned like the libraries (`requirements/libs.txt` and `pyproject.toml`), by
release tag, and the Android build copies it too, less its desktop windows. A game asks
for the libraries by version range, not by tag, so a fix to a library needs only a new
kits tag pinned here, not a release of every game (the app pins `savekit` itself, for
them). `task setup:forge`, `task setup:greenhouse`, `task setup:locks`,
`task setup:expeditions`, `task setup:delve` and `task setup:supplies` install them
editable from beside this repository, to change both.

## Adding a feature
- Put it in its own module (or package) in the right layer, and connect it at one place.
- Storage: add a store in `storage/` that uses only `Database.connection` and
  `Database.transaction()`. Schema changes go in `storage/schema.py` with a migration.
- Logic: add a service in `service/` and build it in `service/book.py`.
- UI: build it in `ui_qt/`. A component takes a host interface from `ui_qt/host.py` listing
  exactly what it uses (add one if needed); only `ui_qt/main` may import `ui_qt.app`.
- New top-level module? Add it to `LAYERS` in `tests/test_architecture.py`.

## Trying a change yourself
The tests prove the rules; trying a change proves it feels right. Each way below is safe to
run while a change is still on its branch, from the repository's root:

| To try | Run | What it touches |
| --- | --- | --- |
| A desktop change, quickly | `task preview` (`-- --seed` for some history to import and XP) | A throwaway data folder: your profiles aren't touched |
| How the windows look | `task shots`, then open `shots/` | Nothing: screenshots in two themes |
| The real app, with your own profile | `task desktop -- -Open` (Windows), `task linux -- --open` | Installs the build over your copy; your profile is opened by it |
| The phone | `task phone` (an admin PowerShell, the phone plugged in) | Installs over the app on the phone |
| An unreleased library on the phone | `task phone KITS=../../AlloWorldKits/alloworld-kits` | The same, with that copy's kits |

When:

- **Before the commit**, for anything you can see or use: a screen, a feature, a fix, the
  phone. Whoever made the change (you or a coding agent) says what to look at, once
  `task check` passes; the commit waits for your word. Tooling and docs go straight on.
- **`task preview` first** when a change touches the schema, sync or encryption: opening
  your own profile with a new build upgrades it, and an older build can't then open it.
- **After a merge**, to use it day to day: `git switch main`, `git pull`, then
  `task desktop` (and `task phone`).

The UI is Qt (PySide6); it replaced the original Tkinter UI. The architecture tests keep Qt
inside `ui_qt/`, so the rest of the package stays toolkit-free.

## Android app
An Android app works on its own or syncs with the desktop over Wi-Fi. Installing, linking and
building it: [docs/install-android.md](docs/install-android.md). The design:
[docs/mobile-and-sync.md](docs/mobile-and-sync.md).

- On the phone, **Create a profile** to use it alone.
- To take a computer's profile: on the desktop, **Link a phone** (under Settings) shows a
  one-time code (and a QR code) and lists the linked phones. On the phone, **Link to a
  computer** and type that code; the phone finds the computer on the Wi-Fi and copies the
  profile. Unlock it with the same password.
- To give a computer a profile made on the phone: on the desktop's list of profiles, **Add a
  profile from a phone** shows a code; on the phone, **⋮**, **Add to a computer** and type
  it. Unlock it on the computer with the phone's password; then they sync.
- The phone has five tabs: **Square**, **Write** (Journal | Notes), **Plan** (Calendar |
  Quest Board), **Coffers** and **Play** (Side Quests | Records); a tab with two screens
  switches between them at its top. The phone has coin and a sync button in its top bar;
  the Town Square is its home page (level and XP; then the Bounty Board stacked:
  Dailies / Weeklies / Monthlies / Yearlies with boxes to add a task and to find one in
  the list (press and hold to complete; each task shows its XP and coin, and says what it
  paid; the list shows five tasks, or the number chosen on the Theme screen, then **Show
  all**), then the Main Quest's milestone with **Done** on each step, or today's
  challenges, a switch between them while there's a Main Quest, and Done today; then
  today's journal with a line to add to it; then **At a glance**, widgets that open their
  screens when tapped: Coming up today and tomorrow, the latest note, and the Coffers this
  month with + Expense once they're used. A tap on a section's title folds it, and it
  stays folded on the phone); the Journal (any day,
  stepped through or picked, with its tier, a line to add to it, and each bullet's menu:
  Change, Move to another day, Add to the task catalogue, Delete); Notes (the notes as
  cards in their colours, bullets indented by level; open one to change its title, bullets and colour (levels set on the computer are kept), kept on going
  back, or New note, and Delete, which asks first); the
  Calendar (Coming up, whose events are tapped to change or delete them, or a month whose
  picked day adds and changes events and notes); the
  Coffers (goals with + Add, New goal, free to grow with Send to goal, + Income and + Expense,
  and behind Money the month, its entries and the plan, each tapped to change); the Quest
  Board (the quests, New quest, and a quest's steps to tick off, + Step, and a tap to change
  one); Side Quests (the games as cards: Expeditions (Explore or Classic, with Prizes; arrow
  buttons), Magical Locks (tap to open, press and hold to seal, or the other way round as picked on the Theme screen; drag and pinch to move and zoom, Map to see the whole lock and tap a place
  to go there), The Forge (Forge or Classic, with Prizes; slide along the strip to move, tap to serve, Quench), Dungeon Delve (Delve or Classic; hold either
  half of the table to flip, hold Launch, tap Nudge), the Greenhouse (tap a supply,
  then tap pots) and Arcane Supplies (Week or Classic, upright; tap shelves, Haggle, Rush and Turn away, and in the evening tap a shelf to change it, Order and Open) and The Princess' Tower (upright; tap a dragon in the roost, tap the grass to see where, tap again to place, tap a dragon for its card) and The Fortune Teller (upright; tap a card to send it, or drag it)); and Records (in sections: the streaks, the personal bests, the Quest
  Board's records and the games' bests; the Numbers; the Charts, with a tap on a bar; and the
  Secrets),
  with the desktop's sounds. It syncs by itself when opened and shortly after
  each change while Number Go Up is open on the computer; the sync button in its top bar
  syncs now. Instead of pop-ups, the button turns while it syncs, then shows a tick (with
  `+3` when three changes came in; its tooltip says how it went), or a warning when a
  sync you asked for failed, with the reason. Rows added or changed arrive lit, rows
  deleted fade and slide away, and a task's XP and coin rise off it where it was held,
  with the coins. Reduced fades without moving; Off shows the end at once (a task's gain
  is then said in a line at the foot of the screen).

- Needs Android Studio (for the SDK and emulator) and
  `python -m pip install "flet[all]" flet-audio`.
- Try it on the desktop: `flet run mobile/src/main.py`.
- Build it: `python tools/build_android.py` (add `x86_64` for an emulator-only build, or
  `--release` to sign with your own key). The first build downloads Flutter, so it's slow.
  The APK lands in `mobile/build/apk`.
- Install it on a running emulator or a phone with USB debugging on:
  `adb install -r mobile/build/apk/numbergoup.apk`.

## Desktop builds
`python tools/build_desktop.py` bundles the app with PyInstaller for the system it runs on,
smoke-tests the bundle, then makes the installer in `dist/`: an Inno Setup `.exe` on
Windows, an AppImage on Linux, a `.dmg` holding `Number Go Up.app` on macOS. Details and
the tools each needs:
[docs/install-desktop.md](docs/install-desktop.md). The packaging files are in
`packaging/` (`numbergoup.spec`, `windows/numbergoup.iss`, `linux/`).

On Windows, `task desktop` does it all for your own copy: it builds, then runs the installer
quietly over the installed app (`tools/desktop_install.ps1`). Close Number Go Up first (it
checks); your profiles in `%APPDATA%\NumberGoUp` are never touched. `task desktop -- -Open`
starts the app afterwards, and `-- -NoInstall` only builds.

On Linux, `task linux` does the same (`tools/linux_install.py`): it builds the bundle (no
appimagetool needed), then installs it for you, no `sudo`: the program in
`~/.local/lib/number-go-up`, a launcher at `~/.local/bin/numbergoup` and an entry in your
apps menu. Close Number Go Up first (it checks); your profiles in
`~/.local/share/numbergoup` are never touched. `task linux -- --open` starts the app
afterwards, and `-- --no-install` only builds. It needs `requirements/build-desktop.txt`
installed (`task setup` does it), and the Qt libraries (see Running the checks on Linux).

## Releases
Pushing a version tag (`v0.3.0`) makes GitHub Actions build the Windows and Linux
downloads and the signed Android APK, and put them in a
draft GitHub Release (`.github/workflows/release.yml`). The steps are in
[docs/distribution.md](docs/distribution.md), section 4.

## Music
The desktop plays the town theme, "Town Theme" by [cynicmusic.com](https://cynicmusic.com)
([pixelsphere.org](https://pixelsphere.org)), on a loop while a profile is open
(`numbergoup/data/music/town-theme.mp3`, credited in About as its maker asks). It is meant
to sit in the background: it starts quiet (30 on its own slider in Settings) and even at 100
plays at only 35% of full volume (`music.MUSIC_CEILING`). Settings has **♫ Music on/off**
and the slider, kept apart from the effects' sound and volume. On Windows it plays through
Windows' own media interface (MCI), so the effects still play over it; on a Mac through
its own `afplay`, started again each time the theme ends; on Linux it uses `mpg123` or
`ffplay` if one is installed, and is silent otherwise. The phone has no music
yet.

## Tooltips

Tooltips read like an RPG item's description: a title in its rarity's, stat's or your
highlight's colour, a grey line saying what it is, the details, green lines for what it
earns, a line on how to use it, and, on items, a gold line of flavour. They're where
there's something to say: the level, XP and streak, each stat, each task card (one card
for the whole task: its rarity, stats, schedule, streak, XP, coin and how to finish or
undo it), the Coffers' goals, the Quest Board's quests, milestones and steps, each
calendar day, and a button, field or picker whose label doesn't say what it does. A
button showing only a symbol is named by its tooltip; anything whose label says it all
has none. Flavour is only on items (tasks, stats, the level, streak and coin, quests and
their steps, goals, the Tome's quests), each line written for its item. Settings ▸
**Tooltips** picks how much: **Full** (with the flavour), **Useful only** (without it) or
**Off**; it stays on this device. Tooltips are themed: the raised surface with a hairline of your
highlight. The phone keeps tooltips to its icons, as a long press there completes a task.

## Animations
Settings ▸ **Animations** chooses how much the desktop moves: **Full**, **Reduced**
(nothing travels or grows; colour changes and bars filling stay, made short) or **Off**
(everything shows its end at once). Pages slide and views fade as they change, windows fade in (under Wayland on Linux, which can't fade
a window, their contents fade in over the window's background instead; `ui_qt/display`), and the panels fade in one
after another when a profile opens. Cards glow in the highlight under the pointer and
brighter while pressed, Epic and Legendary tasks glow at rest, and buttons go deeper
when pressed. It is kept per device; without a choice it follows
Windows' "Animation effects" (off gives Reduced) or a Mac's "Reduce motion" (on gives
Reduced). The rules are in
[docs/design.md](docs/design.md#motion).

## Icons
`tools/make_icons.py` draws the icon (three rising bars on a gold-edged Midnight tile, the
tallest gold, flat like the app) and writes every size:
`numbergoup/data/icon.png` (the window icon), `packaging/icons/` (Windows `.ico`, macOS
`.icns`, the Play Store's 512 px PNG) and `mobile/src/assets/icon.png` (the phone's glyph;
its background colour is in `mobile/pyproject.toml`). Change the drawing there and rerun it
(needs Pillow).

## Open decisions
- Switching profile or locking without closing the app (today: close and reopen).
