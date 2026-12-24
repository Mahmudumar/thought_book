from scripts import navigation, organize, writing
from test_navigation import shown, start
from test_vault_safety import app  # noqa: F401


def test_prefix_and_sort():
    assert organize.prefix_lines("a\nb", "- ") == "- a\n- b"
    assert organize.prefix_lines("- a\n- b", "- ") == "a\nb"
    assert organize.prefix_lines("a\nb", "1. ") == "1. a\n2. b"
    notes = [{"id": 1, "title": "b", "updated_at": "2"},
             {"id": 2, "title": "A", "updated_at": "1"}]
    order = lambda mode: [n["id"] for n in organize.sort_notes(notes, mode)]
    assert [order(m) for m, _ in organize.SORTS] == [[2, 1], [1, 2], [1, 2], [2, 1]]


def test_archived_notes_leave_the_other_views(app):
    window, a, b = start(app)
    window.handle_note_selection(window.notes_list_widget.item(0))
    window.archive_action.trigger()
    assert shown(window) == [a]
    navigation.choose(window, "archive")
    assert shown(window) == [b]


def test_bold_and_palette(app):
    window, *_ = start(app)
    window.new_note_with("t", "word")
    window.editor.selectAll()
    writing.wrap(window, "**", "**")
    assert window.editor.toPlainText() == "**word**"
    assert "Command Palette…" in [name for name, _ in writing.commands(window)]
