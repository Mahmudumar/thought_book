from scripts import organize
from test_navigation import shown, start
from test_vault_safety import app  # noqa: F401


def test_parse_and_match():
    words, filters = organize.parse_query("plan tag:#Work is:pinned after:2026-01-01 re:x")
    assert words == "plan re:x"
    note = {"id": 1, "updated_at": "2026-02-01 10:00:00"}
    assert organize.matches(note, filters, {"work"}, set(), {1})
    assert not organize.matches(note, filters, set(), set(), {1})


def test_filtering_and_highlighting(app):
    window, a, b = start(app)
    window.notes_list_search.setText("tag:work")
    assert shown(window) == [a]
    window.handle_note_selection(window.notes_list_widget.item(0))
    window.notes_list_search.setText("about")
    assert len(window.editor.extraSelections()) == 1
    window.notes_list_search.clear()
    assert window.editor.extraSelections() == []
