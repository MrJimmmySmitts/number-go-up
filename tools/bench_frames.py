"""Measure what each phone game's frame costs: ``python tools/bench_frames.py [--profile NAME]``.

Plays 60 frames of each case on the phone's game screen (no phone needed) and
prints the time the phone's game loop spends on a frame, on average and at
worst, and how much it would send the phone. Exits 1 if a case goes over its
budget. A frame's time is all the phone does for it: moving the game on,
drawing it, and Flet working out and packing the update of each control the
frame passes to ``update()`` (as the phone's session does, diffing that control
and all inside it). That last part is most of a frame that moves a big board.

A frame must take under 16.7 ms on the phone to keep 60 a second, and a phone
is several times slower than a computer: the cases a player drags (``locks ...
panning``) have budgets that fit a phone five times slower (``PHONE_SLOWER``)
on average, and may drop the odd frame at worst (``PAN_WORST_MS``). A fling
(``locks archive flinging``) may drop the odd frame, and so may the end of a pinch
(``locks archive pinching``), as the board is drawn again at its new scale. The other
cases' times are loose, there to catch a frame that has become many times slower
(Minesweeper Expert once took over a second).

The times are budgeted for the computer they were set on. Another runs a fixed
piece of Flet's work first (:func:`pace`) and scales them by how much slower or
faster it is, so CI's slower runners hold a frame to the same phone (a faster
one tightens only the average: :func:`budgets`).

A case over its time budget is measured again, up to :data:`TRIES` times in
all, keeping the best average and the best worst frame: one stalled frame on a
busy computer (CI's runners are shared) isn't a slower drawing. On a Mac the times
are shown but never fail (:func:`times_count`): GitHub's Mac runners stall the odd frame
by more than any budget allows, and how the phone draws doesn't depend on the desktop
system, which Linux and Windows check. The kilobytes count everywhere.

The kilobytes are exact (the same every run), so their budgets are tight: a
change that makes a still frame send something shows at once. They count what
each ``update()`` sends, and anything the frame changed but sent nothing for
(which the phone gets with a later update). ``--profile NAME`` runs one case
under pyinstrument and prints where its time goes.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("NUMBERGOUP_SILENT", "1")

import msgpack  # noqa: E402 - after the path and the silence are set
import flet as ft  # noqa: E402
import flet.canvas as cv  # noqa: E402
from flet.controls.base_control import BaseControl  # noqa: E402
from flet.controls.object_patch import ObjectPatch  # noqa: E402
from flet.messaging.protocol import configure_encode_object_for_msgpack  # noqa: E402

from arcanesupplies.week.day import DAY  # noqa: E402
from arcanesupplies.week.game import Week  # noqa: E402
from expeditions.wild.expedition import Expedition  # noqa: E402
from fortuneteller.embed import Reading  # noqa: E402
from fortuneteller.places import Kind, Move, Place  # noqa: E402
from magicallocks.hourglass import Run, steps_out  # noqa: E402
from magicallocks.lock import Lock, Size  # noqa: E402
from numbergoup.palette import DEFAULT_THEME  # noqa: E402
from arcadeshell.flet.screen import MARGIN, GameScreen  # noqa: E402
from arcadekit.core import Control  # noqa: E402
from arcadeshell.play import Play  # noqa: E402
from numbergoup.games.arcade.player import Player  # noqa: E402
from numbergoup.games.cabinets import Cabinet  # noqa: E402
from numbergoup.shelf import PHONE_SHELF  # noqa: E402
from numbergoup.ui_mobile.views.game_view import game_screen  # noqa: E402
from princesstower.dragon import Dragon  # noqa: E402
from princesstower.dragons import KINDS  # noqa: E402
from princesstower.siege import Siege  # noqa: E402
from arcadekit.core import steps  # noqa: E402
from arcadekit.vector import Vec  # noqa: E402

FRAMES = 60
FRAME = 1 / 60
TRIES = 3  # times a case over its time budget is measured, keeping the best
PHONE_SLOWER = 5  # how many times slower a phone is than the computer the budgets were set on
PACE_MS = 48.0  # pace() on that computer


def times_count(platform: str | None = None) -> bool:
    """Return whether the time budgets fail a case on ``platform`` (this one if None)."""
    return (platform or sys.platform) != "darwin"


PAN_MS = 1.0  # a frame of a drag, on average
# A drag's slowest frame: 20 ms on a phone five times slower, the odd dropped frame at most.
PAN_WORST_MS = 20 / PHONE_SLOWER
ENCODE = configure_encode_object_for_msgpack(BaseControl)


class Host:
    """Just enough of the phone app for a game screen."""

    colours = DEFAULT_THEME
    page = mock.MagicMock()
    companion = mock.MagicMock()

    def attempt(self, work: object) -> bool:
        """Do nothing (a finished game isn't saved here)."""
        return False

    def toast(self, message: str, *, error: bool = False) -> None:
        """Say nothing."""


Act = Callable[[GameScreen, int], None]


@dataclass(frozen=True)
class Case:
    """One thing to measure: a game, its size on screen, what the player does, its budget."""

    name: str
    spec: Any
    variant: str
    size: tuple[int, int]
    act: Act
    most_ms: float  # a frame on average (loose, except where a player drags)
    most_kb: float  # tight: what a frame sends is exact
    player: Player | None = None  # who plays (None: a new character)
    worst_ms: float | None = None  # the slowest frame (None: four times ``most_ms``)

    @property
    def worst_budget(self) -> float:
        """Return the most the slowest frame may take, in milliseconds."""
        return self.worst_ms if self.worst_ms is not None else self.most_ms * 4


@dataclass(frozen=True)
class Result:
    """What a case's frames cost: milliseconds on average and at worst, kilobytes sent."""

    ms: float
    worst_ms: float
    kb: float


def idle(screen: GameScreen, frame: int) -> None:
    """Do nothing."""


def snake_go(screen: GameScreen, frame: int) -> None:
    """Set the party off."""
    if frame == 0:
        screen.play.tap(10, 10)


def snake_slide(screen: GameScreen, frame: int) -> None:
    """Start the snake, then slide the open world's view a cell every frame.

    In play it slides at most once a move, so this is well past the worst.
    """
    snake_go(screen, frame)
    game = screen.play.game
    if frame and isinstance(game, Expedition):
        game.view = (game.view[0] + 1, game.view[1])


def serve(screen: GameScreen, frame: int) -> None:
    """Serve the ball, so it's in play."""
    if frame == 0:
        screen.play.tap(10, 10)


def launch(screen: GameScreen, frame: int) -> None:
    """Pull the plunger a moment, then launch the ball, so it's in play."""
    game = screen.play.game
    if frame == 0:
        game.press(Control.ACTION)
    elif frame == 1:
        game.pull = 1.0  # (a full pull, without waiting a second for it)
        game.release(Control.ACTION)


KEEPER = Player(level=7)
"""Every shelf open: the most the shop draws."""


def open_shop(screen: GameScreen, frame: int) -> None:
    """Open the shop, so customers come in and wait (each one's patience shrinking)."""
    if frame == 0:
        screen.play.tap(10, 10)


def evening(screen: GameScreen, frame: int) -> None:
    """Open the shop and close the day at once, so the evening shows (and nothing moves)."""
    game = screen.play.game
    if frame == 0 and isinstance(game, Week):
        game.start()
        game.day.seconds = DAY


PRINCESS = Player(level=5)
"""Every dragon hatched: the most the tower draws."""
ROOST = ((4.5, 10.5), (4.5, 14.5), (8.5, 10.5), (8.5, 14.5), (4.5, 5.5))
"""Where the dragons sit, upright (on the grass by the Moat's road)."""


def siege(screen: GameScreen, frame: int) -> None:
    """Place one of each dragon and send wave 12, then let its knights fill the road."""
    game = screen.play.game
    if frame == 0 and isinstance(game, Siege):
        for number, (kind, (x, y)) in enumerate(zip(KINDS, ROOST, strict=True), 1):
            game.battle.add(Dragon(kind, Vec(x, y), number))
        game.wave = 11
        game.send()
        for _ in range(steps(10.0)):
            game.step()


def card_drag(screen: GameScreen, frame: int) -> None:
    """Pick up a column's last card and carry it about, as a finger does."""
    game = screen.play.game
    if not isinstance(game, Reading):
        return
    if frame == 0:
        column = Place(Kind.COLUMN, 3)
        middle = game.layout.box(game.layout.corners(game.table, column)[-1]).middle
        screen.play.grab(*screen.play.fit().to_screen(*middle))
    screen.play.drag(120 + 2 * frame, 300 + frame)


def card_undo(screen: GameScreen, frame: int) -> None:
    """Send a card to a cell and take it back, over and over, so cards always glide."""
    game = screen.play.game
    if isinstance(game, Reading) and frame % 10 == 0:
        if game.moved % 2:
            game.undo()
        else:
            game.make(Move(Place(Kind.COLUMN, frame // 20), 1, Place(Kind.CELL, 0)))


ANCIENTS_MIDDLE = 4 * 64 + 31.5  # a stone in the vault's middle zone (zones of 64, nine a side)


def mines_start(screen: GameScreen, frame: int) -> None:
    """Tap a stone in the middle (the first tap dissipates), which starts the lock."""
    if frame == 0:
        x, y = screen.play.fit().to_screen(15.5, 8.5)
        screen.play.tap(x, y)


def vault_start(screen: GameScreen, frame: int) -> None:
    """Touch a stone in the vault's middle zone (the only one open), which deals that zone."""
    if frame == 0:
        middle = ANCIENTS_MIDDLE
        screen.play.tap(*screen.play.fit().to_screen(middle, middle))


def vault_pan(screen: GameScreen, frame: int) -> None:
    """Start the vault, then drag it a little every frame, as a finger does."""
    vault_start(screen, frame)
    if frame:
        screen.play.pan(4, 2)


def run_far(screen: GameScreen, frame: int) -> None:
    """Clear two dozen sectors of an hourglass run, then drag it a little every frame."""
    game = screen.play.game
    if frame == 0 and isinstance(game, Run):
        while len(game.solved) < 24:
            sector = min(game.uncovered - game.solved, key=lambda s: (steps_out(s), s))
            left, top, _width, _height = game.sectors.box(sector)
            game.point(left + 5.5, top + 5.5)
            for cell in game.sectors.cells(sector):
                if cell not in game.traps:
                    game.dissipate(cell)
            while game.offered:  # (the run stands still until each is picked)
                game.take(game.offered[0].key)
    if frame:
        screen.play.pan(4, 2)


def run_far_map(screen: GameScreen, frame: int) -> None:
    """The same run, its map left open (drawn by sector)."""
    if frame == 0:
        run_far(screen, frame)
        screen.toggle_map()


def vault_map_open(screen: GameScreen, frame: int) -> None:
    """Start the vault, then open its map (drawn by sector) and leave it open."""
    vault_start(screen, frame)
    if frame == 1:
        screen.toggle_map()


def mines_seal(screen: GameScreen, frame: int) -> None:
    """Start, then hold a stone every tenth frame (a hold seals it), as a player does."""
    mines_start(screen, frame)
    if frame and frame % 10 == 0:
        x, y = screen.play.fit().to_screen(2.5 + frame % 25, 1.5 + (frame // 25) % 14)
        screen.play.hold(x, y)


def mines_open(screen: GameScreen, frame: int) -> None:
    """Start, then tap a stone every tenth frame (a tap opens it)."""
    mines_start(screen, frame)
    if frame and frame % 10 == 0:
        x, y = screen.play.fit().to_screen(1.5 + frame % 28, 1.5 + (frame // 28) % 14)
        screen.play.tap(x, y)


def mines_pan(screen: GameScreen, frame: int) -> None:
    """Start, then drag the lock a little every frame, sideways and down (as a finger does)."""
    mines_start(screen, frame)
    if frame:
        screen.play.pan(4, 2)


def mines_fling(screen: GameScreen, frame: int) -> None:
    """Start, then drag the lock fast every frame (a fling: a quarter of the screen a second)."""
    mines_start(screen, frame)
    if frame:
        screen.play.pan(15, 5)


def mines_pinch(screen: GameScreen, frame: int) -> None:
    """Start, pinch out a little every frame for half a second, then hold still."""
    mines_start(screen, frame)
    if 1 <= frame <= 30:
        screen.play.zoom(0.98, 180, 280)


def mines_far_out(screen: GameScreen, frame: int) -> None:
    """Start, pinch all the way out, then drag every frame: the most stones in sight."""
    mines_start(screen, frame)
    if frame == 1:
        screen.play.zoom(0.01, 0, 0)
    elif frame:
        screen.play.pan(3, 0)


def mines_mapping(screen: GameScreen, frame: int) -> None:
    """Start, then open the map and close it again every fifth frame (it draws as it opens)."""
    mines_start(screen, frame)
    if frame and frame % 5 == 0:
        screen.toggle_map()


def mines_map_open(screen: GameScreen, frame: int) -> None:
    """Start, then open the map and leave it open while the clock runs."""
    mines_start(screen, frame)
    if frame == 1:
        screen.toggle_map()


def mines_reset(screen: GameScreen, frame: int) -> None:
    """Start, then every tenth frame set a trap off (the lock resets) and touch twice.

    A trap shows the mistake (every trap in sight) until a touch carries on, and
    the touch after that deals the traps again, so its frame holds a deal.
    """
    mines_start(screen, frame)
    game = screen.play.game
    if frame % 10 == 5 and isinstance(game, Lock) and game.armed and not game.over:
        game.dissipate(min(game.traps - game.seals))
    elif frame % 10 in {6, 7}:
        x, y = screen.play.fit().to_screen(15.5, 8.5)
        screen.play.tap(x, y)


CASES = [
    Case("snake playing", PHONE_SHELF[Cabinet.SNAKE], "classic", (360, 360), snake_go, 25, 0.5),
    Case("snake explore", PHONE_SHELF[Cabinet.SNAKE], "levels", (360, 360), snake_go, 25, 0.5),
    Case(
        "snake explore sliding",
        PHONE_SHELF[Cabinet.SNAKE],
        "levels",
        (360, 360),
        snake_slide,
        25,
        4.0,
    ),
    Case(
        "locks door idle",
        PHONE_SHELF[Cabinet.MINES],
        "expert",
        (360, 560),
        mines_start,
        30,
        0.1,
    ),
    Case(
        "locks door panning",
        PHONE_SHELF[Cabinet.MINES],
        "expert",
        (360, 560),
        mines_pan,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks vault panning",
        PHONE_SHELF[Cabinet.MINES],
        "vault",
        (360, 560),
        mines_pan,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks sanctum idle",
        PHONE_SHELF[Cabinet.MINES],
        "sanctum",
        (360, 560),
        mines_start,
        0.5,
        0.1,
    ),
    Case(
        "locks sanctum sealing",
        PHONE_SHELF[Cabinet.MINES],
        "sanctum",
        (360, 560),
        mines_seal,
        2,
        0.5,
    ),
    Case(
        "locks sanctum opening",
        PHONE_SHELF[Cabinet.MINES],
        "sanctum",
        (360, 560),
        mines_open,
        2,
        1.0,
        None,
        40,  # (a tap that opens many stones redraws most of the board)
    ),
    Case(
        "locks sanctum panning",
        PHONE_SHELF[Cabinet.MINES],
        "sanctum",
        (360, 560),
        mines_pan,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks archive panning",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_pan,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks archive flinging",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_fling,
        3,
        8.0,
        None,
        6,
    ),
    Case(
        "locks archive pinching",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_pinch,
        3,
        12.0,
        None,
        16,
    ),
    Case(
        "locks archive far out",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_far_out,
        40,
        2.0,
    ),
    Case(
        "locks archive mapping",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_mapping,
        40,
        4.0,
    ),
    Case(
        "locks archive map open",
        PHONE_SHELF[Cabinet.MINES],
        "archive.standard",
        (360, 560),
        mines_map_open,
        40,
        1.0,
    ),
    Case(
        "locks ancients panning",
        PHONE_SHELF[Cabinet.MINES],
        "ancients.standard",
        (360, 560),
        vault_pan,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks hourglass panning",
        PHONE_SHELF[Cabinet.MINES],
        "hourglass.standard",
        (360, 560),
        run_far,
        PAN_MS,
        2.0,
        None,
        PAN_WORST_MS,
    ),
    Case(
        "locks hourglass map open",
        PHONE_SHELF[Cabinet.MINES],
        "hourglass.standard",
        (360, 560),
        run_far_map,
        40,
        1.0,
    ),
    Case(
        "locks ancients map open",
        PHONE_SHELF[Cabinet.MINES],
        "ancients.standard",
        (360, 560),
        vault_map_open,
        40,
        1.0,
    ),
    Case(
        "locks sanctum resets",
        PHONE_SHELF[Cabinet.MINES],
        "sanctum.standard",
        (360, 560),
        mines_reset,
        40,
        6.0,  # (each trap draws the lock three times: the mistake, carried on, dealt; from
        # 4.1 to 5.5 by how the traps happen to fall, tried with 260, 275, 300 and 320)
    ),
    Case(
        "locks padlock idle",
        PHONE_SHELF[Cabinet.MINES],
        "beginner",
        (360, 560),
        mines_start,
        25,
        0.1,
    ),
    Case("delve idle", PHONE_SHELF[Cabinet.PINBALL], "", (360, 560), idle, 25, 0.1),
    Case("delve in play", PHONE_SHELF[Cabinet.PINBALL], "", (360, 560), launch, 25, 0.5),
    Case("pinball classic", PHONE_SHELF[Cabinet.PINBALL], "classic", (360, 560), idle, 25, 0.1),
    Case("bricks", PHONE_SHELF[Cabinet.BRICKS], "", (360, 560), idle, 25, 0.1),
    Case("forge", PHONE_SHELF[Cabinet.BRICKS], "forge", (360, 560), serve, 25, 0.5),
    Case("shop day", PHONE_SHELF[Cabinet.STORE], "", (360, 640), open_shop, 25, 0.5, KEEPER),
    Case("shop evening", PHONE_SHELF[Cabinet.STORE], "", (360, 640), evening, 25, 0.1, KEEPER),
    Case("shop classic", PHONE_SHELF[Cabinet.STORE], "classic", (360, 640), open_shop, 25, 0.5),
    Case("tower idle", PHONE_SHELF[Cabinet.TOWER], "", (360, 640), idle, 25, 0.1),
    # Every knight on the road moves every frame (a helmet and its visor, two new shapes):
    # wave 12's twenty-five or so send about 10 KB, the most of any game, but in time.
    Case("tower siege", PHONE_SHELF[Cabinet.TOWER], "", (360, 640), siege, 25, 12.0, PRINCESS),
    Case("cards idle", PHONE_SHELF[Cabinet.FORTUNE], "freecell", (360, 640), idle, 25, 0.1),
    # The card carried is new shapes every frame (its face, rank and marks), about 2 KB.
    Case(
        "cards dragged", PHONE_SHELF[Cabinet.FORTUNE], "freecell", (360, 640), card_drag, 25, 3.0
    ),
    Case(
        "cards gliding", PHONE_SHELF[Cabinet.FORTUNE], "freecell", (360, 640), card_undo, 25, 2.0
    ),
]


def pack(thing: object) -> bytes:
    """Return ``thing`` as Flet would send it."""
    return msgpack.packb(thing, default=ENCODE)


class Session:
    """Stands in for the phone's session: works out and packs each ``update()`` as Flet does."""

    def __init__(self) -> None:
        """Start with nothing sent."""
        self.sent = 0

    def send(self, control: BaseControl) -> None:
        """Diff ``control`` (and all inside it) against what was last sent, and pack it."""
        patch, _, _ = ObjectPatch.from_diff(control, control, control_cls=BaseControl)
        self.sent += len(pack(patch.to_message()))


def measure(case: Case) -> Result:
    """Return what a frame of ``case`` costs."""
    session = Session()

    def update(control: BaseControl) -> None:  # (in place of each control's update())
        session.send(control)

    with mock.patch.object(BaseControl, "update", update):
        screen = game_screen(Host(), case.spec, seed=1)  # type: ignore[arg-type] - enough of a host
        if case.variant:
            screen.play = Play(case.spec, 1, case.variant, case.player, touch=True, margin=MARGIN)
        screen.play.width, screen.play.height = case.size
        case.act(screen, 0)
        screen.frame(FRAME)
        pack(screen.control)  # (as the page is first sent)
        _unsent(screen)
        screen.start()  # (the clock's own loop doesn't run here: the frames are played below)
        session.sent = 0
        times = []
        unsent = 0
        for frame in range(1, FRAMES + 1):
            start = time.perf_counter()
            case.act(screen, frame)
            screen.frame(FRAME)
            times.append(time.perf_counter() - start)
            unsent += _unsent(screen)
        screen.stop()
    return Result(
        sum(times) / FRAMES * 1000, max(times) * 1000, (session.sent + unsent) / FRAMES / 1024
    )


def _unsent(screen: GameScreen) -> int:
    """Return the bytes of what the frame changed but sent nothing for (not timed)."""
    patch, _, _ = ObjectPatch.from_diff(screen.control, screen.control, control_cls=BaseControl)
    message = patch.to_message()
    return len(pack(message)) if len(message) > 1 else 0


def profile(name: str) -> int:
    """Run the case called ``name`` under pyinstrument and print where the time went."""
    from pyinstrument import Profiler  # noqa: PLC0415 - only needed here

    case = next((case for case in CASES if case.name == name), None)
    if case is None:
        print(f"No case called {name!r}: {', '.join(case.name for case in CASES)}")
        return 1
    with Profiler() as profiler:
        measure(case)
    print(profiler.output_text(unicode=False, color=False))
    return 0


def pace() -> float:
    """Return the milliseconds this computer takes to diff and pack a fixed canvas's updates.

    The best of several tries: the computer's speed at Flet's work, not what else it's doing.
    """

    def shapes(shift: float) -> list[cv.Shape]:
        paint = ft.Paint(color="#403E5D")
        return [
            cv.Rect((n % 20) * 36.0 + shift, (n // 20) * 36.0, 31.7, 31.7, paint=paint)
            for n in range(200)
        ]

    def once() -> float:
        canvas = cv.Canvas(shapes=shapes(0))
        pack(ft.Container(canvas))  # (as first sent)
        start = time.perf_counter()
        for shift in range(1, 6):
            canvas.shapes = shapes(shift)
            patch, _, _ = ObjectPatch.from_diff(canvas, canvas, control_cls=BaseControl)
            pack(patch.to_message())
        return time.perf_counter() - start

    return min(once() for _ in range(7)) * 1000


def budgets(case: Case, scale: float) -> tuple[float, float]:
    """Return ``case``'s average and worst-frame budgets on a computer ``scale`` times as slow.

    A slower computer loosens both. A faster one tightens only the average: its
    worst frame is mostly a stall (a shared runner's scheduler, a collection), and
    a stall is no shorter on a faster computer, so that budget never drops below
    its own.
    """
    return case.most_ms * scale, case.worst_budget * max(scale, 1.0)


def main(argv: list[str]) -> int:
    if "--profile" in argv:
        return profile(" ".join(argv[argv.index("--profile") + 1 :]))
    scale = pace() / PACE_MS
    print(f"This computer takes {scale:.2f} times as long as the budgets' own: scaled to match.")
    if not times_count():
        print("On a Mac the times are shown, not budgeted; the sizes still count.")
    over = 0
    for case in CASES:
        got = measure(case)
        most, worst = budgets(case, scale)
        for _ in range(TRIES - 1):  # (a busy computer can stall one frame: try again)
            if (got.ms <= most and got.worst_ms <= worst) or not times_count():
                break
            again = measure(case)
            got = Result(min(got.ms, again.ms), min(got.worst_ms, again.worst_ms), got.kb)
        slow = times_count() and (got.ms > most or got.worst_ms > worst)
        heavy = got.kb > case.most_kb
        over += slow or heavy
        flag = " OVER BUDGET" if slow or heavy else ""
        print(
            f"{case.name:22s} {got.ms:6.2f} ms (at most {most:.3g})"
            f" worst {got.worst_ms:6.2f} (at most {worst:.3g})"
            f" {got.kb:6.2f} KB (at most {case.most_kb:g}){flag}"
        )
    print(f"{over} case(s) over budget" if over else "Every case is within budget.")
    return 1 if over else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
