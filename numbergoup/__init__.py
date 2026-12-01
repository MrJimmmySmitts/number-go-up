"""Number Go Up: a loot table of life tasks that levels you up, beside a journal and notes.

Needs Python 3.10 or newer and uses only the standard library.

Everything is saved as you go, to an SQLite database:

* Windows: ``%APPDATA%\\NumberGoUp\\numbergoup.db``
* macOS:   ``~/Library/Application Support/NumberGoUp/numbergoup.db``
* Linux:   ``~/.local/share/numbergoup/numbergoup.db``

Set the ``NUMBERGOUP_DATA_DIR`` environment variable to keep it somewhere else.
A copy of the database is made once a day into a ``backups`` folder beside it
(the last seven are kept), and sound effects are generated into ``sounds``.
Data from the app's earlier name, Daybook, is copied across on first run.

The package is laid out in layers, each depending only on the ones before it:
``domain`` and ``catalogue`` (records and rules), ``storage`` (the database),
``service`` (the operations the UI calls), ``sound``, ``ui`` (Tkinter) and
``main`` (start-up).
"""
