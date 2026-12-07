r"""Number Go Up: a loot table of life tasks that levels you up, beside a journal and notes.

Needs Python 3.11 or newer, ``cryptography`` and ``PySide6-Essentials``.

Each profile's data is an encrypted SQLite database, saved as you go, in the data folder:

* Windows: ``%APPDATA%\NumberGoUp``
* macOS:   ``~/Library/Application Support/NumberGoUp``
* Linux:   ``~/.local/share/numbergoup``

Set the ``NUMBERGOUP_DATA_DIR`` environment variable to keep it somewhere else.
Each profile gets an encrypted copy once a day in its ``backups`` folder (the last
seven are kept), and sound effects are generated into ``sounds``. Unencrypted data,
including from the app's earlier name, Daybook, is imported into the first profile.

The package is laid out in layers, each depending only on the ones before it:
``domain`` (records and rules); ``catalogue``, ``sealing``, ``palette``, ``square`` and
``games`` (the Town Square's rules);
``storage`` (the database); ``sync`` (merging copies of a profile); ``profiles``,
``service`` (the operations the UI calls) and ``sound``; ``ui_qt`` (the Qt UI) and
``ui_mobile`` (the Android UI, Flet); and ``main`` (start-up). Code shared with
other projects is in the libraries from ``alloworld-kits``: ``arcadekit``,
``sketchkit`` and ``sealbox``.
"""
