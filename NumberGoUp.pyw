"""Number Go Up launcher.

Double-click this file to start the app. On Windows, ``.pyw`` files open with
``pythonw`` so no console window appears. The app itself lives in the
``numbergoup`` package beside this file. Pass ``--tk`` for the older Tkinter UI.
"""

from numbergoup.main import main

if __name__ == "__main__":
    raise SystemExit(main())
