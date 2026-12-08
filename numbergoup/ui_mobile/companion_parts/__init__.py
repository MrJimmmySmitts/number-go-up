"""The phone companion's parts, one concern each (no toolkit); ``ui_mobile.companion`` joins them.

Each is mixed into :class:`~numbergoup.ui_mobile.companion.Companion` and says at
its top what it uses from the rest of it, so mypy checks they fit:
``open_profile`` (the profiles and the open one, behind one lock), ``linking``
(pairing, giving a profile to a computer, syncing), ``everyday`` (Today,
Records, the journal and sound) and ``games`` (coin, Side Quests, the games and
the Greenhouse).
"""
