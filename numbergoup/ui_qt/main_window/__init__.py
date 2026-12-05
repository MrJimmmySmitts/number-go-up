"""The main window's parts (Qt), one concern each; :mod:`numbergoup.ui_qt.app` puts them together.

Most are objects the window builds and holds (its panels, pages, layout, phones,
status line), each taking a small host interface from :mod:`numbergoup.ui_qt.host`
or plain callbacks. The rest are the window's own parts, mixed into it: what
other components may call on it, a concern a module (``refreshing``,
``unlocking``, ``navigation``, ``task_actions``, ``side_windows``). Each says at
its top what it uses from the rest of the window, so mypy checks they fit.
"""
