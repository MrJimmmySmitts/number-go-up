# arcadekit

A small core for 2D arcade games: no toolkit, no dependencies.

- `arcadekit.core`: `ArcadeGame` (subclass it: `update()` each fixed step, `pressed()` / `pointed()` for input), `Phase`, `Control`, the `Stepper` that turns real time into steps, and `replay()` to play a recorded game again exactly.
- `arcadekit.vector`: `Vec`.
- `arcadekit.collide`: `Ball`, `Wall`, `Box`, `Post` and `move()`, which never lets a fast ball pass through a thin wall.
- `arcadekit.flipper`: a pinball `Flipper`.

Install for development: `python -m pip install -e libs/arcadekit`. Tests: `python -m pytest libs/arcadekit/tests`.
