"""sketchkit: 2D drawing in a game's own units, for any toolkit.

The core has no dependencies:

* :mod:`sketchkit.sketch` - the :class:`~sketchkit.sketch.Sketch` interface that
  drawing code draws with, and points.
* :mod:`sketchkit.fit` - how a game's units sit on an area of pixels.
* :mod:`sketchkit.palette` - a theme's colours by name.
* :mod:`sketchkit.camera` - a zoomable, movable view of a big game.

Back ends, each needing its toolkit (``sketchkit[qt]``, ``sketchkit[flet]``):

* :mod:`sketchkit.qt` - :class:`~sketchkit.qt.sketch.QtSketch`, painting with a QPainter.
* :mod:`sketchkit.flet` - :class:`~sketchkit.flet.canvas.CanvasSketch`, drawing on
  a Flet canvas and sending only the shapes that changed each frame.
"""
