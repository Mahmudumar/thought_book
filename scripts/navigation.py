"""The navigation pane: which notes the list shows."""
from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QSplitter

from scripts.store import STORE
from scripts import folder_ui, folders, icons, organize, themes, trash

RECENT = 20
VIEWS = (("all", "All notes"), ("pinned", "Pinned"), ("favourites", "Favourites"),
         ("recent", "Recent"))


def build(app, note_list, editor):
    """Three resizable panes. Sizes and sidebar visibility are remembered."""
    settings = QSettings(*STORE)
    app.view = "all"
    app.nav = QListWidget()
    app.nav.setObjectName("nav")
    app.nav.setMinimumWidth(150)
    app.nav.setIconSize(QSize(14, 14))
    app.nav.itemClicked.connect(lambda item: choose(app, item.data(Qt.UserRole)))
    app.nav.setContextMenuPolicy(Qt.CustomContextMenu)
    app.nav.customContextMenuRequested.connect(
        lambda position: folder_ui.nav_menu(app, position))
    note_list.setMinimumWidth(220)

    splitter = QSplitter()
    splitter.setChildrenCollapsible(False)
    splitter.setHandleWidth(2)
    for pane in (app.nav, note_list, editor):
        splitter.addWidget(pane)
    splitter.setStretchFactor(2, 1)
    splitter.setSizes([170, 280, 750])
    state = settings.value("ui/panes")
    if state:
        splitter.restoreState(state)
    splitter.splitterMoved.connect(
        lambda *_: settings.setValue("ui/panes", splitter.saveState()))
    app.nav.setVisible(settings.value("ui/sidebar", True, type=bool))
    app.panes = [app.nav, note_list]
    return splitter


def add_menu(app, menu):
    action = QAction("Show Sidebar", app, checkable=True)
    action.setShortcut("Ctrl+B")
    action.setChecked(not app.nav.isHidden())

    def show(on):
        app.nav.setVisible(on)
        QSettings(*STORE).setValue("ui/sidebar", on)
    action.toggled.connect(show)
    menu.addAction(action)


def choose(app, view):
    app.flush_autosave()
    if view == "new-folder":
        folder_ui.new(app)
        return
    if view == "trash":
        trash.show(app)
    else:
        app.view = view
    app.refresh_notes_list()
    app.select_note(app.current_note_id)


def clear(app):
    """Tag names are note text: nothing stays on screen while locked."""
    app.view = "all"
    app.nav.clear()


def apply(app, notes):
    """Redraw the pane and return the notes belonging to the current view."""
    tagged = {n["id"]: app.service.tags(n["content"]) for n in notes}
    tags = sorted(set().union(*tagged.values()))
    if app.view.startswith("#") and app.view[1:] not in tags:
        app.view = "all"
    rows = app.service.folders()
    folder = folder_ui.folder_of(app.view)
    if folder is not None and folder not in {r[0] for r in rows}:
        app.view, folder = "all", None

    color = (themes.LIGHT if getattr(app, "light", False) else themes.DARK)["muted"]
    entries = [(view, label, None) for view, label in VIEWS]
    entries += [(folder_ui.view_of(i), "   " * depth + name, "folder")
                for i, depth, name in folders.tree(rows)]
    entries.append(("new-folder", "New folder…", "plus"))
    entries += [(f"#{t}", f"#{t}", None) for t in tags]
    entries.append(("archive", "Archive", None))
    entries.append(("trash", "Trash", None))

    app.nav.clear()
    for view, label, icon in entries:
        item = QListWidgetItem(label)
        item.setData(Qt.UserRole, view)
        if icon:
            item.setIcon(icons.icon(icon, color))
        app.nav.addItem(item)
        if view == app.view:
            app.nav.setCurrentItem(item)

    hidden = organize.archived(app.db)
    if app.view == "archive":
        return [n for n in notes if n["id"] in hidden]
    notes = [n for n in notes if n["id"] not in hidden]
    if folder is not None:
        inside = folders.subtree(rows, folder)
        return [n for n in notes if n["folder_id"] in inside]
    if app.view == "pinned":
        pins = organize.pinned(app.db)
        return [n for n in notes if n["id"] in pins]
    if app.view == "favourites":
        marked = organize.favourites(app.db)
        return [n for n in notes if n["id"] in marked]
    if app.view == "recent":
        return sorted(notes, key=lambda n: n["updated_at"] or "",
                      reverse=True)[:RECENT]
    if app.view.startswith("#"):
        return [n for n in notes if app.view[1:] in tagged[n["id"]]]
    return notes
