"""The Calendar tab's forms: adding or changing an event, and changing a day note."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from numbergoup.domain.day_notes import DayNote
from numbergoup.domain.events import Event
from numbergoup.ui_mobile.views.forms import DayButton, Form, field
from numbergoup.ui_mobile.views.host import ScreenHost
from numbergoup.ui_mobile.views.row_motion import Fresh

TIME_HINT = "Time (such as 9:30 or 7pm; empty for all day)"


class EventForm:
    """What, when and at what time: a new event on a day, or one to change or delete."""

    def __init__(
        self,
        host: ScreenHost,
        day: date,
        done: Callable[[], None],
        event: Event | None = None,
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for a new event on ``day``, or for changing ``event``.

        ``fresh``, if given, has the event arrive lit once saved, or leave once deleted.
        """
        self.host = host
        self.event = event
        self.fresh = fresh or Fresh(host)
        self.title = field("What", event.title if event else "")
        self.time = field(TIME_HINT, event.time if event else "")
        self.day = DayButton(host, event.day if event else day)
        self.form = Form(
            host,
            "Change the event" if event else "New event",
            [self.title, self.day.control, self.time],
            self.save,
            done=self.fresh.after(done),
            delete=self.delete if event else None,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Add the event, or change it (a refusal is raised for the form to say)."""
        companion, day = self.host.companion, self.day.day or self.host.companion.day_today()
        title, time = self.title.value or "", self.time.value or ""
        if self.event is None:
            saved = companion.add_event(day, title, time)
        else:
            saved = companion.change_event(self.event.id, day, title, time)
        self.fresh.mark(("event", saved.id))

    def delete(self) -> None:
        """Take the event off the calendar."""
        assert self.event is not None
        self.host.companion.delete_event(self.event.id)
        self.fresh.going(("event", self.event.id))


class NoteForm:
    """Changing or deleting a note on a day."""

    def __init__(
        self,
        host: ScreenHost,
        note: DayNote,
        done: Callable[[], None],
        *,
        fresh: Fresh | None = None,
    ) -> None:
        """Build the form for ``note`` (it arrives lit, or leaves, in ``fresh``, if given)."""
        self.host = host
        self.note = note
        self.fresh = fresh or Fresh(host)
        self.text = field("Note", note.text)
        self.form = Form(
            host,
            "Change the note",
            [self.text],
            self.save,
            done=self.fresh.after(done),
            delete=self.delete,
        )

    def show(self) -> None:
        """Pop it up."""
        self.form.show()

    def save(self) -> None:
        """Change the note's text."""
        self.host.companion.change_day_note(self.note.id, self.text.value or "")
        self.fresh.mark(("note", self.note.id))

    def delete(self) -> None:
        """Take the note off its day."""
        self.host.companion.delete_day_note(self.note.id)
        self.fresh.going(("note", self.note.id))
