from PySide6.QtGui import QAction

import note_app
from scripts import onboarding
from scripts.password_manager import PasswordManager

PW = "correct horse battery staple"


def test_side_preview_and_compact_list(qt, monkeypatch):
    monkeypatch.setattr(note_app.NoteApp, "background_update_check", lambda self: None)

    def choose(self):
        self.new_password_input.setText(PW)
        self.confirm_password_input.setText(PW)
        self.okay_new()
    monkeypatch.setattr(PasswordManager, "exec", choose)
    monkeypatch.setattr(onboarding.Welcome, "exec", lambda self: None)
    app = note_app.NoteApp(qt)
    acts = {a.text(): a for a in app.findChildren(QAction)}
    app.title_entry.setText("first")
    app.editor.setPlainText("hello")
    app.flush_autosave()
    app.refresh_notes_list()

    acts["Preview Side by Side"].setChecked(True)
    app.preview_action.setChecked(True)
    assert not app.editor.isHidden()
    app.preview_action.setChecked(False)
    assert not app.editor.isHidden()

    acts["Compact Note List"].setChecked(True)
    assert "\n" not in app.notes_list_widget.item(0).text()
    app.current_note_id = app.notes_list_widget.item(0).data(256)
    app.colour_note("Red")
    assert app.notes_list_widget.item(0).toolTip() == "Red"

    from PySide6.QtWidgets import QTabWidget
    from scripts.settings_manager import SettingsDialog
    dialog = SettingsDialog(app.db, PasswordManager, parent=app)
    tabs = dialog.findChild(QTabWidget)
    titles = [tabs.tabText(i) for i in range(tabs.count())]
    assert {"General", "Editor", "Privacy", "Storage", "Search", "Shortcuts",
            "Updates", "Licensing"} <= set(titles)
