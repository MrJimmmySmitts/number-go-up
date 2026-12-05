# sketchkit

2D drawing in a game's own units, for any toolkit. Write the drawing once against the `Sketch` interface; a back end draws it.

- Core (no dependencies): `sketchkit.sketch` (`Sketch`, `Point`, `XY`), `sketchkit.fit` (`Fit`: scale and centre a game on an area), `sketchkit.palette` (`Palette`, `mix`), `sketchkit.camera` (`Camera`: pinch-zoom and drag for a game bigger than the screen).
- `sketchkit.qt` (`pip install sketchkit[qt]`): `QtSketch` paints with a `QPainter` in a widget's `paintEvent`.
- `sketchkit.flet` (`pip install sketchkit[flet]`): `CanvasSketch` collects plain marks; a `ShapeCache` turns them into canvas shapes, reusing last frame's for unchanged marks so Flet only sends what changed (a still frame sends nothing). Pass `view` to leave out what's out of sight.

```python
sketch = CanvasSketch(
    Fit.of(game.width, game.height, width, height, 8), palette, (0, 0, width, height)
)
draw(sketch, game)  # your drawing code, written against Sketch
shapes = cache.shapes(sketch.marks)  # None if nothing changed
if shapes is not None:
    canvas.shapes = shapes
    canvas.update()
```

Install for development: `python -m pip install -e libs/sketchkit`. Tests: `python -m pytest libs/sketchkit/tests`.
