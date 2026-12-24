"""Focus mode, word count and Markdown export."""

from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QFileDialog, QInputDialog, QLabel, QLineEdit, QMessageBox)

from scripts.store import STORE
from scripts import (backup, copies, extras, finding, folder_ui, graph, history_ui, links,
                     organize, templates_ui,
                     themes, trash, vault,
                     writing)


def install(app):
    counter = QLabel()
    app.statusArea.addPermanentWidget(counter)

    def update_count():
        n = len(app.editor.toPlainText().split())
        counter.setText(f"{n} words · {max(1, round(n / 200))} min read" if n else "")

    app.editor.textChanged.connect(update_count)
    # lock/load block editor signals, so also refresh on note clicks
    app.notes_list_widget.itemClicked.connect(lambda _: update_count())

    def toggle_focus(on):
        for pane in app.panes:
            pane.setVisible(not on)
        if not on:  # leave a hidden sidebar hidden
            app.nav.setVisible(QSettings(*STORE).value("ui/sidebar", True, type=bool))

    focus = QAction("Focus Mode", app, checkable=True)
    focus.setShortcut("F11")
    focus.toggled.connect(toggle_focus)

    def export():
        text = app.editor.toPlainText()
        if not text.strip():
            return
        ok = QMessageBox.question(
            app, "Export note",
            "The exported file will NOT be encrypted. Continue?")
        if ok != QMessageBox.Yes:
            return
        path, _ = QFileDialog.getSaveFileName(
            app, "Export note", "note.md", "Markdown (*.md)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"# {app.title_entry.text()}\n\n{text}\n")

    export_action = QAction("Export Note…", app)
    export_action.setShortcut("Ctrl+E")
    export_action.triggered.connect(export)

    menu = app.menuArea.addMenu("Tools")
    menu.addAction(focus)
    menu.addAction(export_action)
    _install_organize(app, menu)
    _install_library(app, menu)
    writing.install(app, menu, app.view_menu)
    finding.install(app, app.help_menu)

    bin_action = QAction("Trash…", app)
    bin_action.triggered.connect(lambda: (app.flush_autosave(), trash.show(app)))
    menu.addAction(bin_action)
    extras.install(app, menu)
    themes.install(app, menu)


def _install_library(app, menu):
    """History, folders and templates."""
    for label, shortcut, action in (
            ("Today's Note", "Ctrl+Shift+D", links.daily),
            ("Calendar…", "Ctrl+Shift+C", links.calendar),
            ("Related Notes…", "", links.related),
            ("Note Graph…", "Ctrl+Shift+G", graph.show),
            ("Duplicate Note", "", copies.duplicate),
            ("Import Note…", "", copies.import_file),
            ("Linked Notes…", "Ctrl+Shift+L", links.show),
            ("Version History…", "Ctrl+Shift+H", history_ui.show),
            ("Move to Folder…", "Ctrl+Shift+M", folder_ui.move_note),
            ("New Folder…", "", folder_ui.new),
            ("New from Template…", "Ctrl+Shift+T", templates_ui.show),
            ("Save Note as Template…", "", templates_ui.save_current)):
        item = QAction(label, app)
        item.setShortcut(shortcut)
        item.triggered.connect(lambda *_, f=action: f(app))
        menu.addAction(item)


def _install_organize(app, menu):
    def pin():
        app.flush_autosave()
        if app.current_note_id is None:
            return
        organize.toggle_pin(app.db, app.current_note_id)
        app.refresh_notes_list()
        app.select_note(app.current_note_id)

    def by_tag():
        app.flush_autosave()
        app.get_all_notes_with_contents()
        found = organize.tags(
            app.service.readable(n["content"]) for n in app.notes)
        if not found:
            QMessageBox.information(app, "Tags", "Type #something in a note to tag it.")
            return
        tag, ok = QInputDialog.getItem(app, "Filter by tag", "Tag:", found, 0, False)
        if ok:
            app.notes_list_search.setText(f"#{tag}")

    def ask_password(title):
        text, ok = QInputDialog.getText(app, title, "Backup password:", QLineEdit.Password)
        return text if ok else ""

    def make_backup():
        app.flush_autosave()
        path, _ = QFileDialog.getSaveFileName(
            app, "Back up notes", "notes.tbbackup", "Backup (*.tbbackup)")
        if not path:
            return
        password = ask_password("Choose a backup password")
        if len(password) < 8 or ask_password("Type it again") != password:
            QMessageBox.warning(app, "Backup", "Use at least 8 characters, typed the same twice.")
            return
        try:
            backup.create(app.db.conn, path, password)
            app.inform_user("Backup saved.")
        except Exception as e:
            QMessageBox.critical(app, "Backup failed", str(e))

    def restore_backup():
        app.flush_autosave()
        path, _ = QFileDialog.getOpenFileName(
            app, "Restore backup", extras.BACKUPS, "Backup (*.tbbackup)")
        if not path:
            return
        ok = QMessageBox.question(
            app, "Restore backup",
            "This replaces ALL current notes and your app password with those "
            "in the backup. Continue?")
        if ok != QMessageBox.Yes:
            return
        try:
            backup.snapshot(app.db.conn, extras.BACKUPS, app.lock.crypto.dek)
            password = backup.password_for(path, lambda automatic: ask_password(
                "App password when this backup was made" if automatic
                else "Backup password"))
            if not password:
                return
            backup.restore(app.db.conn, path, password)
        except Exception:
            QMessageBox.critical(app, "Restore failed",
                                 "Wrong password or damaged file. Nothing was changed.")
            return
        # match the settings to the restored database
        vault.upgrade(app.db)
        protected = vault.mode(app.db) == vault.PASSWORD
        app.settings_manager.require_password = protected
        if not protected:
            app.settings_manager.autolock_enabled = False
        app.autosave_timer.stop()
        app.current_note_id = None
        app.lock.lock_DEK()  # quitting must not write into the restored database
        QMessageBox.information(app, "Restored", "The app will close. Open it again.")
        QApplication.quit()

    def favourite():
        app.flush_autosave()
        if app.current_note_id is None:
            return
        organize.toggle_favourite(app.db, app.current_note_id)
        app.refresh_notes_list()
        app.select_note(app.current_note_id)

    app.favourite_action = QAction("Add / Remove Favourite", app)
    app.favourite_action.setShortcut("Ctrl+D")
    app.favourite_action.triggered.connect(lambda *_: favourite())
    menu.addAction(app.favourite_action)

    for label, shortcut, action in (
            ("Pin / Unpin Note", "Ctrl+P", pin),
            ("Filter by Tag…", "Ctrl+T", by_tag),
            ("Back Up Notes…", "", make_backup),
            ("Restore Backup…", "", restore_backup)):
        item = QAction(label, app)
        item.setShortcut(shortcut)
        item.triggered.connect(lambda *_, f=action: f())
        menu.addAction(item)
