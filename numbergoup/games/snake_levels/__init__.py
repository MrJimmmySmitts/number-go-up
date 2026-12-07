"""Snake's open world: enemies, obstacles and the snake's stats from the level (no toolkit).

The classic game is :mod:`numbergoup.games.snake`; this is its next version, a
roguelike with no borders, in parts: :mod:`~numbergoup.games.snake_levels.stats`
(what the character's level gives the snake), :mod:`~numbergoup.games.snake_levels.things`
(the cast), :mod:`~numbergoup.games.snake_levels.enemies` (how the cast moves),
:mod:`~numbergoup.games.snake_levels.pickups` (what the snake eats),
:mod:`~numbergoup.games.snake_levels.effects` (the timed effects),
:mod:`~numbergoup.games.snake_levels.crawl` (the snake's own rules),
:mod:`~numbergoup.games.snake_levels.maps` (chunk maps and the den),
:mod:`~numbergoup.games.snake_levels.landmarks` (the handmade chunks),
:mod:`~numbergoup.games.snake_levels.chunks` (chunks made by ring),
:mod:`~numbergoup.games.snake_levels.world` (the chunks found, as left),
:mod:`~numbergoup.games.snake_levels.view` (what's on screen) and
:mod:`~numbergoup.games.snake_levels.roam` (the rules). See "Snake's open world"
in ``docs/tavern-games.md``.
"""
