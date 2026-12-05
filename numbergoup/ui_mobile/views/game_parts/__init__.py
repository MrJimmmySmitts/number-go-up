"""A phone game screen's parts (Flet), one concern each; ``views.game_view`` joins them.

``state`` declares what the screen holds, which the others build on: ``clock``
(the frame loop and redrawing), ``records`` (the best score or time, the variant
picked, noting a finished game), ``touches`` (the play area's taps, holds,
drags and pinches) and ``controls`` (the arrows, the slide strip and the
buttons under the play area). A part that uses another says so at its top, so
mypy checks they fit.
"""
