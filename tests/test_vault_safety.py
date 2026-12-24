"""One test or more for each data-loss finding in audit/."""
import pathlib

import pytest

import note_app
from scripts import Settings, backup, recovery, vault
from scripts.database_manager import DatabaseManager
from scripts.password_manager import PasswordManager
from scripts.settings_manager import SettingsDialog

PW = "correct horse battery"


def make(password=PW):
    db = DatabaseManager()
    d = PasswordManager(db, Settings(db), new=True)
    d.new_password_input.setText(password)
    d.confirm_password_input.setText(password)
    d.okay_new()
    return db, d


def unlock(db, password):
    d = PasswordManager(db, Settings(db))
    d.password_input.setText(password)
    d.okay()
    return d


def add_note(db, dek, body="secret body"):
    from cryptography.fernet import Fernet
    return db.create_note("t", Fernet(dek).encrypt(body.encode()).decode())


def read_note(db, dek):
    from cryptography.fernet import Fernet
    token = db.conn.execute("SELECT content FROM notes").fetchone()[0]
    return Fernet(dek).decrypt(token).decode()


def legacy_unprotected():
    """What 2.0.0 left on disk with protection switched off."""
    db, d = make()
    d.save_changed(PW, vault.LEGACY_PASSWORD)
    db.conn.execute("DELETE FROM config WHERE key='protection'")
    db.conn.commit()
    add_note(db, d.crypto.dek)
    return db, d.crypto.dek


@pytest.fixture
def app(qt, monkeypatch):
    monkeypatch.setattr(note_app.NoteApp, "background_update_check",
                        lambda self: None)
    prompts = []

    def type_password(self):
        prompts.append(self)
        self.password_input.setText(PW)
        self.okay()
    monkeypatch.setattr(PasswordManager, "exec", type_password)
    return lambda: (note_app.NoteApp(qt), prompts)


# DB-01
def test_unfinished_onboarding_keeps_the_key(app):
    db, d = make()
    add_note(db, d.crypto.dek)
    settings = Settings(db)
    settings.is_first_run, settings.onbrd_stps_completed = True, 4
    before = db.get_config("encDEK")
    window, prompts = app()
    assert db.get_config("encDEK") == before and len(prompts) == 1
    assert read_note(db, window.lock.crypto.dek) == "secret body"


def test_setup_refuses_to_replace_a_key():
    db, d = make()
    before = db.get_config("encDEK")
    _, again = make("another password")
    assert db.get_config("encDEK") == before and not again.correct


def test_setup_refuses_when_notes_exist_without_a_key():
    db = DatabaseManager()
    db.create_note("t", "orphaned")
    make()
    assert not vault.initialized(db)


# DB-02
@pytest.mark.parametrize("failing_key", ["encDEK", "salt", "password_hash",
                                         "password_hint", "protection"])
def test_interrupted_password_change_keeps_old_password(failing_key):
    db, d = make()
    add_note(db, d.crypto.dek)
    db.conn.execute(f"""CREATE TRIGGER boom BEFORE UPDATE ON config
        WHEN NEW.key='{failing_key}' BEGIN SELECT RAISE(ABORT, 'boom'); END""")
    with pytest.raises(Exception, match="boom"):
        d.save_changed(PW, "a brand new password")
    opened = unlock(db, PW)
    assert opened.correct and read_note(db, opened.crypto.dek) == "secret body"


def test_password_change():
    db, d = make()
    d.save_changed(PW, "a brand new password")
    assert unlock(db, "a brand new password").correct
    assert not unlock(db, PW).correct


# DB-03
def test_spaces_are_part_of_the_password():
    db, _ = make("  spaced out  ")
    assert unlock(db, "  spaced out  ").correct
    assert not unlock(db, "spaced out").correct


def test_stray_space_still_opens_as_before():
    db, _ = make()
    assert unlock(db, PW + " ").correct


def test_weak_password_is_refused():
    for weak in ("", "short", "        "):
        db, d = make(weak)
        assert not d.correct and not vault.initialized(db)


def test_failed_unwrap_does_not_unlock():
    db, _ = make()
    db.set_config("salt", "AAAAAAAAAAAAAAAAAAAAAA==")
    d = unlock(db, PW)
    assert not d.correct and d.crypto.dek is None


