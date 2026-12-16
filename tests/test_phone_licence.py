"""Tests for the full version on the phone: view-only tabs and the key screen.

A key arriving by sync is tested with the services, in ``test_licence``.

The page is a stand-in (see ``phone_fakes``); nothing here needs a phone.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from checks import TEST_PRIVATE, TEST_PUBLIC, of_type

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import flet as ft
    from phone_fakes import FakeHost, find, texts

    from numbergoup.ui_mobile.views.places import (
        COFFERS,
        FULL_VERSION,
        JOURNAL,
        QUEST_BOARD,
        where,
    )
except ImportError:  # the phone UI is optional on the desktop
    ft = None  # type: ignore[assignment]

from sealbox.keys import ScryptCost
from sealbox.licence import Licence, make_key, new_signing_key

from numbergoup import licensing
from numbergoup.licensing import Feature
from numbergoup.ui_mobile.companion import Companion
from numbergoup.wording.licence import locked_text

TODAY = date(2026, 12, 10)
PASSWORD = "correct horse battery"  # a test profile's password
QUICK = ScryptCost(n=2**10)


def key(private: bytes = TEST_PRIVATE) -> str:
    return make_key(private, Licence(licensing.FULL, 5, TODAY), licensing.STYLE)


@unittest.skipIf(ft is None, "Flet isn't installed")
class PhoneLicenceTests(unittest.TestCase):
    def setUp(self) -> None:
        from numbergoup.ui_mobile.views import app
        from numbergoup.ui_mobile.views.app_parts import syncing

        patcher = mock.patch.object(licensing, "public_key", return_value=TEST_PUBLIC)
        patcher.start()
        self.addCleanup(patcher.stop)
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.companion = Companion(Path(self._dir.name), cost=QUICK, clock=lambda: TODAY)
        self.addCleanup(self.companion.lock)
        self.companion.create("Allo", PASSWORD)
        syncs = mock.patch.object(syncing, "AutoSync")
        syncs.start()
        self.addCleanup(syncs.stop)
        self.page = mock.MagicMock()
        self.page.navigation_bar = None
        self.app = app.PhoneApp(self.page, self.companion)
        self.host = FakeHost(self.companion)

    def shown(self) -> list[str]:
        return texts(self.app._body.content)

    def test_the_full_versions_tabs_are_view_only_until_unlocked(self) -> None:
        self.app.show_main()
        for place, feature in FULL_VERSION.items():
            self.app.go(place)
            self.assertIn(locked_text(feature), self.shown())
            group = self.app._screens[where(place)[0]]
            column = of_type(group.holder.content, ft.Column)
            self.assertTrue(column.controls[1].disabled, "its controls are off; it can be read")
        self.app.go(JOURNAL)
        self.assertFalse(any("full version" in text for text in self.shown()))

        self.companion.enter_licence(key())
        self.app.go(QUEST_BOARD)
        self.assertNotIn(locked_text(Feature.QUEST_BOARD), self.shown())

    def test_the_key_screen_refuses_then_unlocks_then_removes(self) -> None:
        from numbergoup.ui_mobile.views.licence_view import licence_screen

        forger, _ = new_signing_key()
        screen = licence_screen(self.host)
        field = find(screen, ft.TextField, label="Licence key")
        unlock = find(screen, ft.FilledButton)
        field.value = key(forger)
        unlock.on_click(None)
        self.assertTrue(any("isn't genuine" in text for text in texts(screen)))
        self.assertIsNone(self.companion.licence())

        field.value = key()
        unlock.on_click(None)
        self.assertEqual(self.companion.licence(), Licence(licensing.FULL, 5, TODAY))
        self.assertFalse(field.visible)
        self.assertTrue(any("key no. 5" in text for text in texts(screen)))

        remove = find(screen, ft.TextButton, content="Remove the key")
        remove.on_click(None)
        self.assertIsNone(self.companion.licence())
        self.assertEqual(self.companion.locked_features(), frozenset(Feature))
        self.assertTrue(field.visible)

    def test_the_menu_and_a_banner_open_the_key_screen(self) -> None:
        self.app.show_main()
        self.page.appbar.actions[-1].items[1].on_click(None)  # Full version
        self.assertIn("Full version", self.shown())
        self.app.go(COFFERS)
        banner_button = find(self.app._body.content, ft.TextButton, content="Unlock")
        banner_button.on_click(None)
        self.assertIn("Full version", self.shown())


if __name__ == "__main__":
    unittest.main()
