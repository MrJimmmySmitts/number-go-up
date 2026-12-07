"""Brick Breaker's spec: The Forge (its own game, imported), in the app's cabinet (no toolkit).

The rules, the drawing, the keys and the touches are The Forge's
(:data:`theforge.spec.SPEC`); the app keeps Brick Breaker's cabinet (its key,
name and icon, so the scores noted before stay its), and brings its own
smith: the character's level, rather than the forge's own progress, and the
cosmetics worn as the trim. A blade Fine or better earns a prize box.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

from arcadeshell.spec import GameSpec
from theforge.classic import Bricks
from theforge.forge.game import Forge
from theforge.modes import fine_blades
from theforge.modes import make as make_forge
from theforge.smith import Smith
from theforge.spec import SPEC as FORGE_SPEC
from theforge.trim import Trim

from numbergoup.games.arcade.player import Player
from numbergoup.games.cabinets import Cabinet
from numbergoup.games.prizes.catalogue import Cosmetic, Slot
from numbergoup.shelf.named import named


def trim_of(worn: Mapping[Slot, Cosmetic]) -> Trim:
    """Return the forge's trim: the colour of each of Brick Breaker's cosmetics worn."""

    def colour(slot: Slot) -> str | None:
        return worn[slot].colour if slot in worn else None

    return Trim(
        ball=colour(Slot.BALL),
        paddle=colour(Slot.PADDLE),
        finish=colour(Slot.BLOCKS),
        backdrop=colour(Slot.BACKDROP),
        trail=colour(Slot.TRAIL),
        shatter=colour(Slot.SHATTER),
    )


def smith_of(player: Player) -> Smith:
    """Return who's at the forge: the character's level, in what they wear."""
    return Smith(level=player.level, trim=trim_of(player.worn))


def make(seed: int, variant: str, player: Player | None = None) -> Bricks | Forge:
    """Return a new game of ``variant`` (the forge, or the classic) for ``player``."""
    return make_forge(seed, variant, smith_of(player or Player()))


TOUCH_HELP = (
    "Slide a finger along the strip under the play area to move the paddle.",
    "Tap the play area, or the strip, to serve.",
    "Forge: each wall is a blade. Break ore and carbon to raise its quality; slag, cracks"
    " and rust lower it, and can be left standing. The ball heats up away from the"
    " paddle, which makes every block count more: tap Quench to cool it.",
    "Your character's level makes the smith stronger, and each blade Fine or better earns"
    " a prize box.",
    "Classic: clear both walls of bricks with three balls.",
    "Once it's over, tap the play area to play again.",
)
"""How to play, on the phone: The Forge's, with the app's level and prizes."""

SPEC: GameSpec[Bricks | Forge] = replace(
    FORGE_SPEC,
    **named(Cabinet.BRICKS),
    make=make,
    prizes=fine_blades,
    touch_help=TOUCH_HELP,
)
"""The Forge as Brick Breaker: a box for each blade Fine or better."""
