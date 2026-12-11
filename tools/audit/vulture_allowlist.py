"""Names vulture would call unused that are used: generated, then checked by hand.

Qt and Flet call overridden handlers and read attributes set on their
controls; enum members and dataclass fields are read by name. Regenerate with
``python tools/audit/dead.py --allow`` after checking each new finding.
"""

# ruff: noqa
# mypy: ignore-errors

TOP_LEFT  # unused variable (numbergoup/domain/corner.py:15)
GROUNDWORK  # unused variable (numbergoup/domain/quest_forge.py:49)
_.handle_starttag  # unused method (numbergoup/domain/quest_guide.py:75)
_.handle_endtag  # unused method (numbergoup/domain/quest_guide.py:88)
_.handle_data  # unused method (numbergoup/domain/quest_guide.py:111)
_.row_factory  # unused attribute (numbergoup/storage/schema.py:213)
_.dark_theme  # unused attribute (numbergoup/ui_mobile/views/app.py:68)
_.theme_mode  # unused attribute (numbergoup/ui_mobile/views/app.py:69)
_.on_app_lifecycle_state_change  # unused attribute (numbergoup/ui_mobile/views/app.py:70)
_.dark_theme  # unused attribute (numbergoup/ui_mobile/views/app_parts/core.py:88)
_.reverse_duration  # unused attribute (numbergoup/ui_mobile/views/app_parts/screens.py:93)
_.remember_variant  # unused method (numbergoup/ui_mobile/views/game_view.py:80)
_.prize_earned  # unused method (numbergoup/ui_mobile/views/game_view.py:101)
_.remember_variant  # unused method (numbergoup/ui_qt/arcade/keeper.py:59)
_.prize_earned  # unused method (numbergoup/ui_qt/arcade/keeper.py:79)
_.mouseDoubleClickEvent  # unused method (numbergoup/ui_qt/calendar/notes.py:53)
_.wheelEvent  # unused method (numbergoup/ui_qt/gallery/card_grid.py:42)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:94)
_.mouseMoveEvent  # unused method (numbergoup/ui_qt/square/slot.py:188)
_.strip_width  # unused attribute (tests/test_phone_arcade.py:553)
_.away  # unused attribute (tests/test_phone_arcade.py:683)
_.pointed  # unused method (tests/test_qt_arcade.py:58)
_.away  # unused attribute (tests/test_qt_bricks.py:105)
_.velocity  # unused attribute (tests/test_qt_bricks.py:139)
_.next_at  # unused attribute (tests/test_qt_store.py:96)
