from PySide6.QtCore import Qt

from scripts import navigation, organize
from test_vault_safety import app, make  # noqa: F401


def start(app):
    make()
    window, _ = app()
    a = window.service.create("a", "about #work").note_id
    b = window.service.create("b", "plain").note_id
    window.refresh_notes_list()
    return window, a, b


def shown(window):
    items = window.notes_list_widget
    return [items.item(i).data(Qt.UserRole) for i in range(items.count())]


def test_views_filter_the_list(app):
    window, a, b = start(app)
    navigation.choose(window, "#work")
    assert shown(window) == [a]
    organize.toggle_pin(window.db, b)
    navigation.choose(window, "pinned")
    assert shown(window) == [b]
    window.notes_list_search.setText("about")
    assert shown(window) == []  # search stays inside the view
    window.notes_list_search.clear()
    window.create_new_note()
    assert window.view == "all"


def test_locked_pane_shows_no_tags(app):
    window, *_ = start(app)
    assert window.nav.count() == 8
    navigation.clear(window)
    assert window.nav.count() == 0


def test_favourites(app):
    window, a, b = start(app)
    window.handle_note_selection(window.notes_list_widget.item(0))  # b, newest
    window.favourite_action.trigger()
    navigation.choose(window, "favourites")
    assert shown(window) == [b]
    assert window.notes_list_widget.item(0).text().startswith("★ ")
    window.favourite_action.trigger()
    assert shown(window) == []
