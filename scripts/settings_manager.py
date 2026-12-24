

import glob
import os

from PySide6.QtWidgets import (QListWidget, QMainWindow, QCheckBox, QPushButton, QVBoxLayout, QMessageBox, QInputDialog, QDialog, QLineEdit, QTabWidget, QWidget, QLabel, QComboBox, QTabBar, QStylePainter, QStyleOptionTab, QStyle, QHBoxLayout)
from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QAction, QColor, QIcon

from scripts import access, backup, extras, icons, themes, vault
from scripts.constants import APP_NAME, APP_PHOTO, APP_VERSION

from . import Settings


TAB_ICONS = {
    "Security": "shield", "Backup": "cloud", "Appearance": "palette",
    "Data": "database", "General": "settings", "Editor": "editor",
    "Privacy": "eye-off", "Storage": "drive", "Search": "search",
    "Shortcuts": "keyboard", "Updates": "refresh", "Licensing": "card",
    "About": "info",
}

# matched against the start of the wording; the first match wins
TEXT_ICONS = (
    ("Request Password", "lock"), ("Warn me", "alert"),
    ("Automatically lock", "lock"), ("Change password", "key"),
    ("Create recovery", "shield"), ("No automatic", "info"),
    ("Back up now", "upload"), ("Restore", "restore"),
    ("Choose second", "folder"), ("Stop second", "stop"),
    ("Theme", "palette"), ("System", "settings"), ("Premium Dark", "palette"),
    ("Premium Light", "palette"), ("Moves every", "info"),
    ("Clear all", "delete"), ("Note list", "list"), ("Compact", "list"),
    ("Serif", "editor"), ("Preview", "columns"), ("Clear Copied", "lock"),
    ("Exported notes", "alert"), ("Database size", "database"),
    ("Export", "upload"), ("Import", "download"), ("Trash", "delete"),
    ("Search History", "restore"), ("Saved Filters", "bookmark"),
    ("Installed version", "info"), ("Open download", "download"),
    ("Premium is", "card"), ("You are on", "info"), ("Buy", "card"),
    ("Thought Book", "info"),
)


def icon_for(text, fallback="list"):
    return next((name for start, name in TEXT_ICONS
                 if text.startswith(start)), fallback)


class SideTabBar(QTabBar):
    """Tabs stacked in a column: icon, then horizontal text."""

    colors = themes.DARK

    def tabSizeHint(self, index):
        metrics = self.fontMetrics()
        widest = max(metrics.horizontalAdvance(self.tabText(i))
                     for i in range(self.count()))
        return QSize(widest + 64, max(metrics.height(), 18) + 16)

    def paintEvent(self, event):
        painter = QStylePainter(self)
        option = QStyleOptionTab()
        for i in range(self.count()):
            self.initStyleOption(option, i)
            painter.drawControl(QStyle.CE_TabBarTabShape, option)
            rect = self.tabRect(i)
            self.tabIcon(i).paint(painter, QRect(
                rect.left() + 14, rect.center().y() - 8, 18, 18))
            key = "text" if i == self.currentIndex() else "muted"
            painter.setPen(QColor(self.colors[key]))
            painter.drawText(rect.adjusted(42, 0, -8, 0),
                             Qt.AlignVCenter | Qt.AlignLeft, self.tabText(i))


