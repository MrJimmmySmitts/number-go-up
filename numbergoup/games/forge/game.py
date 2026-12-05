"""The forge: Brick Breaker's next version, the rules (no toolkit).

The paddle and the ball play as in the classic (:mod:`numbergoup.games.brick_court`).
What's new:

* **Each wall is a blade.** Its quality starts at 50; each block broken moves it
  (:mod:`numbergoup.games.forge.blade`). A wall is cleared when every block that
  must be broken is gone (bad blocks may stand), and the blade is finished with
  a grade and its bonus. Then the next commission waits on the paddle.
* **Blocks take damage**: the smith's Arm a hit, so carbon takes a few. Anvil
  stone never breaks.
* **Heat.** The ball warms a level every couple of seconds off the paddle (more
  with Temper) and cools on touching it; heat multiplies every block's quality,
  good and bad. **Quench** (down, or S) cools it at once, three times a wall.
* **Cracks and rust spread.** Breaking a crack runs one into a block beside it;
  rust left standing spreads into a block beside it every few seconds. Where
  each will go is chosen ahead, so Eye can show it.
* A run goes on, commission after commission, until the last ball is lost.

The score: each block's points when broken, and each blade's grade bonus.
"""

from __future__ import annotations

from collections.abc import Sequence

from arcadekit.core import STEPS_A_SECOND, Control

from numbergoup.games.brick_court import Brick, BrickCourt
from numbergoup.games.forge.blade import HOTTEST, START, Grade, grade_of, tempered
from numbergoup.games.forge.blocks import Block, Kind
from numbergoup.games.forge.commissions import HANDMADE, Commission, read
from numbergoup.games.forge.generate import generate
from numbergoup.games.forge.stats import SmithStats

QUENCHES = 3  # a wall
RUST_STEPS = STEPS_A_SECOND * 6  # how often rust spreads, with the ball in play
SPREADERS = (Kind.CRACK, Kind.RUST)
NEIGHBOURS = ((0, -1), (1, 0), (0, 1), (-1, 0))


class Forge(BrickCourt):
    """One run at the forge: commission after commission, until the balls run out."""

    def __init__(
        self,
        seed: int,
        stats: SmithStats | None = None,
        commissions: Sequence[Commission] = HANDMADE,
    ) -> None:
        """Start a run with ``stats`` (the plain smith if none), at the first commission."""
        stats = stats or SmithStats()
        super().__init__(seed, stats.paddle_width, stats.balls)
        self.stats = stats
        self.commissions = tuple(commissions)
        self.commission = self.commissions[0] if self.commissions else generate(0, self.random)
        self.blocks: dict[Brick, Block] = {}
        self.quality = START
        self.away = 0  # steps since the ball last left the paddle
        self.quenches = QUENCHES
        self.rust_in = RUST_STEPS  # steps until rust next spreads
        self.spread: dict[Brick, Brick] = {}  # where each crack or rust spreads next
        self.blades: list[Grade] = []  # the blades finished, in order
        self._build()
        self.rest()

    # ----- what the UI reads -----

    @property
    def heat(self) -> int:
        """Return the ball's heat: 0 (cold) to :data:`~numbergoup.games.forge.blade.HOTTEST`."""
        if self.serving:
            return 0
        return min(self.away // self.stats.heat_steps, HOTTEST)

    @property
    def grade(self) -> Grade:
        """Return the grade the blade on the anvil would get now."""
        return grade_of(self.quality)

    def warnings(self) -> list[Brick]:
        """Return the blocks that Eye shows a crack or rust will spread into."""
        shown = {Kind.RUST: self.stats.sees_rust, Kind.CRACK: self.stats.sees_cracks}
        return sorted(
            target
            for source, target in self.spread.items()
            if source in self.blocks and shown.get(self.blocks[source].kind, False)
        )

    # ----- input -----

    def pressed(self, control: Control) -> None:
        """Quench on down; otherwise as the court."""
        if control is Control.DOWN:
            self.quench()
            return
        super().pressed(control)

    def quench(self) -> bool:
        """Cool a warm ball at once (three times a wall); return whether it did."""
        if self.serving or self.over or not self.heat or not self.quenches:
            return False
        self.quenches -= 1
        self.away = 0
        return True

    # ----- the rules -----

    def serve(self) -> None:
        """Serve a cold ball."""
        if self.serving:
            self.away = 0
        super().serve()

    def has_block(self, brick: Brick) -> bool:
        """Return whether a block (anvil stone too) is at ``brick``."""
        return brick in self.blocks

    def strike(self, brick: Brick) -> bool:
        """Do the smith's Arm to the block; break it if its health runs out."""
        block = self.blocks[brick]
        if not block.kind.breakable:
            return False
        if block.harm(self.stats.damage):
            self._break(brick, block)
        return True

    def on_paddle(self) -> None:
        """Cool the ball on the paddle."""
        self.away = 0

    def in_play(self) -> None:
        """Warm the ball, and spread rust when it's time."""
        self.away += 1
        self.rust_in -= 1
        if self.rust_in <= 0:
            self.rust_in = RUST_STEPS
            self._spread(Kind.RUST)

    def wall_done(self) -> bool:
        """Return whether every block that must be broken is gone."""
        return not any(block.kind.needed for block in self.blocks.values())

    def finish_wall(self) -> None:
        """Finish the blade (its grade and bonus), and set up the next commission."""
        grade = self.grade
        self.blades.append(grade)
        self.score += grade.bonus
        self.wall += 1
        self.commission = self.commission_for(self.wall)
        self._build()

    def commission_for(self, wall: int) -> Commission:
        """Return the ``wall``-th commission (1 first): handmade, then generated."""
        if wall <= len(self.commissions):
            return self.commissions[wall - 1]
        return generate(wall - len(self.commissions) - 1, self.random)

    def _break(self, brick: Brick, block: Block) -> None:
        del self.blocks[brick]
        self.broken.append(brick)
        self.score += block.kind.points
        self.quality = tempered(self.quality, block.kind.quality, self.heat)
        target = self.spread.pop(brick, None)
        if block.kind is Kind.CRACK and target is not None and self._spoilable(target):
            self.blocks[target] = Block(Kind.CRACK)
        self._plan()

    def _spread(self, kind: Kind) -> None:
        """Spread each ``kind`` block into where it was going."""
        for source in sorted(self.blocks):
            target = self.spread.get(source)
            if self.blocks[source].kind is kind and target and self._spoilable(target):
                self.blocks[target] = Block(kind)
        self._plan()

    def _plan(self) -> None:
        """Choose where each crack and rust spreads next, keeping choices still good."""
        for source in sorted(self.blocks):
            if self.blocks[source].kind not in SPREADERS:
                self.spread.pop(source, None)
                continue
            if self._spoilable(self.spread.get(source)):
                continue
            x, y = source
            near = [(x + dx, y + dy) for dx, dy in NEIGHBOURS]
            choices = [cell for cell in near if self._spoilable(cell)]
            if choices:
                self.spread[source] = choices[self.random.randrange(len(choices))]
            else:
                self.spread.pop(source, None)
        for source in [s for s in self.spread if s not in self.blocks]:
            del self.spread[source]

    def _spoilable(self, cell: Brick | None) -> bool:
        block = self.blocks.get(cell) if cell is not None else None
        return block is not None and block.kind.needed

    def _build(self) -> None:
        self.blocks = read(self.commission)
        self.quality = START
        self.away = 0
        self.quenches = QUENCHES
        self.rust_in = RUST_STEPS
        self.spread = {}
        self._plan()