# DB-04 and SEC-01
def test_legacy_unprotected_vault_moves_to_device_key(app):
    db, dek = legacy_unprotected()
    Settings(db).clear()  # reinstall or new registry
    window, prompts = app()
    assert not prompts and window.lock.crypto.dek == dek
    assert vault.mode(db) == vault.DEVICE
    assert not db.get_config("encDEK") and not db.get_config("password_hash")
    assert read_note(db, dek) == "secret body"


def test_legacy_protected_vault_still_asks(app):
    db, d = make()
    db.conn.execute("DELETE FROM config WHERE key='protection'")
    db.conn.commit()
    Settings(db).require_password = False  # registry cannot switch it off
    window, prompts = app()
    assert len(prompts) == 1 and vault.mode(db) == vault.PASSWORD


def test_failed_device_protection_changes_nothing(monkeypatch):
    db, d = make()
    monkeypatch.setattr(vault.device_key, "protect",
                        lambda data: (_ for _ in ()).throw(OSError("no dpapi")))
    with pytest.raises(OSError):
        vault.set_device(db, d.crypto.dek)
    assert unlock(db, PW).correct


# DB-05 and DB-06
class Parent(note_app.QMainWindow):
    def is_premium_user(self):
        return False


def test_cancelling_enable_password_changes_nothing(monkeypatch):
    db, d = make()
    vault.set_device(db, d.crypto.dek)
    Settings(db).require_password = False
    monkeypatch.setattr(PasswordManager, "exec", lambda self: 0)
    parent = Parent()
    dialog = SettingsDialog(db, PasswordManager, parent=parent)
    dialog.require_password.click()
    assert vault.mode(db) == vault.DEVICE
    assert not Settings(db).require_password
    assert not dialog.require_password.isChecked()


def test_disable_then_enable_keeps_notes(monkeypatch):
    db, d = make()
    add_note(db, d.crypto.dek)

    def answer(self):
        if self.set_new:
            self.new_password_input.setText("second password")
            self.confirm_password_input.setText("second password")
            self.okay_enable_protection()
        else:
            self.password_input.setText(PW)
            self.okay()
    monkeypatch.setattr(PasswordManager, "exec", answer)
    parent = Parent()
    dialog = SettingsDialog(db, PasswordManager, parent=parent)
    dialog.require_password.click()
    assert vault.mode(db) == vault.DEVICE
    dialog.require_password.click()
    opened = unlock(db, "second password")
    assert read_note(db, opened.crypto.dek) == "secret body"


def test_lock_without_a_password_does_nothing(app):
    legacy_unprotected()
    window, prompts = app()
    window.lock_app()
    assert not prompts and window.lock.crypto.dek is not None


# Backups and recovery in the new mode
def test_backup_of_device_vault_opens_on_another_computer(tmp_path):
    db, dek = legacy_unprotected()
    vault.upgrade(db)
    path = str(tmp_path / "a.tbbackup")
    backup.create(db.conn, path, "backup password")
    vault.device_key.KEY_FILE.unlink()  # a different computer
    other = DatabaseManager(str(tmp_path / "other.db"))
    backup.restore(other.conn, path, "backup password")
    opened = unlock(other, "backup password")
    assert read_note(other, opened.crypto.dek) == "secret body"


def test_auto_backup_of_device_vault(tmp_path):
    db, dek = legacy_unprotected()
    vault.upgrade(db)
    path = str(tmp_path / "auto.tbbackup")
    backup.create_auto(db.conn, path, dek)
    other = DatabaseManager(str(tmp_path / "other.db"))
    backup.restore(other.conn, path, "not used")
    assert read_note(other, dek) == "secret body"
    vault.device_key.KEY_FILE.unlink()
    with pytest.raises(Exception):
        backup.restore(other.conn, path, vault.LEGACY_PASSWORD)


def test_recovery_key_works_after_device_key_is_lost():
    db, dek = legacy_unprotected()
    key = recovery.create(db, dek)
    vault.upgrade(db)
    vault.device_key.KEY_FILE.unlink()
    d = PasswordManager(db, Settings(db))
    recovery.reset_password(db, d.crypto, key, "recovered password")
    assert unlock(db, "recovered password").correct
    assert d.crypto.dek == dek and not db.get_config("device_key")


# DB-12
@pytest.mark.parametrize("name", ["deploy.py", "installer_template.py"])
def test_uninstaller_never_wipes_the_chosen_folder(name):
    root = pathlib.Path(__file__).resolve().parent.parent
    assert 'RMDir /r "$INSTDIR"\n' not in (root / name).read_text("utf-8")
