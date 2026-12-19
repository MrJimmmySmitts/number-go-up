"""Tests for merging (``sync``): simulated devices editing apart, then syncing."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

os.environ.setdefault("NUMBERGOUP_SILENT", "1")  # never play sounds while testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checks import add_default_tasks

from numbergoup.catalogue import catalogue_uid
from numbergoup.domain.constants import DATABASE_NAME
from numbergoup.domain.notes import NoteColour
from numbergoup.domain.settings import CHARACTER_NAME
from numbergoup.service.book import Book
from numbergoup.storage.database import Database
from numbergoup.sync import peers
from numbergoup.sync.changes import Change, changes_since
from numbergoup.sync.merge import merge

TODAY = date(2026, 12, 3)
DISHES = "Do the dishes"


class Ticks:
    """A shared wall clock that moves on a millisecond every time it's read.

    So whichever device edits later always has the later stamp, as in real life.
    """

    def __init__(self) -> None:
        self.millis = 1_800_000_000_000

    def __call__(self) -> int:
        self.millis += 1
        return self.millis


class Device:
    """One copy of a profile."""

    def __init__(self, folder: Path) -> None:
        self.database = Database(folder / DATABASE_NAME)
        self.book = Book(self.database, clock=lambda: TODAY)
        add_default_tasks(self.book)

    @property
    def id(self) -> str:
        return self.database.clock.device

    def changes(self, since: str = "") -> list[Change]:
        return self.book.changes_since(since)

    def task_id(self, title: str) -> int:
        return self.book.tasks.find(title)[0].task.id

    def content(self) -> dict[str, Any]:
        """Everything that syncs, by uid, without local ids or stamps."""
        connection = self.database.connection
        tasks = {
            row[0]: tuple(row[1:])
            for row in connection.execute(
                "SELECT uid, title, rarity, skills, archived, starred, weekdays FROM tasks"
            )
        }
        journal = {
            row[0]: tuple(row[1:])
            for row in connection.execute(
                "SELECT uid, entry_date, position, text FROM journal_entries"
            )
        }
        notes = {
            row[0]: tuple(row[1:])
            for row in connection.execute("SELECT uid, title, body, colour FROM notes")
        }
        logs = {
            row[0]: row[1]
            for row in connection.execute(
                "SELECT l.uid, group_concat(a.skill || '=' || a.amount) FROM logs l"
                " LEFT JOIN awards a ON a.log_id = l.id GROUP BY l.id"
            )
        }
        name = self.book.setting(CHARACTER_NAME, None)
        return {"tasks": tasks, "journal": journal, "notes": notes, "logs": logs, "name": name}

    def close(self) -> None:
        self.book.close()


class MergeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)  # last: after every device is closed
        patcher = mock.patch("numbergoup.domain.clock.wall_millis", Ticks())
        patcher.start()
        self.addCleanup(patcher.stop)
        root = Path(self._dir.name)
        self.desktop = self.device(root / "desktop")
        self.phone = self.device(root / "phone")

    def device(self, folder: Path) -> Device:
        folder.mkdir()
        made = Device(folder)
        self.addCleanup(made.close)
        return made

    def sync(self, *devices: Device) -> None:
        """Sync every pair both ways, twice (the second round carries re-scored journals)."""
        for _ in range(2):
            for a in devices:
                for b in devices:
                    if a is not b:
                        b.book.merge(a.changes(), source=a.id)

    def assert_same(self, *devices: Device) -> None:
        first = devices[0].content()
        for other in devices[1:]:
            self.assertEqual(other.content(), first)
        first_xp = devices[0].book.progress.character()
        for other in devices[1:]:
            self.assertEqual(other.book.progress.character(), first_xp)

    # ----- the basics -----

    def test_fresh_devices_already_agree_on_the_catalogue(self) -> None:
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(
            len(self.phone.content()["tasks"]), self.phone.book.tasks.catalogue_size() + 1
        )

    def test_changes_on_each_side_reach_the_other(self) -> None:
        self.desktop.book.journal.add(TODAY, "from the desktop")
        self.phone.book.journal.add(TODAY, "from the phone")
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        note = self.desktop.book.notes.save(None, "Shopping", ["eggs"], NoteColour.GREEN)
        new = self.phone.book.tasks.add(
            "Feed the cat",
            self.phone.book.tasks.find(DISHES)[0].task.rarity,
            self.phone.book.tasks.find(DISHES)[0].task.skills,
        )
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        texts = {entry.text for entry in self.desktop.book.journal.entries_on(TODAY)}
        self.assertEqual(texts, {"from the desktop", "from the phone"})
        self.assertEqual(self.phone.book.notes.all()[0].id is not None, True)
        self.assertTrue(self.desktop.book.tasks.find("Feed the cat"))
        self.assertTrue(self.desktop.book.tasks.completed_today())
        del note, new

    def test_the_journal_is_rescored_with_both_devices_bullets(self) -> None:
        for text in ("one", "two"):
            self.desktop.book.journal.add(TODAY, text)
        for text in ("three", "four"):
            self.phone.book.journal.add(TODAY, text)
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(
            self.desktop.book.journal.state(TODAY), self.phone.book.journal.state(TODAY)
        )
        self.assertEqual(len(self.phone.book.journal.entries_on(TODAY)), 4)

    # ----- conflicts -----

    def test_the_later_edit_wins(self) -> None:
        self.desktop.book.tasks.rename(self.desktop.task_id(DISHES), "Dishes (desktop)")
        self.phone.book.tasks.rename(self.phone.task_id(DISHES), "Dishes (phone)")
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        uid = catalogue_uid(DISHES)
        self.assertEqual(self.desktop.content()["tasks"][uid][0], "Dishes (phone)")

    def test_done_on_the_phone_then_undone_on_the_desktop(self) -> None:
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        self.sync(self.desktop, self.phone)
        self.assertTrue(self.desktop.book.tasks.completed_today())
        self.desktop.book.tasks.undo_log(self.desktop.task_id(DISHES))
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(self.phone.book.tasks.completed_today(), [])

    def test_undone_then_done_again_elsewhere_counts(self) -> None:
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        self.phone.book.tasks.undo_log(self.phone.task_id(DISHES))
        self.desktop.book.tasks.log(self.desktop.task_id(DISHES))  # later than the undo
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(len(self.phone.book.tasks.completed_today()), 1)

    def test_a_delete_wins_over_an_earlier_edit(self) -> None:
        note = self.desktop.book.notes.save(None, "List", ["milk"], NoteColour.BLUE)
        self.sync(self.desktop, self.phone)
        phone_note = self.phone.book.notes.all()[0]
        self.phone.book.notes.save(phone_note.id, "List", ["milk", "bread"], NoteColour.BLUE)
        self.desktop.book.notes.delete(note.id)  # later than the phone's edit
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(self.phone.book.notes.all(), [])

    def test_an_edit_after_a_delete_brings_it_back(self) -> None:
        note = self.desktop.book.notes.save(None, "List", ["milk"], NoteColour.BLUE)
        self.sync(self.desktop, self.phone)
        self.desktop.book.notes.delete(note.id)
        phone_note = self.phone.book.notes.all()[0]
        self.phone.book.notes.save(phone_note.id, "List", ["milk", "jam"], NoteColour.BLUE)
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(len(self.desktop.book.notes.all()), 1)

    def test_a_deleted_task_is_archived_not_removed(self) -> None:
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        self.sync(self.desktop, self.phone)
        self.desktop.book.tasks.delete(self.desktop.task_id(DISHES))
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        self.assertEqual(self.phone.book.tasks.find(DISHES), [])
        self.assertEqual(len(self.phone.book.tasks.completed_today()), 1, "its XP stays")

    def test_only_shared_settings_sync(self) -> None:
        self.phone.book.set_setting(CHARACTER_NAME, "Allo")
        self.phone.book.set_setting("theme", "dark")
        self.desktop.book.set_setting("theme", "light")
        self.sync(self.desktop, self.phone)
        self.assertEqual(self.desktop.book.setting(CHARACTER_NAME, None), "Allo")
        self.assertEqual(self.desktop.book.setting("theme", None), "light")
        self.assertEqual(self.phone.book.setting("theme", None), "dark")

    # ----- repeated, partial and out-of-order syncs -----

    def test_merging_twice_changes_nothing(self) -> None:
        self.phone.book.journal.add(TODAY, "once")
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        changes = self.phone.changes()
        first = self.desktop.book.merge(changes, source=self.phone.id)
        self.assertGreater(first.applied, 0)
        before = self.desktop.content()
        again = merge(self.desktop.database, changes, source=self.phone.id)
        self.assertEqual((again.applied, again.rejected), (0, 0))
        self.assertEqual(self.desktop.content(), before)

    def test_order_and_splitting_dont_matter(self) -> None:
        self.phone.book.journal.add(TODAY, "a")
        entry = self.phone.book.journal.add(TODAY, "b")
        self.phone.book.journal.update(entry.id, "b, changed")
        note = self.phone.book.notes.save(None, "Gone", ["x"], NoteColour.PINK)
        self.phone.book.notes.delete(note.id)
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        self.phone.book.set_setting(CHARACTER_NAME, "Allo")
        changes = self.phone.changes()
        reversed_device = self.device(Path(self._dir.name) / "reversed")
        split_device = self.device(Path(self._dir.name) / "split")
        self.desktop.book.merge(changes)
        reversed_device.book.merge(list(reversed(changes)))
        for start in range(0, len(changes), 7):
            split_device.book.merge(list(reversed(changes[start : start + 7])))
        self.assert_same(self.desktop, reversed_device, split_device)
        self.assertEqual(self.desktop.content()["notes"], {})

    def test_merged_rows_keep_their_stamps(self) -> None:
        """A merged row isn't a new change here: it keeps the sender's stamp."""
        self.sync(self.desktop, self.phone)
        note = self.phone.book.notes.save(None, "Kept", ["x"], NoteColour.PINK)
        sent = [c for c in self.phone.changes() if c.kind == "note"]
        self.desktop.book.merge(self.phone.changes())
        here = [c for c in self.desktop.changes() if c.kind == "note"]
        self.assertEqual(here, sent)
        self.assertTrue(here[0].stamp.endswith(self.phone.id))
        del note

    def test_a_deleted_bullet_goes_and_its_day_is_rescored(self) -> None:
        for text in ("one", "two", "three"):
            self.desktop.book.journal.add(TODAY, text)
        self.sync(self.desktop, self.phone)
        first = self.desktop.book.journal.entries_on(TODAY)[0]
        self.desktop.book.journal.delete(first.id)
        result = self.phone.book.merge(self.desktop.changes(), source=self.desktop.id)
        self.assertEqual(result.journal_days, {TODAY})
        self.assert_same(self.desktop, self.phone)
        texts = [entry.text for entry in self.phone.book.journal.entries_on(TODAY)]
        self.assertEqual(len(texts), 2)
        self.assertNotIn(first.text, texts)
        self.assertEqual(
            self.desktop.book.journal.state(TODAY), self.phone.book.journal.state(TODAY)
        )

    def test_a_tombstone_for_a_task_archives_it(self) -> None:
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        uid = catalogue_uid(DISHES)
        assert uid is not None
        older = Change("deleted", uid, "0", {"of": "task"})
        self.assertEqual(self.phone.book.merge([older]).applied, 0, "the task is newer")
        tombstone = Change("deleted", uid, self.desktop.database.clock.next(), {"of": "task"})
        self.assertEqual(self.phone.book.merge([tombstone]).applied, 1)
        self.assertEqual(self.phone.book.tasks.find(DISHES), [])
        self.assertEqual(len(self.phone.book.tasks.completed_today()), 1, "its XP stays")

    def test_logs_must_match_their_task_and_day(self) -> None:
        uid = catalogue_uid(DISHES)
        stamp = self.desktop.database.clock.next()
        day = str(TODAY)
        bad = [
            Change("log", f"{uid}@never", stamp, {"task": uid, "day": "never", "awards": {}}),
            Change("log", f"{uid}@2026-01-01", stamp, {"task": uid, "day": day, "awards": {}}),
            Change("log", f"{uid}@{day}", stamp, {"task": uid, "day": day, "awards": []}),
            Change("mystery", "m", stamp, {}),
        ]  # fmt: skip
        result = self.phone.book.merge(bad)
        self.assertEqual((result.applied, result.rejected), (0, len(bad)))
        self.assertEqual(self.phone.book.tasks.completed_today(), [])

    def test_bad_changes_are_rejected_and_the_rest_merge(self) -> None:
        good = Change(
            "setting", CHARACTER_NAME, self.phone.database.clock.next(), {"value": '"Allo"'}
        )
        stamp = self.phone.database.clock.next()
        bad = [
            Change(
                "log",
                f"nobody@{TODAY}",
                stamp,
                {"task": "nobody", "day": str(TODAY), "awards": {}},
            ),
            Change("setting", "theme", stamp, {"value": '"dark"'}),
            Change("journal", "x", stamp, {"text": "no date"}),
            Change("deleted", "x", stamp, {"of": "everything"}),
            Change(
                "note",
                "y",
                stamp,
                {"title": "t", "body": None, "colour": "blue", "created_at": "", "updated_at": ""},
            ),
            Change(
                "note",
                "z",
                stamp,
                {
                    "title": "t",
                    "body": "[]",
                    "colour": "orange",
                    "created_at": "",
                    "updated_at": "",
                },
            ),
        ]
        result = self.desktop.book.merge([*bad, good])
        self.assertEqual((result.applied, result.rejected), (1, len(bad)))
        self.assertEqual(self.desktop.book.setting(CHARACTER_NAME, None), "Allo")
        self.assertEqual(self.desktop.content()["notes"], {})

    def test_a_notes_bullet_levels_sync(self) -> None:
        """Levels travel inside the bullets, so a device from before them still syncs it."""
        note = self.desktop.book.notes.save(
            None, "Trip", ["Pack", "tent", "pegs"], NoteColour.GREEN, [0, 1, 2]
        )
        self.sync(self.desktop, self.phone)
        on_phone = self.phone.book.notes.all()[0]
        self.assertEqual(on_phone.outline(), ((0, "Pack"), (1, "tent"), (2, "pegs")))
        # A device from before levels saves the note again: its bullets come with no tabs.
        uid = self.desktop.database.connection.execute(
            "SELECT uid FROM notes WHERE id = ?", (note.id,)
        ).fetchone()[0]
        (change,) = [c for c in self.desktop.changes() if c.uid == uid]
        older = Change("note", uid, self.phone.database.clock.next(), {
            **change.data, "body": '["Pack", "tent", "pegs", "rope"]'
        })  # fmt: skip
        self.phone.book.merge([older])
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        outline = self.desktop.book.notes.all()[0].outline()
        self.assertEqual(outline, ((0, "Pack"), (0, "tent"), (0, "pegs"), (0, "rope")))

    def test_journal_bullet_levels_sync_and_an_older_device_keeps_them(self) -> None:
        top = self.desktop.book.journal.add(TODAY, "Walked the dogs")
        under = self.desktop.book.journal.add(TODAY, "the long way", top.id, 1)
        self.sync(self.desktop, self.phone)
        shown = [(e.level, e.text) for e in self.phone.book.journal.entries_on(TODAY)]
        self.assertEqual(shown, [(0, "Walked the dogs"), (1, "the long way")])
        self.assertEqual(self.phone.book.journal.state(TODAY).bullets, 1, "one top bullet")
        # A device from before levels changes the bullet: its change has no level.
        uid = self.desktop.database.connection.execute(
            "SELECT uid FROM journal_entries WHERE id = ?", (under.id,)
        ).fetchone()[0]
        (change,) = [c for c in self.desktop.changes() if c.uid == uid]
        self.assertEqual(change.data["level"], 1, "the level travels")
        older = {key: value for key, value in change.data.items() if key != "level"}
        stamp = self.phone.database.clock.next()
        self.phone.book.merge([Change("journal", uid, stamp, {**older, "text": "the long way!"})])
        self.sync(self.desktop, self.phone)
        self.assert_same(self.desktop, self.phone)
        entry = self.desktop.book.journal.entry(under.id)
        self.assertEqual((entry.level, entry.text), (1, "the long way!"), "its level kept")

    def test_a_journal_level_out_of_range_is_refused(self) -> None:
        entry = self.desktop.book.journal.add(TODAY, "Walked the dogs")
        (change,) = [c for c in self.desktop.changes() if c.kind == "journal"]
        for hostile in (4, -1, "1; DROP TABLE tasks", 1.5, None):
            with self.subTest(level=hostile):
                stamp = self.desktop.database.clock.next()
                bad = Change("journal", change.uid, stamp, {**change.data, "level": hostile})
                self.assertEqual(self.phone.book.merge([bad]).rejected, 1)
        self.assertEqual(self.desktop.book.journal.entry(entry.id).level, 0)

    def test_sql_in_a_change_stays_text(self) -> None:
        """A change's text never becomes SQL: names come from the code, values are parameters."""
        hostile = "x'); DROP TABLE tasks; --"
        self.phone.book.journal.add(TODAY, hostile)
        stamp = self.phone.database.clock.next()
        sneaky = [
            Change("deleted", "x", stamp, {"of": "tasks; DROP TABLE tasks; --"}),
            Change("deleted", "x' OR '1'='1", stamp, {"of": "journal"}),
        ]
        tasks_before = self.desktop.content()["tasks"]
        result = self.desktop.book.merge([*self.phone.changes(), *sneaky])
        self.assertEqual(result.rejected, 1, "a deletion of an unknown kind")
        self.assertEqual(self.desktop.content()["tasks"], tasks_before, "the tasks are all there")
        texts = [entry[-1] for entry in self.desktop.content()["journal"].values()]
        self.assertIn(hostile, texts, "stored as it was written")

    def test_changes_survive_being_sent(self) -> None:
        self.phone.book.tasks.log(self.phone.task_id(DISHES))
        for change in self.phone.changes():
            self.assertEqual(Change.from_dict(change.as_dict()), change)
        for raw in (
            None,
            {},
            {"kind": "task", "uid": "u", "stamp": "nope", "data": {}},
            {"kind": "spell", "uid": "u", "stamp": "", "data": {}},
        ):
            with self.assertRaises(ValueError):
                Change.from_dict(raw)

    # ----- linked devices -----

    def test_a_third_device_gets_changes_relayed_with_older_stamps(self) -> None:
        tablet = self.device(Path(self._dir.name) / "tablet")
        connection = self.desktop.database.connection

        def send(to: Device) -> None:
            since = peers.synced_to(connection, to.id)
            batch = self.desktop.changes(since)
            to.book.merge(batch, source=self.desktop.id)
            if batch:
                with self.desktop.database.transaction() as writing:
                    peers.record_sent(writing, to.id, "Tablet", max(c.stamp for c in batch))

        self.phone.book.journal.add(TODAY, "written on the phone, not yet synced")
        send(tablet)
        self.desktop.book.journal.add(TODAY, "newer, on the desktop")
        send(tablet)  # the tablet is now past the phone's (older) stamp
        self.desktop.book.merge(self.phone.changes(), source=self.phone.id)
        send(tablet)
        texts = {entry.text for entry in tablet.book.journal.entries_on(TODAY)}
        self.assertIn("written on the phone, not yet synced", texts)
        self.assertEqual([p.name for p in peers.peers(connection)], ["Tablet"])
        with self.assertRaises(ValueError):
            peers.record_sent(connection, "short", "x", "")
        with self.desktop.database.transaction() as writing:
            peers.forget(writing, tablet.id)
        self.assertEqual(peers.peers(connection), [])

    def test_a_task_edited_after_it_was_done_still_brings_its_log(self) -> None:
        """The task's change is newer than its log's, so tasks have to merge first."""
        dishes = self.phone.book.tasks.find(DISHES)[0].task
        cat = self.phone.book.tasks.add("Feed the cat", dishes.rarity, dishes.skills)
        self.phone.book.tasks.log(cat.id)
        self.phone.book.tasks.rename(cat.id, "Feed the cats")  # after the log: a newer stamp
        result = self.desktop.book.merge(self.phone.changes(), source=self.phone.id)
        self.assertEqual(result.rejected, 0)
        done = [done.task.title for done in self.desktop.book.tasks.completed_today()]
        self.assertEqual(done, ["Feed the cats"])
        self.assert_same(self.desktop, self.phone)

    def test_an_older_devices_change_keeps_the_fields_it_doesnt_know(self) -> None:
        self.desktop.book.tasks.set_dated(self.desktop.task_id(DISHES), 15)
        self.sync(self.desktop, self.phone)
        self.assertEqual(self.phone.book.tasks.find(DISHES)[0].task.month_day, 15)
        self.phone.book.tasks.rename(self.phone.task_id(DISHES), "Dishes, monthly")
        (change,) = [c for c in self.phone.changes() if c.uid == catalogue_uid(DISHES)]
        older = {k: v for k, v in change.data.items() if k not in ("month_day", "month",
                                                                   "due_from")}  # fmt: skip
        self.desktop.book.merge([replace(change, data=older)])
        (task,) = [s.task for s in self.desktop.book.tasks.find("Dishes, monthly")]
        self.assertEqual(task.month_day, 15, "left out, so kept")
        self.phone.book.tasks.set_dated(self.phone.task_id("Dishes, monthly"), 20)
        self.sync(self.desktop, self.phone)
        self.assertEqual(self.desktop.book.tasks.find("Dishes, monthly")[0].task.month_day, 20,
                         "sent, so changed")  # fmt: skip

    def test_a_merge_rewinds_the_other_devices_only_when_it_applied_something(self) -> None:
        tablet = self.device(Path(self._dir.name) / "tablet")
        connection = self.desktop.database.connection
        sent_up_to = max(change.stamp for change in self.desktop.changes())
        with self.desktop.database.transaction() as writing:
            peers.record_sent(writing, tablet.id, "Tablet", sent_up_to)
        self.phone.book.journal.add(TODAY, "for the tablet too")
        changes = self.phone.changes()
        self.desktop.book.merge(changes, source=self.phone.id)
        rewound = peers.synced_to(connection, tablet.id)
        self.assertLess(rewound, min(c.stamp for c in changes if c.kind == "journal"),
                        "the tablet gets the phone's changes from the desktop")  # fmt: skip
        with self.desktop.database.transaction() as writing:
            peers.record_sent(writing, tablet.id, "Tablet", sent_up_to)
        self.desktop.book.merge(changes, source=self.phone.id)  # nothing new
        self.assertEqual(peers.synced_to(connection, tablet.id), sent_up_to)

    def test_only_changes_since_are_read(self) -> None:
        connection = self.phone.database.connection
        everything = changes_since(connection)
        latest = max(change.stamp for change in everything)
        self.assertEqual(changes_since(connection, latest), [])
        self.phone.book.journal.add(TODAY, "new")
        kinds = sorted(change.kind for change in changes_since(connection, latest))
        self.assertEqual(kinds, ["journal", "log"])


if __name__ == "__main__":
    unittest.main()
