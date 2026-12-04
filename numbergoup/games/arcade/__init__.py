"""The arcade core every Tavern game is built on (no toolkit).

* :mod:`~numbergoup.games.arcade.core` - a game's rules move on in fixed steps
  (:class:`~numbergoup.games.arcade.core.ArcadeGame`), with seeded randomness, so a
  game played from the same seed with the same inputs always plays out the same;
  :class:`~numbergoup.games.arcade.core.Stepper` turns real time into steps.
* :mod:`~numbergoup.games.arcade.vector` - 2D vectors.
* :mod:`~numbergoup.games.arcade.collide` - a ball against walls, boxes and posts,
  moved in small enough steps that it can never pass through anything.
* :mod:`~numbergoup.games.arcade.scores` - each finished game, kept in the
  ledger, and the best scores worked out from them.

The UI (``ui_qt.arcade``) only draws a game and passes it the player's input.
"""
