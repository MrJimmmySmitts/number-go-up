"""Names vulture would call unused that are used: generated, then checked by hand.

Qt and Flet call overridden handlers and read attributes set on their
controls; enum members and dataclass fields are read by name. Regenerate with
``python tools/audit/dead.py --allow`` after checking each new finding.
"""

# ruff: noqa
# mypy: ignore-errors

TOP_LEFT  # unused variable (numbergoup/domain/corner.py:15)
created  # unused variable (numbergoup/domain/journal.py:62)
created  # unused variable (numbergoup/domain/notes.py:41)
created  # unused variable (numbergoup/domain/tasks.py:32)
CELLAR  # unused variable (numbergoup/games/upgrades.py:19)
LANTERNS  # unused variable (numbergoup/games/upgrades.py:21)
_.row_factory  # unused attribute (numbergoup/storage/schema.py:103)
_.dark_theme  # unused attribute (numbergoup/ui_mobile/views/app.py:80)
_.theme_mode  # unused attribute (numbergoup/ui_mobile/views/app.py:81)
_.on_app_lifecycle_state_change  # unused attribute (numbergoup/ui_mobile/views/app.py:82)
_.keyReleaseEvent  # unused method (numbergoup/ui_qt/arcade/view.py:153)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/arcade/view.py:175)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/tavern/slot.py:82)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/tavern/slot.py:167)
ICON_BACKGROUND  # unused variable (tools/make_icons.py:30)
