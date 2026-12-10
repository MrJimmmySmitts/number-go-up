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
CELLAR  # unused variable (numbergoup/games/upgrades.py:19)
LANTERNS  # unused variable (numbergoup/games/upgrades.py:21)
_.row_factory  # unused attribute (numbergoup/storage/schema.py:207)
_.dark_theme  # unused attribute (numbergoup/ui_mobile/views/app.py:58)
_.theme_mode  # unused attribute (numbergoup/ui_mobile/views/app.py:59)
_.on_app_lifecycle_state_change  # unused attribute (numbergoup/ui_mobile/views/app.py:60)
_.remember_variant  # unused method (numbergoup/ui_mobile/views/game_view.py:80)
_.prize_earned  # unused method (numbergoup/ui_mobile/views/game_view.py:101)
_.remember_variant  # unused method (numbergoup/ui_qt/arcade/keeper.py:59)
_.prize_earned  # unused method (numbergoup/ui_qt/arcade/keeper.py:79)
_.mouseDoubleClickEvent  # unused method (numbergoup/ui_qt/calendar/notes.py:44)
_.hasHeightForWidth  # unused method (numbergoup/ui_qt/quests/card.py:88)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:83)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:177)
_.strip_width  # unused attribute (tests/test_phone_arcade.py:553)
_.away  # unused attribute (tests/test_phone_arcade.py:683)
_.pointed  # unused method (tests/test_qt_arcade.py:57)
_.away  # unused attribute (tests/test_qt_bricks.py:105)
_.velocity  # unused attribute (tests/test_qt_bricks.py:139)
_.next_at  # unused attribute (tests/test_qt_store.py:96)
ICON_BACKGROUND  # unused variable (tools/make_icons.py:30)
_.handle_starttag  # unused method (tools/quest_from_html.py:86)
_.handle_endtag  # unused method (tools/quest_from_html.py:99)
_.handle_data  # unused method (tools/quest_from_html.py:122)
