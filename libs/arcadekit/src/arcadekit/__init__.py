"""arcadekit: a small core for 2D arcade games, with no toolkit and no dependencies.

* :mod:`arcadekit.core` - a game's rules move on in fixed steps
  (:class:`~arcadekit.core.ArcadeGame`), with seeded randomness, so a game played
  from the same seed with the same inputs always plays out the same
  (:func:`~arcadekit.core.replay`); :class:`~arcadekit.core.Stepper` turns real
  time into steps.
* :mod:`arcadekit.vector` - 2D vectors (``y`` grows downwards, as on screen).
* :mod:`arcadekit.collide` - a ball against walls, boxes and posts, moved in
  small enough steps that it can never pass through anything.
* :mod:`arcadekit.flipper` - a pinball flipper that strikes the ball as it swings.

A UI only draws a game and passes it the player's input; see ``sketchkit`` for
drawing one.
"""