class SettingsDialog(QDialog):
    def __init__(self, db_manager, pman_uninit_class, parent: QMainWindow):
        """`password_manager_class` must be a fresh uninitialized class. i.e.

        ```
        SettingsDialog(...,password_manager_class = PasswordManager,...)
        ```
        NOT

        ```
        SettingsDialog(..., password_manger_class = PasswordManager(), ...)
        ```

        """
        super().__init__(parent)
        self.setWindowIcon(QIcon(str(APP_PHOTO)))

        self.db = db_manager
        self.settings_manager = Settings(self.db)

        self.password_manager = pman_uninit_class
        # initialize the class

        self.parent_app = parent

        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Settings")
        self.setMinimumSize(720, 520)

        tabs = QTabWidget()
        tabs.setTabBar(SideTabBar())
        tabs.setTabPosition(QTabWidget.West)
        outer = QVBoxLayout(self)
        outer.addWidget(tabs)

        def page(title):
            widget = QWidget()
            layout = QVBoxLayout(widget)
            layout.setAlignment(Qt.AlignTop)
            tabs.addTab(widget, title)
            return layout

        main_layout = page("Security")
        # form_layout = QFormLayout()

        # -----------------------------
        # Password Fields
        # -----------------------------

        self.require_password = QCheckBox("Request Password at startup")
        self.require_password.setObjectName("require_password")

        gotten_setting = self.settings_manager.require_password

        if gotten_setting:
            self.require_password.setChecked(True)
        else:
            self.require_password.setChecked(False)

        self.require_password.clicked.connect(
            lambda: self.set_setting(self.require_password))

        main_layout.addWidget(self.require_password)

        self.autolock_app = QCheckBox(
            "Automatically lock app when you leave")
        self.autolock_app.setObjectName("autolock_app")
        self.autolock_app.hide()

        if self.require_password.isChecked():
            self.autolock_app.show()
        else:
            self.settings_manager.autolock_enabled = False
            self.autolock_app.hide()

        if not self.parent_app.is_premium_user():
            self.autolock_app.setText(
                f"{self.autolock_app.text()} (Premium)")

        gotten_setting = (
            self.settings_manager.autolock_enabled and self.parent_app.is_premium_user())
        if gotten_setting:
            self.autolock_app.setChecked(True)
        else:
            self.autolock_app.setChecked(False)

        self.autolock_app.clicked.connect(
            lambda: self.set_setting(self.autolock_app))

        self.warn_unprotected = QCheckBox("Warn me when unprotected")
        self.warn_unprotected.setObjectName("warn_unprotected")
        self.warn_unprotected.setToolTip(
            f"Warn me if my {APP_NAME} is not Password Protected.")

        gotten_setting = (self.settings_manager.warn_if_unprotected)
        if gotten_setting:
            self.warn_unprotected.setChecked(True)
        else:
            self.warn_unprotected.setChecked(False)

        self.warn_unprotected.clicked.connect(
            lambda: self.set_setting(self.warn_unprotected))

        main_layout.addWidget(self.warn_unprotected)
        main_layout.addWidget(self.autolock_app)

        self.change_pass_button = QPushButton("Change password")
        self.change_pass_button.clicked.connect(self.change_pass)
        main_layout.addWidget(self.change_pass_button)

        # buttons that run the same actions as the menus
        actions = {a.text(): a for a in self.parent_app.findChildren(QAction)}

        def run(layout, label, name, close=False):
            if name not in actions:
                return
            button = QPushButton(label)

            def clicked():
                if close:
                    self.accept()
                actions[name].trigger()
                if not close:
                    status.setText(backup_status())
            button.clicked.connect(clicked)
            layout.addWidget(button)

        def backup_status():
            names = sorted(glob.glob(os.path.join(extras.BACKUPS, "auto-*.tbbackup")))
            if not names:
                return "No automatic backup yet."
            day = os.path.basename(names[-1])[5:-9]
            return f"{len(names)} automatic backups kept. Latest: {day}."

        run(main_layout, "Create recovery key", "Create Recovery Key…")

        backups = page("Backup")
        status = QLabel(backup_status())
        backups.addWidget(status)
        run(backups, "Back up now", "Back Up Notes…")
        run(backups, "Restore a backup", "Restore Backup…", close=True)
        run(backups, "Choose second folder", "Second Backup Folder…")
        run(backups, "Stop second backup", "Stop Second Backup")

        look = page("Appearance")
        look.addWidget(QLabel("Theme"))
        theme = QComboBox()
        labels = [label for _, label in themes.MODES if label in actions]
        theme.addItems(labels)
        theme.setCurrentText(next(
            (label for label in labels if actions[label].isChecked()), ""))

        def change_theme(label):
            actions[label].trigger()
            self.paint_icons()
        theme.textActivated.connect(change_theme)
        look.addWidget(theme)

        data = page("Data")
        self.clear_notes_button = QPushButton("Clear all notes")
        self.clear_notes_button.setObjectName("danger")
        self.clear_notes_button.clicked.connect(self.clear_all_notes)
        data.addWidget(QLabel("Moves every note to the Trash."))
        data.addWidget(self.clear_notes_button)

        def toggle(layout, name):
            """A checkbox that follows a checkable menu action."""
            action = actions.get(name)
            if action is None:
                return
            box = QCheckBox(name)
            box.setChecked(action.isChecked())
            box.toggled.connect(action.setChecked)
            layout.addWidget(box)

        def note(layout, text):
            label = QLabel(text)
            label.setWordWrap(True)
            layout.addWidget(label)

        general = page("General")
        note(general, "Note list")
        toggle(general, "Compact Note List")
        sorting = QComboBox()
        from scripts import organize
        sorts = [label for _, label in organize.SORTS if label in actions]
        sorting.addItems(sorts)
        sorting.setCurrentText(next(
            (x for x in sorts if actions[x].isChecked()), ""))
        sorting.textActivated.connect(lambda x: actions[x].trigger())
        general.addWidget(sorting)

        editing = page("Editor")
        toggle(editing, "Serif Editor Font")
        toggle(editing, "Preview Side by Side")

        privacy = page("Privacy")
        toggle(privacy, "Clear Copied Text on Lock")
        note(privacy, "Exported notes and saved copies of attachments "
                      "are not encrypted.")

        storage = page("Storage")
        row = self.db.conn.execute(
            "SELECT page_count * page_size FROM pragma_page_count, "
            "pragma_page_size").fetchone()
        note(storage, f"Database size: {row[0] / 1048576:.1f} MB")
        for name in ("Export All Notes…", "Import Notes…", "Trash…"):
            run(storage, name, name, close=True)

        searching = page("Search")
        for name in ("Search History…", "Saved Filters…"):
            run(searching, name, name, close=True)

        keys = page("Shortcuts")
        listing = QListWidget()
        for name, action in sorted(actions.items()):
            if not action.shortcut().isEmpty():
                listing.addItem(f"{name}: {action.shortcut().toString()}")
        keys.addWidget(listing)

        updates = page("Updates")
        note(updates, f"Installed version: {APP_VERSION}. Updates are "
                      "downloaded and installed by you.")
        download = QPushButton("Open download page")
        download.clicked.connect(
            lambda *_: self.parent_app.autoupdate_checker.open_download_page())
        updates.addWidget(download)

        licensing = page("Licensing")
        if self.parent_app.is_premium_user():
            note(licensing, "Premium is active.")
        else:
            note(licensing, "You are on the free plan.")
            buy = QPushButton("Buy a license")

            def open_buy():
                self.accept()
                self.parent_app.open_license_buy()
            buy.clicked.connect(lambda *_: open_buy())
            licensing.addWidget(buy)

        about = page("About")
        about.addWidget(QLabel(f"{APP_NAME} {APP_VERSION}"))

        self.tabs = tabs
        for label in self.tabs.findChildren(QLabel):
            self.add_label_icon(label)
        self.paint_icons()

    def add_label_icon(self, label):
        """A QLabel cannot show text and an icon, so put the icon beside it."""
        page_layout = label.parentWidget().layout()
        if page_layout is None or page_layout.indexOf(label) < 0:
            return
        index = page_layout.indexOf(label)
        page_layout.removeWidget(label)
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 2, 0, 2)
        picture = QLabel()
        picture.setFixedSize(18, 18)
        picture.setProperty("icon_name", icon_for(label.text(), "info"))
        line.addWidget(picture, 0, Qt.AlignTop)
        line.addWidget(label, 1)
        page_layout.insertWidget(index, row)

    def paint_icons(self):
        """Draw every icon in the colours of the theme in use."""
        colors = themes.LIGHT if getattr(self.parent_app, "light", False) else themes.DARK
        bar = self.tabs.tabBar()
        bar.colors = colors
        for i in range(self.tabs.count()):
            name = TAB_ICONS.get(self.tabs.tabText(i), "info")
            self.tabs.setTabIcon(i, icons.icon(name, colors["text"]))

        for widget in self.tabs.findChildren(QPushButton) + \
                self.tabs.findChildren(QCheckBox):
            color = colors["text"]
            if isinstance(widget, QPushButton):
                # no teal "default" button, so its icon always stays readable
                widget.setAutoDefault(False)
                if widget.objectName() == "danger":
                    color = colors["danger"]
            widget.setIcon(icons.icon(icon_for(widget.text()), color))
            widget.setIconSize(QSize(18, 18))

        for label in self.tabs.findChildren(QLabel):
            name = label.property("icon_name")
            if name:
                label.setPixmap(
                    icons.icon(name, colors["muted"]).pixmap(18, 18))

        for box in self.tabs.findChildren(QComboBox):
            for i in range(box.count()):
                box.setItemIcon(i, icons.icon(
                    icon_for(box.itemText(i)), colors["text"]))
        for listing in self.tabs.findChildren(QListWidget):
            for i in range(listing.count()):
                listing.item(i).setIcon(
                    icons.icon("keyboard", colors["muted"]))

    # =====================================================
    # Password
    # =====================================================
    def change_pass(self):
        if vault.mode(self.db) != vault.PASSWORD:
            self.manage_pass_request_at_startup()  # no password to change yet
            return
        lock = self.password_manager(
            self.db, self.settings_manager, change=True)
        lock.exec()

    def manage_autolock_setup(self):
        self.autolock_mins = QInputDialog.getItem(
            self, "Autolock After", "Autolock After __ Minutes", ["3", "5", "10", "30", "50"], 1, False)

        # TODO: We can premiumize this editableness too
        # To allow them to set any time they want.

        if self.autolock_mins is not None:
            self.settings_manager.autolock_minutes = self.autolock_mins[0]
        else:
            # default is 5 mins
            self.settings_manager.autolock_minutes = 5

        self.settings_manager.autolock_enabled = True

    def manage_pass_request_at_startup(self):
        """Switch protection on or off. Cancelling changes nothing."""
        if vault.mode(self.db) == vault.PASSWORD:
            lock = self.password_manager(self.db, self.settings_manager)
            lock.exec()
            if lock.correct:
                try:
                    vault.set_device(self.db, lock.crypto.dek)
                except Exception as e:
                    QMessageBox.critical(
                        self, "Protection unchanged",
                        f"Could not turn off the password: {e}")
        else:
            lock = self.password_manager(
                self.db, self.settings_manager, new=True, new_change=True)
            lock.exec()

        # show and remember what the vault actually is now
        protected = vault.mode(self.db) == vault.PASSWORD
        self.require_password.setChecked(protected)
        self.settings_manager.require_password = protected
        if not protected:
            self.settings_manager.autolock_enabled = False
        self.autolock_app.setVisible(protected)

    def set_setting(self, widget: QPushButton | QCheckBox):
        """The objectName of the `widget` must match the setting key. e.g., require_pass_at_startup"""
        obj_name = widget.objectName()

        if self.require_password.isChecked():
            self.autolock_app.show()
        else:
            self.autolock_app.hide()

        if isinstance(widget, QCheckBox):
            if "require_pass" in obj_name:
                self.manage_pass_request_at_startup()

            elif "autolock" in obj_name:
                if self.autolock_app.isChecked():
                    # XXX: Locking this feature
                    if not self.parent_app.is_premium_user():
                        self.autolock_app.setChecked(False)
                        self.parent_app.prompt_buy()
                        return
                    
                    self.manage_autolock_setup()
                    # self.settings_manager.autolock_enabled = True

                    if self.settings_manager.is_first_run:
                        QMessageBox.information(
                            self, "Autolock Enabled", "When you don't engage with the app for a while, It will lock automatically.")
                        
                else:
                    self.settings_manager.autolock_enabled = False
                    QMessageBox.warning(
                        self, "Autolock Disabled", "Autolock Disabled. Just ensure you exit the app or lock the app manually.")

            elif "warn" in obj_name:
                self.settings_manager.warn_if_unprotected = self.warn_unprotected.isChecked()

        elif isinstance(widget, QPushButton):
            # print(f"Some button clicked {obj_name}")
            pass

    def refresh_ui(self):
        self.init_ui()

    # =====================================================
    # Clear Notes
    # =====================================================

    def clear_all_notes(self):
        """Everything goes to the Trash, after a password check and a snapshot."""
        app = self.parent_app
        if app is not None:
            app.flush_autosave()
        if QMessageBox.question(
                self, "Clear all notes?",
                f"Every note in your {APP_NAME} will be moved to the Trash.\n\n"
                "Continue?",
                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        if vault.mode(self.db) == vault.PASSWORD:
            typed, ok = QInputDialog.getText(
                self, "Confirm it is you", "App password:", QLineEdit.Password)
            if not ok:
                return
            if access.match(self.db, typed) is None:
                QMessageBox.warning(self, "Clear all notes",
                                    "Incorrect password. Nothing was changed.")
                return
        try:
            backup.snapshot(self.db.conn, extras.BACKUPS,
                            app.lock.crypto.dek if app is not None else None)
        except Exception as e:
            print(type(e).__name__)
            QMessageBox.critical(self, "Clear all notes",
                                 "A backup could not be made. Nothing was changed.")
            return
        self.db.trash_all_notes()
        if app is not None:
            app.current_note_id = None
            for box in (app.editor, app.title_entry):
                box.blockSignals(True)
                box.clear()
                box.blockSignals(False)
            app.refresh_notes_list()
        QMessageBox.information(
            self, "Completed",
            "All notes are in the Trash (Tools > Trash to restore).")

        # self.accept()
