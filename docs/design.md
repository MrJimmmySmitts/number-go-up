# Design standards

Number Go Up follows [Material Design 3](https://m3.material.io) as a rulebook, not as a
look. It takes Material's system (a spacing grid, one type scale, colour roles with
readable contrast, a few corner sizes, layouts that adapt to the width they have) and
keeps its own character: the serif titles, the rarity and stat colours, the emblems and
the RPG words. These rules are checked like the code standards: by tests, by an audit,
and by screenshots.

The tokens are in `numbergoup/design.py`, toolkit-free, so the desktop (Qt) and the
phone (Flet) follow one source. Sizes are logical pixels: Flet uses them as they are,
and a Qt stylesheet writes them as `px`.

## The seven principles

| Principle | What it means here |
| --- | --- |
| Clarity and simplicity | One job per panel and per card. Show what is needed now; put the rest one click away (a menu, a tooltip, the detail page). No decoration that carries no meaning. |
| Consistency and standards | The same thing looks and works the same everywhere: one button style per role, one card shape, one way to pick, one way to confirm. Standard controls before new ones. |
| Visual hierarchy | Each panel reads in one order: its heading, the thing that is the point (a level, a balance, today's tasks), then the details. Size, weight and colour say what matters, not position alone. |
| Recognition over recall | Show choices, don't make people remember them: emblems for stats, icons for categories, a task's stats and reward on its card, the current filter on its button. |
| Format and colour balance | Content fills the space it is given, evenly: no column of cards on one side and empty space on the other, no block stretched to fill a height it doesn't need. Colour marks meaning (a stat, a rarity, a state), and a panel has one accent. |
| Accessibility and contrast | Text meets WCAG AA (4.5:1; 3:1 for large text, icons and outlines). Nothing is smaller than 11 px. Everything works by keyboard, and every icon-only button has a tooltip. |
| Responsiveness and adaptability | Layouts are chosen by the width there is (the window size classes below), from a phone held upright to a full-screen monitor. Grids reflow, they don't stretch or leave holes. |

## Spacing

Everything sits on a **4 px grid**: margins, gaps and paddings are multiples of 4.

| Token | px | For |
| --- | --- | --- |
| `SPACE_XS` | 4 | Inside a small control: an icon and its label, a badge's padding |
| `SPACE_S` | 8 | Between items in a group: chips in a row, a label and its field |
| `SPACE_M` | 12 | Between cards in a grid; a small card's padding |
| `SPACE_L` | 16 | A card's or panel's inner padding |
| `SPACE_XL` | 24 | Between groups in a panel, and between panels |
| `SPACE_XXL` | 32 | Around a page's content; before a new section |

Related things sit closer together than unrelated ones: the gap inside a group is
smaller than the gap between groups.

## Type

Material 3's scale, in two families: the serif (DM Serif Display) for display and
headlines, the sans (DM Sans) for everything else.

| Token | px | Weight | For |
| --- | --- | --- | --- |
| `DISPLAY` | 36 | serif | The page's title (The Town Square) |
| `HEADLINE` | 24 | serif | A window's title, the journal's date |
| `TITLE_LARGE` | 22 | 500 | The number that is a panel's point (a level, a balance) |
| `TITLE_MEDIUM` | 16 | 600 | A panel's heading |
| `TITLE_SMALL` | 14 | 600 | A card's title |
| `BODY_LARGE` | 16 | 400 | Reading text: notes and the journal |
| `BODY_MEDIUM` | 14 | 400 | Ordinary text, fields and menus |
| `BODY_SMALL` | 12 | 400 | Supporting text: subtitles, blurbs |
| `LABEL_LARGE` | 14 | 600 | Buttons |
| `LABEL_MEDIUM` | 12 | 600 | Chips, tabs, small buttons |
| `LABEL_SMALL` | 11 | 700 | Badges and overlines (rarity, XP): the smallest text there is |

## Shape

| Token | px | For |
| --- | --- | --- |
| `CORNER_XS` | 4 | Checkboxes, progress bars |
| `CORNER_S` | 8 | Chips, badges, small buttons |
| `CORNER_M` | 12 | Cards, fields, buttons |
| `CORNER_L` | 16 | Panels and dialogs |
| `CORNER_XL` | 28 | The phone's sheets |
| `CORNER_FULL` | half the height | Pills and round buttons |

## Colour roles

Screens pick colours by role (`design.roles(palette)`), never by hex. The palettes'
values are in `numbergoup/palette.py`.

**Banner themes.** A theme is a dark, flat background (Midnight, Abyss, Deep violet,
Deep sea, Obsidian) and a highlight (Gold, Arcane, Moonlight, Emerald, Ember): the
accent is the highlight, and text, status, rarity and stat colours are the same in
all of them. That makes 25 palettes, and the contrast test checks every one; a new
background needs only its three tones in `_TONES`, a new highlight only its colour.
No gradients: depth comes from flat steps of tone (window, panel, card) and lines in
the highlight. Every Town Square panel opens with a banner (`widgets/banner.py`): its
title row on `banner` (the panel's colour tinted with the highlight), over a line in
the highlight, with the title in the serif face.

| Role | For |
| --- | --- |
| `bg`, `surface`, `raised`, `field`, `hover` | The page, a panel, a menu or pop-up, an input's well, a hovered row |
| `text` | Content on those surfaces |
| `muted` | Supporting content: subtitles, hints, counts |
| `faint`, `border` | Outlines, tracks, dividers and disabled things only, **never text that has to be read** |
| `accent`, `on_accent` | The brand colour as a fill (primary buttons, the selected tab), and text on it |
| `accent_text` | The brand colour as text, links and icons on a surface (lighter amber at night, deeper by day, so it reads) |
| `accent_soft` | A selected or secondary container (secondary buttons, the chosen chip) |
| `danger`, `danger_fill`, `on_danger` | Errors as text; a destructive button's fill, and the white text on it |
| `success`, `warning`, `special` | States, as text and on their own tint (`palette.tint`) |

Rarity and stat colours are part of the app's language: a rarity's name on a card,
a stat's emblem and level. They meet the same contrast rules.

**States.** Hover takes 8% of the content colour over the background, pressed and
focused 12%; disabled content shows at 38%. Focus is always visible.

## Layout and window sizes

Layouts are chosen by width, Material 3's window size classes (`design.window_size`):

| Class | Width | Layout |
| --- | --- | --- |
| Compact | under 600 | One column (the phone held upright) |
| Medium | 600 to 839 | Two columns |
| Expanded | 840 to 1199 | A list beside its detail |
| Large | 1200 to 1599 | A laptop's full screen |
| Extra-large | 1600 and over | A monitor |

The same classes apply to a panel's own width, so a panel lays itself out for the space
the Town Square gives it: a panel under 600 px wide (compact) shows its narrow form
(`ui_qt/square/slot.py`), whatever its columns, and switches back as soon as it is wider.

The title bar fits itself the same way: when it runs out of room, today's summary goes
first (the status line and Records have it too), then the buttons show only their
symbols, with their names in tooltips and for screen readers. So the window is never
wider than a small or scaled screen because of the bar's words.

Four columns need a Large window that is clearly landscape (the grid at least 1200 px
wide and 1.25 times wider than it is tall, `columns_for` in `square/layout.py`). Narrower
or squarer, as when the window is snapped to half a monitor, the Town Square shows its
second layout, two columns wide, arranged on its own in Unlock Mode. Under 600 px
(Compact, `STACK_BELOW` in `ui_qt/square/grid.py`) even two columns would squeeze every
panel, so it stacks them in one column: each the full width and as tall as its rows, in
reading order, scrolling. The saved layout doesn't change, and Unlock Mode shows the
grid again so panels can still be moved. The pages that take the panels' place size the window only while they show,
so the full calendar, the widest, doesn't hold a narrow window wide.

- **Grids of cards** fill rows from the left, and the cards widen to share the row's
  width evenly, between a smallest and a largest width. They keep one height. A grid
  pages or scrolls only when the cards really overflow.
- **Content sizes to itself.** A panel taller than its content keeps its parts
  together (at the top, or centred as one group), it doesn't stretch them apart to
  fill it. Side-by-side groups stack when there isn't room for both.
- **Cards** follow Material 3's list style: a leading tile (the stats' emblems, a
  game's icon) and the text beside it, so the picture and the words balance.
- **Targets.** Anything clickable is at least 32 px on the desktop and 48 px on the
  phone, in each direction.

## Motion

Motion is feedback, never the only way to learn something, and it can always be
turned down: Settings ▸ **Animations** is Full, Reduced or Off, kept per device. A
device without a choice follows the system (on Windows, "Animation effects" off gives
Reduced; on a Mac, "Reduce motion" on gives Reduced). The rules are in `numbergoup/motion.py`.

- **Durations come from the tokens**: `SHORT_MS` (150, a hover, a press, a colour or
  opacity change), `MEDIUM_MS` (300, a page sliding, a panel opening, a bar filling)
  and `LONG_MS` (500, a reward moment). Ease out: fast at the start, settling at the
  end.
- **Every animation asks the level as it starts**: `duration(ms, level)` gives its
  length (Off: 0, show the end at once; Reduced: no longer than `SHORT_MS`), and
  `moves(level)` whether it may travel, grow or burst (only at Full). On the desktop
  the level is `ui_qt.motion.level()`.
- **Reduced keeps the information**: reward chips still show where the task was,
  without rising; bars still fill, quickly.

### Tooltips

A tooltip is there only when it has something useful to say: what a read-only part
means (the level, XP, streak, each stat, a task, a goal, a quest and its steps, a
calendar day), what a button, field or picker does when its label doesn't say it, a
hidden way to use something (a right-click, a double-click, a drag), or the name of a
button that shows only a symbol. An element with nothing more to say than its label has
no tooltip: never its own name back, and never a stray line of flavour.

Flavour is for items: a task, a stat, the level, the streak, the coin, a quest and its
steps, a savings goal, a quest in the Tome. Each has its own line, written for it.
Buttons, fields and figures have none. `tests/test_qt_tooltips.py` fails any tooltip on
the Town Square, its pages or its windows that only repeats its element's words, and any
symbol-only button with no name. The Tooltips setting (Full, Useful only, Off) is read
as each tooltip shows: Useful only takes out the flavour line.
Each is an item card, like an RPG item's description (`wording/item_cards.py` says what
it holds; `ui_qt/widgets/tip.py`'s `item` and `card` draw it), in this order:

| Line | Colour |
| --- | --- |
| Title, bold | Its rarity's or stat's colour, else the highlight |
| What it is ("Rare daily task", "Stat") | `muted` |
| Details (what trains it, when it's due, its streak) | `text` |
| Effects (what it earns: "+25 XP", "+3 coin") | `green` |
| How to use it ("Hold until the ring fills") | `text` |
| Flavour, in italics and quotes | `amber` |

A whole thing gets one card (a task card's parts show the card's tooltip, not their own).
`tests/test_item_cards.py` checks every one of those colours reads on the raised surface in
every theme. They share one look in every theme: the raised surface,
the theme's text, a hairline border of the highlight (`style.tooltip_stylesheet`). Qt
would colour a widget's tooltip with the widget's own stylesheet (a pill's gold on gold),
so `ThemedTips` shows each one for its window instead.

### Glow and touch

Glow means something, so it is kept for four things: keyboard focus, high rarity,
something just earned, and what is under the pointer or pressed. It is painted
(`ui_qt/widgets/glow.py`), not a Qt graphics effect, which is slow with many on screen:
light along a card's inside edge, fading inward.

- **Cards** (tasks and Side Quests) glow in the highlight on hover and focus (0.6) and
  brighter while pressed (1.0). Epic and Legendary tasks glow at rest in their rarity's
  colour (0.45, 0.65); done and locked cards don't.
- **What can be pressed looks like it.** Anything that does something is a real control: a
  button with its fill or outline, a chip, a field. Words alone (a link, Flet's
  `TextButton`) are only for a reason of their own, such as a dialog's Close or Cancel
  beside the action that matters more, or a link out to a page.
- **Buttons** go a shade lighter on hover and a shade deeper while pressed; anything
  with keyboard focus has a 1 px outline in the highlight.
- **Timing**: the glow changes over `SHORT_MS` at Full and Reduced (light changing is
  not movement) and at once with Animations off; a press's colour is always instant.

### Reward moments

- **What's shown** comes from `wording/moments.py`, shared by both UIs: an *inline*
  moment (a task, a step) is told where it happened; a *brief* one (a milestone, every
  daily done, a record, a level-up, a critical, Epic or Legendary loot) is a toast that
  goes after a few seconds (a coloured snack bar on the phone); a *lasting* one (a whole
  quest) stays until it's clicked (a dialog on the phone).
- **Finishing a task or a step**: the sound, the XP and coin chips, a small burst of
  sparks (`ui_qt/widgets/sparks.py`) in the task's rarity colour, and a few coins.
- **Coins** (`coin_burst.py`, drawn by `ui_qt/widgets/coins.py` and the phone's
  `views/moments.py`): the pixel coin (`pictures.py`), drawn at 24 px (smoothed, from
  32), springs up,
  spreads, turns over and falls back as it fades, over `2 × LONG_MS`. A step bursts 6, a
  milestone, level-up, critical or rare loot 12, and a whole quest or a cleared board 24,
  reaching twice as far.
- **A level-up, a finished stage or a whole quest**: a bigger burst. A level-up also
  flares the level badge's glow up and back down, and a stage or quest says so in the
  status line.
- **Numbers count up** (`ui_qt/widgets/count_up.py`): the coin in the title bar and the
  character's XP. Spending or losing shows at once.
- **At each level**: sparks and coins only burst at Full (they move); at Reduced one
  coin shows where it was earned and fades, and with Animations off there is none. The badge's flare and the
  counting are changes of light and text, so they run at Full and, short, at Reduced.
  With Animations off none of them run; the chips, sound, toast and status line still
  say what was earned.

### Pictures

- **The coin** (`data/coin.png`) is drawn wherever coin shows, in place of the coin
  sign the words carry (`wording/coin.py`): on the desktop as rich text
  (`ui_qt/pictures.py`, most of the line's height, centred on it), on the phone as a row
  of the words and the picture (`ui_mobile/views/pictures.py`, 1.2 times the text).
- **Games with a picture of their own** (`GAME_PICTURES`; Magical Locks' lock, 64 px)
  show it on their Side Quests card, crisp at half size on the desktop; a game's own title
  bar, drawn by arcadeshell, keeps its character icon.

### Transitions

`ui_qt/transitions.py` holds them all, so each screen only says what changes.

- **Pages and views**: `changing(widget, direction)` wraps a change. A picture of the
  old look is laid over the widget, the change happens underneath, and the picture
  goes: sliding a quarter of the way and fading for a page turn (task and Side Quests
  pages) at Full, fading for a switch with no direction (the Coffers' Goals and
  Money, its Month, Entries and Plan, a full page such as the Calendar or a quest
  opening in the panels' place). It costs one picture, not a redraw of every frame.
- **Windows and dialogs** fade in as they open (`WindowFades`, installed on the
  application; not menus or tooltips). The main window fades out when you close it
  yourself; when the app closes it (to lock or switch profile) it doesn't wait.
- **The Town Square's panels** fade in one after another (40 ms apart) when a profile
  opens, and lose the fade once in.
- **At each level**: sliding only at Full; fading at Full and, short, at Reduced;
  nothing with Animations off.

### On the phone

The phone follows the same rules in Flet, with its own Theme screen (the menu ▸
**Theme**: background, highlight and Animations, kept on the phone).

- **Banners**: the Town Square's sections open with a banner, the name in the
  highlight on the banner tint over a line of it.
- **Touch**: a task row's edge lights in its rarity's colour while pressed and, at
  Full, the row sinks a little (`animate_scale`); Epic and Legendary rows glow softly
  at rest (a shadow in their colour).
- **Rewards**: the coin in the top bar pops when it changes, at Full.
- **Transitions**: a new screen fades in (its holder's opacity, animated), over
  `MEDIUM_MS` at Full, shorter at Reduced, at once with Off. Never Flet's
  `AnimatedSwitcher`: it builds what it holds with a new key each time it is redrawn,
  so a tap or a toast sent the screen's list back to the top.
- **Cheap**: each effect is drawn by Flet on the phone from one property change, so a
  press sends one small update and the frame budgets (`task audit:perf`) hold. Sparks
  and painted glows stay on the desktop: on the phone they would cost a canvas redraw
  every frame.

## How it is checked

- `tests/test_design.py`: the tokens sit on the grid and the type scale, the window
  size classes, and **every text colour reads on every surface it is written on**
  (every theme, the rarities and the stats included).
- `task audit:design` (a gate, in `task check` and CI): fails on any text size, corner,
  margin or gap that is off the system, or `faint` used for text, by file and line: the
  desktop's stylesheets and layouts line by line, the phone's Flet controls through
  their syntax tree. The UI pass brought both to none; they stay there.
- `tests/test_qt_design.py`: the shared stylesheets size text in pixels from the type
  scale and round corners from the corner sizes, in every theme.
- `task shots`: screenshots of the main windows in two themes, to look at after a UI
  change.

A UI change follows these rules; a change to a rule changes this page and the tokens
together.
