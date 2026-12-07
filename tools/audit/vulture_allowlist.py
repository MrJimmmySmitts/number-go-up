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
created  # unused variable (numbergoup/domain/tasks.py:35)
_.pointed  # unused method (numbergoup/games/brick_court.py:157)
_.aimed  # unused method (numbergoup/games/brick_court.py:164)
_.pointed  # unused method (numbergoup/games/mines.py:119)
_.released  # unused method (numbergoup/games/pinball.py:204)
_.pointed  # unused method (numbergoup/games/snake.py:132)
_.pointed  # unused method (numbergoup/games/snake_levels/crawl.py:190)
_.pointed  # unused method (numbergoup/games/store.py:285)
CELLAR  # unused variable (numbergoup/games/upgrades.py:19)
LANTERNS  # unused variable (numbergoup/games/upgrades.py:21)
_.row_factory  # unused attribute (numbergoup/storage/schema.py:141)
_.dark_theme  # unused attribute (numbergoup/ui_mobile/views/app.py:55)
_.theme_mode  # unused attribute (numbergoup/ui_mobile/views/app.py:56)
_.on_app_lifecycle_state_change  # unused attribute (numbergoup/ui_mobile/views/app.py:57)
_.remember_variant  # unused method (numbergoup/ui_mobile/views/game_view.py:80)
_.prize_earned  # unused method (numbergoup/ui_mobile/views/game_view.py:101)
_.remember_variant  # unused method (numbergoup/ui_qt/arcade/keeper.py:57)
_.prize_earned  # unused method (numbergoup/ui_qt/arcade/keeper.py:77)
_.hasHeightForWidth  # unused method (numbergoup/ui_qt/quests/card.py:89)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:83)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:177)
_.strip_width  # unused attribute (tests/test_phone_arcade.py:547)
_.pointed  # unused method (tests/test_qt_arcade.py:57)
ICON_BACKGROUND  # unused variable (tools/make_icons.py:30)
