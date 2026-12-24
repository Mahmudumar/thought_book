"""First-run welcome, shown once after the password has been set."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from scripts import recovery
from scripts.constants import APP_NAME, MAX_NOTE_AMOUNT


class Welcome(QDialog):
    """Three short pages. Closing it early is fine: setup is already complete."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle(f"Welcome to {APP_NAME}")
        self.setMinimumSize(520, 400)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 32, 36, 24)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages)

        self._page("Your notes are locked to you", (
            "Titles, note text, history, folder names and templates are "
            "encrypted on this computer.\n\n"
            "Notes save themselves as you type. A backup is kept each day you "
            "use the app."))

        page = self._page("Keep a way back in", (
            "If you forget your password, only a recovery key can open your "
            "notes. Nobody can reset it for you.\n\n"
            "The key is shown once. Write it down and keep it away from this "
            "computer."))
        self.key_button = QPushButton("Create recovery key")
        self.key_button.setAutoDefault(False)
        self.key_button.clicked.connect(self.create_key)
        self.key_box = QLineEdit()
        self.key_box.setReadOnly(True)
        self.key_box.setAccessibleName("Recovery key")
        self.key_box.hide()
        page.addWidget(self.key_button)
        page.addWidget(self.key_box)
        page.addStretch()

        page = self._page("Start writing", (
            "Ctrl+N  new note\n"
            "Ctrl+Shift+T  new note from a template\n"
            "Ctrl+Shift+H  earlier versions of a note\n"
            "Ctrl+L  lock\n\n"
            "Type #words in a note to tag it."))
        if not app.is_premium_user():
            free = QLabel(f"The free version holds {MAX_NOTE_AMOUNT} notes.")
            free.setObjectName("muted")
            support = QPushButton("See the full version")
            support.setAutoDefault(False)
            support.clicked.connect(app.open_license_buy)
            page.addWidget(free)
            page.addWidget(support, alignment=Qt.AlignLeft)
        page.addStretch()

        row = QHBoxLayout()
        self.step = QLabel()
        self.step.setObjectName("muted")
        self.back = QPushButton("Back")
        self.back.setAutoDefault(False)
        self.back.clicked.connect(lambda: self.go(-1))
        self.forward = QPushButton()
        self.forward.setDefault(True)
        self.forward.clicked.connect(lambda: self.go(1))
        row.addWidget(self.step, 1)
        row.addWidget(self.back)
        row.addWidget(self.forward)
        layout.addLayout(row)
        self.go(0)

    def _page(self, title, text):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignTop)
        for content, name in ((title, "heading"), (text, "")):
            label = QLabel(content)
            label.setObjectName(name)
            label.setWordWrap(True)
            layout.addWidget(label)
        self.pages.addWidget(page)
        return layout

    def go(self, step):
        index = self.pages.currentIndex() + step
        if index >= self.pages.count():
            self.accept()
            return
        self.pages.setCurrentIndex(index)
        last = index == self.pages.count() - 1
        self.forward.setText("Start writing" if last else "Next")
        self.back.setVisible(index > 0)
        self.step.setText(f"{index + 1} of {self.pages.count()}")

    def create_key(self):
        self.key_box.setText(recovery.create(self.app.db, self.app.lock.crypto.dek))
        self.key_box.setCursorPosition(0)
        self.key_box.show()
        self.key_box.selectAll()
        self.key_button.hide()
