from test_vault_safety import add_note, app, make  # noqa: F401


def test_quick_capture_saves_an_encrypted_note(app):
    db, d = make()
    window, _ = app()
    window.quick_capture.text.setPlainText("first line\nrest")
    window.quick_capture.save()
    row = db.get_all_notes()[0]
    note = window.service.load(row["id"])
    assert (note.title, note.body) == ("first line", "first line\nrest")
    assert "first" not in row["title"] and db.get_config("capture_draft") == ""
