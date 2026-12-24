import pytest

from scripts import copies, organize
from test_vault_safety import app, make  # noqa: F401


def test_graph_edges_and_related():
    notes = [(1, "A", "[[b]] #work"), (2, "B", "[[a]]"), (3, "C", "#work")]
    assert organize.graph_edges(notes) == [(1, 2)]
    assert organize.related(1, notes) == [3]


def test_read_text(tmp_path):
    good = tmp_path / "a.md"
    good.write_bytes("\ufeffone\r\ntwo".encode())
    assert copies.read_text(good) == "one\ntwo"
    bad = tmp_path / "b.txt"
    bad.write_bytes(b"\0\1")
    with pytest.raises(ValueError):
        copies.read_text(bad)


def test_duplicate_keeps_the_original(app):
    make()
    window, _ = app()
    window.new_note_with("Plan", "steps")
    first = window.current_note_id
    copies.duplicate(window)
    assert window.current_note_id != first
    assert window.title_entry.text() == "Plan (copy)"
    assert window.editor.toPlainText() == "steps"
