from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QLabel, QPushButton, QVBoxLayout, QMessageBox, QDialog, QLineEdit, QCheckBox)

from scripts import access, vault
from scripts.constants import PASS_FILE, APP_PHOTO
from scripts.crypto import Cryptography
from scripts.database_manager import DatabaseManager


class PasswordManager(QDialog):
    def __init__(self, db: DatabaseManager, settings_manager, new=False, change=False, parent=None, new_change=False) -> None:

        super().__init__(parent)
        self.setWindowIcon(QIcon(str(APP_PHOTO)))
        self.parent_app = parent
        self.correct = False
        self.db = db
        self.turning_require_password_back_on = new_change
        self.settings_manager = settings_manager
        self.set_new = new
        self.change_pass = change

        self.password_file = PASS_FILE

        self.hashed = None

        if not self.set_new:
            self.hashed = self.get_hashed()

        self.crypto = Cryptography()

        # do the check from the beginning of the password init
        # check if there are notes in the vault and disallow creating new
        # if self.notes_present():
        #     self.set_new = False

        # NOTE: This is required as the first sanity check.
        

        self.init_ui()

    def pass_hash(self, password):
        """Return the hash of a password"""
        return self.crypto.pass_hash(password)

    def notes_present(self):
        """It is always crucial we must have notes to protect. The only time, password_manager(new=True) is allowed, is when there are no notes in the vault."""
        # XXX: inefficient check, soon to change
        return bool(len(self.db.get_all_notes()))

    def encrypt_note(self, key, note_content: str):
        # TODO
        return self.crypto.encrypt_note(key, note_content)

    def decrypt_note(self, key, encrypted_content):
        # TODO
        return self.crypto.decrypt_note(key, encrypted_content)

    def set_message(self, msg, color="#b50000"):
        """only show message when this func is called"""
        if not msg.strip():
            self.status.hide()
            return

        existing = self.status.text().strip()
        if existing:
            self.status.setText(f"{existing}\n{msg}")
        else:
            self.status.setText(f"{msg}")
        self.status.show()

        print(self.main_layout.children())

    def init_ui(self):
        first = self.set_new and not self.turning_require_password_back_on
        if self.set_new:
            title, action, slot = "Set a password", "Set password", (
                self.okay_new if first else self.okay_enable_protection)
        elif self.change_pass:
            title, action, slot = "Change password", "Change password", self.okay_new_change
        else:
            title, action, slot = "Unlock your notes", "Unlock", self.okay
        self.setWindowTitle(title)
        self.setMinimumWidth(400)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(32, 28, 32, 24)
        self.main_layout.setSpacing(8)
        heading = QLabel(title)
        heading.setObjectName("heading")
        self.status = QLabel()  # hint and welcome text
        self.status.setWordWrap(True)
        self.status.hide()
        self.main_layout.addWidget(heading)
        self.main_layout.addWidget(self.status)

        secrets = []

        def field(label, secret=True):
            box = QLineEdit()
            box.setAccessibleName(label)
            if secret:
                box.setEchoMode(QLineEdit.Password)
                secrets.append(box)
            self.main_layout.addWidget(QLabel(label))
            self.main_layout.addWidget(box)
            return box

        self.old_password_input = self.new_password_input = None
        self.confirm_password_input = self.password_hint_input = None
        if self.change_pass:
            self.old_password_input = field("Current password")
        if self.set_new or self.change_pass:
            self.new_password_input = field(
                f"New password, at least {vault.MIN_PASSWORD} characters")
            self.confirm_password_input = field("Type it again")
            self.password_hint_input = field("Hint (optional, not secret)", secret=False)
        else:
            self.password_input = field("Password")

        show = QCheckBox("Show password")
        show.toggled.connect(lambda on: [
            b.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
            for b in secrets])
        self.main_layout.addWidget(show)

        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        self.main_layout.addWidget(self.error)

        self.save_button = QPushButton(action)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(slot)
        self.cancel_button = QPushButton("Cancel" if self.change_pass or (
            self.set_new and not first) else "Quit")
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.clicked.connect(self.reject)
        self.main_layout.addWidget(self.save_button)
        self.main_layout.addWidget(self.cancel_button)

        if not self.set_new and not self.change_pass:
            forgot = QPushButton("Forgot password?")
            forgot.setAutoDefault(False)
            forgot.clicked.connect(self.forgot_password)
            self.main_layout.addWidget(forgot)
            hint = self.db.get_config("password_hint")
            if hint.strip():
                self.set_message(f"Hint: {hint}")

    def show_error(self, message):
        self.error.setText(message)

    def forgot_password(self):
        from scripts import extras
        extras.recover(self)

    def save_password_hint(self):
        self.settings_manager.password_hint = self.password_hint_input.text()

    def get_hashed(self):
        """Get the stored password hash from the db"""
        def search_db():
            # Attempt 3: get it from the db itself.
            db_stored_hash = str(self.db.get_config("password_hash"))
            if db_stored_hash.strip():
                return db_stored_hash
            else:
                return ""

        stored_hash = search_db()

        return stored_hash or None

    def save_changed(self, old: str, new: str, hint: str = ""):
        """Re-wrap the data key under a new password. Raises on failure,
        leaving the old password in place."""
        access.change(self.db, self.crypto, old, new, hint)

    def okay_new_change(self):
        if not self.validate_inputs():
            return
        old_pass = access.match(self.db, self.old_password_input.text())
        if old_pass is None:
            self.show_error("The current password is wrong.")
            return
        try:
            self.save_changed(old_pass, self.new_password_input.text(),
                              self.password_hint_input.text())
        except Exception as e:
            print(type(e).__name__)
            QMessageBox.critical(
                self, "Error",
                "The password was not changed. Your old password still works.")
            return
        QMessageBox.information(self, "Success", "Password saved successfully.")
        self.accept()

    def okay_new(self):
        """First password of a vault. Never replaces an existing data key."""
        if not self.validate_inputs():
            return
        try:
            access.create(self.db, self.crypto, self.new_password_input.text(),
                          self.password_hint_input.text())
        except access.VaultExists:
            QMessageBox.critical(
                self, "Vault already exists",
                "A new key was not created, so your existing notes stay readable.")
            return
        self.correct = True
        self.new_password_input.clear()
        self.confirm_password_input.clear()
        QMessageBox.information(self, "Password Set", "Password Set")
        self.accept()

    def okay_enable_protection(self):
        """Put a password on a vault that was protected by this device."""
        self.correct = False
        if not self.validate_inputs():
            return
        try:
            access.enable(self.db, self.crypto, self.new_password_input.text(),
                          self.password_hint_input.text())
        except Exception as e:
            print(type(e).__name__)
            QMessageBox.critical(self, "Error", "Protection was not changed.")
            return
        self.correct = True
        self.accept()

    def validate_inputs(self):
        """Rules for choosing a password (not applied when unlocking)."""
        new = self.new_password_input.text()
        if new != self.confirm_password_input.text():
            self.show_error("The two new passwords do not match.")
            return False
        if len(new) < vault.MIN_PASSWORD or not new.strip():
            self.show_error(f"Use at least {vault.MIN_PASSWORD} characters.")
            return False
        return True

    def unlock_DEK(self, password):
        access.open_key(self.db, self.crypto, password)

    def lock_DEK(self):
        self.crypto.lock()

    def matches(self, password):
        return access.match(self.db, password) is not None

    def okay(self):
        typed = self.password_input.text()
        self.password_input.clear()
        wait = access.wait_seconds(self.db)
        if wait:
            self.show_error(f"Too many wrong passwords. Try again in {wait} s.")
            return
        try:
            password = access.unlock(self.db, self.crypto, typed)
            if password is None:
                access.note_failure(self.db)
                wait = access.wait_seconds(self.db)
                self.show_error("Wrong password. Try again"
                                + (f" in {wait} s." if wait else "."))
                return
        except Exception:
            self.crypto.lock()
            self.show_error("The password is right, but the stored key cannot "
                            "be read. Restore a backup.")
            return
        access.clear_failures(self.db)
        self.password = password
        self.correct = True  # only once the key is really open
        self.accept()
