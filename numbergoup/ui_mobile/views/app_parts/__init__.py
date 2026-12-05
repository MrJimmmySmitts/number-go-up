"""The phone app's parts (Flet), one concern each; ``views.app`` joins them into the app.

``core`` is what the screens may use (:class:`~numbergoup.ui_mobile.views.host.ScreenHost`'s
basics: the page, the companion, colours, messages, work in the background),
and the other parts build on it: ``screens`` (which screen is showing),
``syncing`` (syncing by itself, and the app coming and going) and ``sound``
(the top bar's sound button). A part that uses another says so at its top, so
mypy checks they fit.
"""
