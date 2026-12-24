"""Version history."""

from scripts import access, backup, history_ui, recovery
from scripts.database_manager import MAX_VERSIONS
from test_vault_safety import PW, app, make, unlock  # noqa: F401


def service(app):
    make()
    window, _ = app()
    return window, window.service


def bodies(service, note_id):
    return [v.body for v in service.history(note_id)]


def test_first_change_after_opening_keeps_what_was_there(app):
    window, s = service(app)
    note = s.create("a", "original").note_id
    s.load(note)
    s.save(note, "a", "original plus")
    s.save(note, "a", "original plus more")
    assert bodies(s, note) == ["original"]


def test_typing_a_new_note_makes_no_history(app):
    _, s = service(app)
    note = s.create("a", "").note_id
    for text in ("h", "he", "hel", "hello"):
        s.save(note, "a", text)
    assert bodies(s, note) == []


def test_large_removal_and_overwrite_are_always_kept(app):
    _, s = service(app)
    long = "important paragraph " * 30
    note = s.create("a", long).note_id
    s.save(note, "a", "")
    s.save(note, "a", "x" * 600)
    s.save(note, "a", "y" * 600)  # same length, all replaced
    assert bodies(s, note) == ["x" * 600, long]


def test_interval(app, monkeypatch):
    from scripts import notes
    clock = [1000.0]
    monkeypatch.setattr(notes.time, "monotonic", lambda: clock[0])
    _, s = service(app)
    note = s.create("a", "one").note_id
    s.save(note, "a", "one two")
    clock[0] += notes.KEEP_EVERY
    s.save(note, "a", "one two three")
    assert bodies(s, note) == ["one two"]


def test_unchanged_note_is_not_rewritten(app):
    window, s = service(app)
    saved = s.create("a", "same")
    again = s.save(saved.note_id, "a", "same", expected=saved.stored)
    assert again.stored == saved.stored and bodies(s, saved.note_id) == []


def test_history_is_encrypted_and_capped_keeping_the_oldest(app):
    window, s = service(app)
    note = s.create("secret title", "very secret 0").note_id
    for i in range(MAX_VERSIONS + 20):
        s.load(note)
        s.save(note, "secret title", f"very secret {i + 1}")
    found = bodies(s, note)
    assert len(found) == MAX_VERSIONS and found[-1] == "very secret 0"
    assert found[0] == f"very secret {MAX_VERSIONS + 19}"
    raw = " ".join(str(tuple(r)) for r in window.db.conn.execute(
        "SELECT * FROM note_versions"))
    assert "secret" not in raw


def test_restore_keeps_what_it_replaces(app):
    window, s = service(app)
    note = s.create("a", "first").note_id
    s.load(note)
    s.save(note, "b", "second")
    s.restore_version(note, s.history(note)[0].version_id)
    loaded = s.load(note)
    assert (loaded.title, loaded.body) == ("a", "first")
    assert bodies(s, note) == ["second", "first"]


def test_dialog_restores_into_the_editor(app):
    window, s = service(app)
    window.current_note_id = s.create("a", "first").note_id
    window.display_note_content()
    window.editor.setPlainText("oops")
    window.auto_save_note()
    dialog = history_ui.HistoryDialog(window, window.current_note_id)
    dialog.compare.setChecked(True)
    assert "− first" in dialog.view.toPlainText() and "+ oops" in dialog.view.toPlainText()
    dialog.restore()
    window.display_note_content()
    assert window.editor.toPlainText() == "first"


def test_purge_and_delete_history_remove_versions(app):
    window, s = service(app)
    a = s.create("a", "1").note_id
    b = s.create("b", "1").note_id
    for note in (a, b):
        s.load(note)
        s.save(note, "t", "2")
    window.db.delete_note(a)
    assert bodies(s, a) == ["1"]  # Trash keeps it
    window.db.purge_note(a)
    window.db.delete_versions(b)
    assert not window.db.conn.execute("SELECT 1 FROM note_versions").fetchone()


def test_survives_password_change_recovery_and_backup(app, tmp_path):
    window, s = service(app)
    db = window.db
    note = s.create("a", "old text").note_id
    s.load(note)
    s.save(note, "a", "new text")
    key = recovery.create(db, window.lock.crypto.dek)
    access.change(db, window.lock.crypto, PW, "another long password")
    assert bodies(s, note) == ["old text"]
    recovery.reset_password(db, window.lock.crypto, key, "a third password")
    assert bodies(s, note) == ["old text"]
    path = str(tmp_path / "b.tbbackup")
    backup.create(db.conn, path, "backup password")
    db.delete_versions(note)
    backup.restore(db.conn, path, "backup password")
    assert bodies(s, note) == ["old text"]
