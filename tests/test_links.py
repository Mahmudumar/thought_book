from datetime import date

from PySide6.QtWidgets import QInputDialog

from scripts import links, organize
from test_vault_safety import app, make  # noqa: F401


def test_connections():
    notes = [(2, "Beta", "see [[ alpha ]]"), (1, "Alpha", "")]
    rows = organize.connections(1, "Alpha", "[[beta]] [[Gamma]] [[gamma]]", notes)
    assert [r[1] for r in rows] == [2, None, 2]


def test_daily_note_is_created_once(app):
    make()
    window, _ = app()
    links.daily(window)
    first = window.current_note_id
    window.create_new_note()
    links.daily(window)
    assert window.current_note_id == first
    assert window.title_entry.text() == date.today().isoformat()


def test_opening_a_linked_note(app, monkeypatch):
    make()
    window, _ = app()
    target = window.service.create("Target", "here").note_id
    source = window.service.create("Source", "[[target]]").note_id
    links.open_note(window, source)
    monkeypatch.setattr(QInputDialog, "getItem",
                        lambda *a: (a[3][0], True))
    links.show(window)
    assert window.current_note_id == target


def test_note_days():
    days = links.note_days(["2026-12-23", "20261224", "Ideas", None])
    assert days == {date(2026, 12, 23)}


def test_a_past_day_gets_its_own_date(app):
    make()
    window, _ = app()
    links.daily(window, date(2026, 1, 5))
    assert window.title_entry.text() == "2026-01-05"
    assert window.editor.toPlainText().startswith("05 January 2026")
