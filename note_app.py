
import threading
from datetime import datetime, timezone

from PySide6.QtCore import QObject, QEvent, QSettings, QTimer
from scripts.auto_updater import AutoUpdater, DOWNLOAD_PAGE
from scripts.database_manager import DatabaseManager, NewerDatabase
from scripts.license_manager import LicenseManager
import sys

# import markdown
from scripts.constants import APP_PHOTO, APP_VERSION, MAX_REMINDER_ABOUT_UPGRADE, MAX_NOTE_AMOUNT, APP_NAME, NOTES_DB, NOTES_FOLDER, TEST_DATA

from scripts.password_manager import PasswordManager

from PySide6.QtCore import QLockFile, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap

from PySide6.QtGui import QAction, QShortcut
from PySide6.QtWidgets import (QApplication, QMainWindow, QMenuBar, QStatusBar, QToolBar, QWidget, QTextEdit, QListWidget, QListWidgetItem, QPushButton, QHBoxLayout, QVBoxLayout, QMessageBox, QLineEdit, QLabel, QSizePolicy, QDialog, QMenu)

from scripts.premium_manager import PremiumTracker
from scripts.store import STORE
from scripts.settings_manager import Settings, SettingsDialog
from scripts.threading import Signals
from scripts.notes import NoteService
from scripts import (extras, features, properties, folder_ui, history_ui, navigation,
                     onboarding, organize, rescue, vault,
                     writing)


class ActivityMonitor(QObject):
    def __init__(self, autolock_timer: QTimer, parent=None):
        super().__init__(parent)

        self.timer = autolock_timer

    def eventFilter(self, obj, event):
        if event.type() in (
            QEvent.Type.MouseMove,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
            QEvent.Type.Wheel,
        ):
            self.timer.start()      # Restart idle timer

        return False


class NoteApp(QMainWindow):

    def __init__(self, parent: QApplication):
        super().__init__()
        self.master = parent

        if not rescue.ensure_healthy():
            sys.exit(0)

        try:
            self.db = DatabaseManager()
        except NewerDatabase:
            QMessageBox.critical(
                None, APP_NAME,
                "These notes were last opened by a newer version of the app. "
                "Install that version. Nothing was changed.")
            sys.exit(0)
        except Exception as e:
            print(f"database not opened: {type(e).__name__}")
            QMessageBox.critical(
                None, APP_NAME,
                "The notes database could not be opened or upgraded. Your notes "
                "were not changed. Close other copies of the app, check for free "
                "disk space and try again.")
            sys.exit(1)
        self.settings_manager = Settings(self.db)
        self.service = NoteService(self.db, lambda: self.lock.crypto.dek)
        self.premium_tracker = PremiumTracker(self)
        self.autoupdate_checker = AutoUpdater(self)

        self.update_is_available = False

        self.current_note_id = None
        self.unreadable_id = None  # a note that failed to decrypt: never write it
        self.is_read_mode = False
        self.notes = []
        self.forget_plaintext()

        self.app_actions = [
            "New", "Del", "Lock"
        ]


        # We will falsify the is_first_time the moment the user exits the app for the first time.
        self.main_text_size = self.settings_manager.editor_font_size

        # COUNTERS and VARIABLES
        self.buy_btn_col_flipper = 0
        self.times_reminded_about_password_protection = 0
        self.times_reminded_about_autolock = 0

        # Delayed autosave timer
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setSingleShot(True)
        self.autosave_timer.timeout.connect(self.auto_save_note)
        # caps the delay while typing never pauses
        self.max_wait_timer = QTimer(self)
        self.max_wait_timer.setSingleShot(True)
        self.max_wait_timer.setInterval(5000)
        self.max_wait_timer.timeout.connect(self.flush_autosave)
        self.stored = None  # (title, content) of the open note, as on disk

        self.license_man = LicenseManager(self)
        self.license_man.load_and_validate_license()

        self.init_ui()
        features.install(self)
        self.show()

        if not self.is_premium_user():
            threading.Thread(target=self.license_man.server_ping_and_price_get,
                             daemon=True).start()

        NOO = self.settings_manager.number_of_opens
        self.settings_manager.number_of_opens = NOO + 1

        self.lock = PasswordManager(
            self.db, self.settings_manager, parent=self)

        self.autolock_timer = QTimer(self)
        self.autolock_timer.setSingleShot(True)
        self.autolock_timer.timeout.connect(self.lock_app)
        self.autolock_event_listener = ActivityMonitor(
            self.autolock_timer, parent=self)

        self.start_autolock_engine()

        hashes_tampered = [
            False
        ]

        # The database decides what kind of vault this is, not the registry.
        vault.upgrade(self.db)
        fresh_install = not (vault.initialized(self.db)
                             or vault.has_notes(self.db))

        if fresh_install:
            self.settings_manager.is_first_run = True
            self.settings_manager.onbrd_stps_completed = 0
        else:
            # never restart setup over an existing vault
            self.settings_manager.is_first_run = False
            self.settings_manager.require_password = (
                vault.mode(self.db) != vault.DEVICE)

        # ==================AUTO-UPDATE-CHECK================
        # We want to check if there are any updates, then we prompt
        self.silent_update_signal = Signals()
        self.loud_update_signal = Signals()

        self.loud_update_signal.finished.connect(self.loud_update_notify)
        self.loud_update_signal.progress.connect(
            lambda: print("Obvi Checking update"))

        self.silent_update_signal.finished.connect(self.silent_update_notify)
        self.silent_update_signal.progress.connect(
            lambda: print("Silently Checking update"))

        self.background_update_check()

        if self.settings_manager.is_first_run:
            self.begin_onboarding()
        elif vault.mode(self.db) == vault.DEVICE:
            self.open_device_vault()
        elif vault.initialized(self.db):
            self.lock_app()
            self.refresh_notes_list()
        else:
            self.inform_user(
                "The encryption key is missing from this database. Nothing was "
                "changed. Restore a backup from the Tools menu.", "#FF2424", 60)
            self.editor.setEnabled(False)
            self.title_entry.setEnabled(False)

    def open_device_vault(self):
        """No password was chosen: the key is held by this user account."""
        try:
            self.lock.crypto.dek = vault.open_device(self.db)
        except Exception as e:
            print(type(e).__name__)
            QMessageBox.critical(
                self, "Cannot open notes",
                "This computer account cannot unlock these notes. Use your "
                "recovery key, or restore a password-protected backup.")
            self.lock.forgot_password()
            if not self.lock.correct:
                self.editor.setEnabled(False)
                self.title_entry.setEnabled(False)
                return
            self.settings_manager.require_password = True
        self.unlock_app()

    def begin_onboarding(self):
        """Set the first password, then show the welcome window once."""
        self.settings_manager.require_password = True
        self.lock = PasswordManager(
            db=self.db, settings_manager=self.settings_manager, new=True)
        self.lock.set_message(
            "Your password encrypts your notes. Pick one you will remember, "
            "with a hint if it helps.")
        self.lock.exec()
        if not self.lock.correct:
            sys.exit(0)
        # the welcome window offers the key, so do not ask again straight after
        QSettings(*STORE).setValue("recovery/asked", True)
        onboarding.Welcome(self).exec()
        self.settings_manager.is_first_run = False
        self.unlock_app()
        self.title_entry.setFocus()

    def forget_plaintext(self):
        """Drop every decrypted string the list and search hold on to."""
        self.notes = []
        self.folder_labels = {}  # folder id -> name, for the note cards
        self.service.forget()

    def get_all_notes_with_contents(self):
        """for search"""
        self.notes = self.service.list()

    def encrypt_old_titles(self):
        try:
            self.service.encrypt_old_titles()
        except Exception as e:
            print(f"title encryption failed: {type(e).__name__}")
            self.inform_user("Could not encrypt old note titles.", "#FF2424")

    def search(self):
        """Ranked search: every word must match, title hits count most."""
        try:
            term = self.notes_list_search.text().strip()
            if not term:
                self.service.bodies.clear()
                self.refresh_notes_list()
                return

            words, filters = organize.parse_query(term)
            found = navigation.apply(self, self.notes)
            pins = organize.pinned(self.db)
            if filters:
                marked = organize.favourites(self.db)
                found = [n for n in found if organize.matches(
                    n, filters, self.service.tags(n["content"]), marked, pins)]
            if words:
                found = self.service.search(words, found)
            self.notes_list_widget.clear()
            for note in found:
                self.notes_list_widget.addItem(self.note_item(note, pins))
        except Exception as e:
            print(f"error in search: {type(e).__name__}")

    def note_item(self, note, pins):
        """Title on one line, date and preview below."""
        preview = self.service.preview(note["content"])
        date = ""
        if note["updated_at"]:  # stored as UTC
            utc = datetime.fromisoformat(note["updated_at"]).replace(tzinfo=timezone.utc)
            date = utc.astimezone().strftime("%d %b")
        mark = "📌 " if note["id"] in pins else ""
        if note["id"] in self.favourite_ids:
            mark += "★ "
        folder = self.folder_labels.get(note["folder_id"], "")
        details = " · ".join(x for x in (date, folder, preview) if x)
        text = f"{mark}{note['title'] or 'Untitled'}"
        if not QSettings(*STORE).value("ui/compact", False, type=bool):
            text += f"\n{details}"
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, note["id"])
        colour = organize.colours(self.db).get(note["id"])
        if colour:
            item.setIcon(self.colour_dot(colour))
            item.setToolTip(colour)  # not told by colour alone
        return item

    def colour_dot(self, name):
        dot = QPixmap(12, 12)
        dot.fill(Qt.transparent)
        painter = QPainter(dot)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(dict(organize.COLOURS)[name]))
        painter.drawEllipse(1, 1, 10, 10)
        painter.end()
        return QIcon(dot)

    def colour_note(self, name):
        self.flush_autosave()
        note_id = self.current_note_id
        if note_id is None:
            return
        organize.set_colour(self.db, note_id, name)
        self.refresh_notes_list()
        self.select_note(note_id)

    def restart_app(self):
        # os.execv(sys.executable, [sys.executable]+sys.argv)
        print("you should restart")

    def init_ui(self):
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}"
                            + (" (test copy)" if TEST_DATA else ""))
        self.resize(1200, 600)

        # ===========================
        # Main Layout
        # ===========================

        # ===========================
        # Sidebar
        # ===========================

        notes_list_sidebar = QWidget()
        notes_list_sidebar.setObjectName("sidebar")
        notes_list_sidebar.setAttribute(Qt.WA_StyledBackground)

        notes_list_sidebar_layout = QVBoxLayout(notes_list_sidebar)
        notes_list_sidebar_layout.setContentsMargins(0, 8, 0, 8)
        notes_list_sidebar_layout.setSpacing(8)

        # ---------------------------
        # Action List
        # ---------------------------

        self.action_sidebar = QToolBar("Actions", self)
        self.action_sidebar.setMovable(False)
        self.action_sidebar.setContextMenuPolicy(Qt.PreventContextMenu)

        def button(text, tip, slot, shortcut=None):
            b = QPushButton(text)
            b.clicked.connect(slot)
            if shortcut:
                b.setShortcut(shortcut)
                tip = f"{tip} ({shortcut})"
            b.setToolTip(tip)
            self.action_sidebar.addWidget(b)
            return b

        self.new_note_btn = button("New note", "New note", self.create_new_note,
                                   "Ctrl+N")
        self.del_note_btn = button("Delete", "Delete this note",
                                   self.delete_current_note)
        self.lock_app_btn = button("Lock", "Lock the app", self.lock_app, "Ctrl+L")
        self.new_note_btn.setObjectName("primary")
        self.addToolBar(self.action_sidebar)

        # ---------------------------
        # Notes List
        # ---------------------------

        self.notes_list_widget = QListWidget()
        self.notes_list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.notes_list_widget.setTextElideMode(Qt.ElideRight)
        self.notes_list_widget.itemClicked.connect(
            self.handle_note_selection
        )
        self.notes_list_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.notes_list_widget.customContextMenuRequested.connect(self.note_menu)

        self.notes_list_search = QLineEdit()
        self.notes_list_search.setPlaceholderText("Search (Ctrl+F)")
        self.notes_list_search.textChanged.connect(
            self.search
        )

        search_row = QHBoxLayout()
        search_row.setContentsMargins(10, 0, 10, 0)
        search_row.addWidget(self.notes_list_search)
        notes_list_sidebar_layout.addLayout(search_row)
        notes_list_sidebar_layout.addWidget(self.notes_list_widget)


        # ---------------------------
        # Settings Button
        # ---------------------------

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.action_sidebar.addWidget(spacer)

        self.premium_button = button("Buy", "Buy a license", self.open_license_buy)
        # widgets in a toolbar are hidden through their action
        self.buy_slot = self.action_sidebar.actions()[-1]
        self.buy_slot.setVisible(not self.is_premium_user())
        self.settings_button = button("Settings", "Settings", self.open_settings_dialog)

        QShortcut(QKeySequence("Ctrl+F"), self,
                  activated=self.notes_list_search.setFocus)


        # ===========================
        # Workspace
        # ===========================

        workspace = QWidget()
        self.stack = QVBoxLayout(workspace)
        self.stack.setContentsMargins(32, 20, 32, 12)

        # Editor

        self.title_entry = QLineEdit()
        self.title_entry.setObjectName("title")
        self.title_entry.setPlaceholderText("Title...")
        self.title_entry.returnPressed.connect(
            lambda: self.editor.setFocus())
        self.title_entry.textChanged.connect(
            self.trigger_autosave
        )

        self.editor = QTextEdit()
        self.editor.setObjectName("editor")
        self.editor.setPlaceholderText("Think...")
        self.editor.textChanged.connect(
            self.trigger_autosave
        )
        self.editor.setAcceptRichText(False)
        self.editor_font = QFont("sans-serif", self.main_text_size)
        self.editor.setFont(self.editor_font)

        self.stack.addWidget(self.title_entry)
        self.stack.addWidget(self.editor)

        # workspace_layout.addWidget(self.stack)


        # ===========================
        # Central Widget
        # ===========================

        self.setCentralWidget(
            navigation.build(self, notes_list_sidebar, workspace))

        # ===========================
        # Menu Bar & Status Bar
        # ===========================
        self.statusArea = QStatusBar(self)
        self.setStatusBar(self.statusArea)

        self.menuArea = QMenuBar(self)
        self.setMenuBar(self.menuArea)

        view_menu = self.menuArea.addMenu("View")  # type: ignore

        self.zoom_in_action = QAction("Zoom In", self)
        self.zoom_in_action.setShortcut("Ctrl+=")
        self.zoom_in_action.triggered.connect(lambda: self.zoom("in"))

        self.zoom_out_action = QAction("Zoom Out", self)
        self.zoom_out_action.setShortcut("Ctrl+-")
        self.zoom_out_action.triggered.connect(lambda: self.zoom("out"))

        view_menu.addAction(self.zoom_in_action)
        view_menu.addAction(self.zoom_out_action)
        navigation.add_menu(self, view_menu)
        self.view_menu = view_menu

        help_menu = self.menuArea.addMenu("Help")  # type: ignore

        self.buy_action = QAction(f"Buy {APP_NAME}", self)
        self.buy_action.triggered.connect(lambda: self.open_license_buy())
        self.buy_action.setVisible(not self.is_premium_user())

        self.update_check_action = QAction(f"Check for Updates", self)
        self.update_check_action.triggered.connect(
            lambda: self.obvi_update_check())

        self.update_btn = QPushButton("Get Update")
        self.update_btn.clicked.connect(self.download_update)
        self.update_btn.hide()
        self.statusArea.addPermanentWidget(self.update_btn)
        self.save_state = QLabel()
        self.statusArea.addPermanentWidget(self.save_state)

        help_menu.addAction(self.buy_action)
        help_menu.addAction(self.update_check_action)
        self.help_menu = help_menu
        self.update_check_action.setVisible(sys.platform == "win32")

        # Quick settings shown in statusArea
        self.enablePassword = QPushButton("Enable Password")
        self.enableAutolock = QPushButton("Enable Autolock")

        def enpass():
            self.settings_dialog = SettingsDialog(
                self.db, PasswordManager, parent=self)
            self.settings_dialog.manage_pass_request_at_startup()
            if self.settings_manager.require_password:
                self.inform_user(
                    f"Your {APP_NAME} is now Password Protected. Ensure you remember your password.")
            else:
                # leave the button there,
                return
            self.update_banner()

        def enautolock():
            self.settings_dialog = SettingsDialog(
                self.db, PasswordManager, parent=self)

            self.settings_dialog.manage_autolock_setup()
            if self.settings_manager.autolock_enabled:
                self._install_autolock_timer()

            self.inform_user(
                f"After {self.settings_manager.autolock_minutes} minutes of inactivity, your {APP_NAME} will automatically lock.")
            self.update_banner()

        self.enablePassword.clicked.connect(enpass)
        self.enablePassword.hide()

        self.enableAutolock.clicked.connect(enautolock)
        self.enableAutolock.hide()

        self.banner = QWidget()
        self.banner.setObjectName("banner")
        self.banner.setAttribute(Qt.WA_StyledBackground)
        row = QHBoxLayout(self.banner)
        self.banner_text = QLabel()
        row.addWidget(self.banner_text, 1)
        row.addWidget(self.enablePassword)
        row.addWidget(self.enableAutolock)
        close = QPushButton("✕")
        close.setToolTip("Dismiss until next start")
        close.clicked.connect(self.dismiss_banner)
        row.addWidget(close)
        self.stack.insertWidget(0, self.banner)
        self.banner.hide()
        self.banner_dismissed = False

    def start_autolock_engine(self):
        # Autolock Timer
        if (self.settings_manager.autolock_enabled
                and vault.mode(self.db) == vault.PASSWORD):
            if self.is_premium_user():
                self._install_autolock_timer()
    
    def _install_autolock_timer(self):
        """Instantiate the autolock timer: This is for when autolock is turned on, everytime the setting is true, whether from settings or from reading from the reg, then this is what instantiates the timer, so that the user doesn't have to restart the app for timer to take effect"""
        self._set_autolock_timer_interval()
        self.master.installEventFilter(self.autolock_event_listener)
        self.autolock_timer.start()

    def download_update(self):
        """Open the releases page; the person downloads and installs."""
        if not self.autoupdate_checker.open_download_page():
            QMessageBox.information(
                self, "Download the update", f"Visit:\n{DOWNLOAD_PAGE}")

    def background_update_check(self):
        """Silently Give notification for the availability"""
        if sys.platform != "win32":
            return  # updates ship as a Windows installer
        # Assume everything is silent.

        silent_update_checker = threading.Thread(
            target=self.autoupdate_checker._check, name="background_check_thread", args=(self.silent_update_signal,), daemon=True)
        silent_update_checker.start()

    def obvi_update_check(self):
        """Give notification for the availability"""
        self.inform_user("Checking for updates now...")
        loud_update_checker = threading.Thread(
            target=self.autoupdate_checker._check, args=(self.loud_update_signal,), name="obvious_check_thread", daemon=True)
        loud_update_checker.start()

    def silent_update_notify(self):
        if self.autoupdate_checker.get_update_available():
            self.inform_user(
                f"Update available. Your {APP_NAME} needs an update to stay secure.")
            self.update_btn.show()
        elif self.autoupdate_checker.get_update_available() is False:
            # self.inform_user("No update available yet")
            self.update_btn.hide()
        elif self.autoupdate_checker.get_update_available() is None:
            # silently fail.
            # self.inform_user("No connection to check for updates")
            print("No internet")
            pass

    def loud_update_notify(self):
        if self.autoupdate_checker.get_update_available():
            a = QMessageBox()
            a.setIcon(a.Icon.Information)
            a.setWindowTitle(f"{APP_NAME} update is available")
            a.setText(
                f"A new {APP_NAME} version is out. Open the download page?")
            update = a.addButton("Yes", a.ButtonRole.AcceptRole)
            update.clicked.connect(self.download_update)
            a.addButton("No", a.ButtonRole.RejectRole)
            a.exec()
        elif self.autoupdate_checker.get_update_available() is False:
            a = QMessageBox.information(None, f"{APP_NAME} is Up to Date",
                                        f"{APP_NAME} is Up to date.")
        else:
            QMessageBox.critical(
                None, "Something happened", f"Update checking encountered a problem, might be from our server or an internet connection problem. Try checking for updates later.")

    def open_license_buy(self):
        """Manage Licenser"""

        self.license_man._show_license_window()
        free = not self.is_premium_user()
        self.buy_slot.setVisible(free)
        self.buy_action.setVisible(free)
        self.update_editor_access()

    def open_donation_box(self):
        # What is the ruling on asking for donations
        pass

    def ask_question(self, title, message, type_="info"):
        """Usage: 

        question = ask_question(title, message)
        question.addButton("yes", ...)
        question.exec()

        returns: the QMessageBox() object"""
        a = QMessageBox()
        if "info" in type_:
            a.setIcon(a.Icon.Information)
        elif "warn" in type_:
            a.setIcon(a.Icon.Warning)
        elif "criti" in type_ or "err" in type_:
            a.setIcon(a.Icon.Critical)

        a.setWindowTitle(f"{title}")
        a.setText(f"{message}")
        return a

    def prompt_buy(self, feature_name="this feature"):
        a = QMessageBox()
        a.setIcon(a.Icon.Information)
        a.setWindowTitle(f"Buy {APP_NAME}")
        a.setText(
            f"Purchase {APP_NAME} to enjoy {feature_name}")
        buy_bt = a.addButton("Purchase", a.ButtonRole.AcceptRole)
        buy_bt.clicked.connect(self.open_license_buy)
        buy_bt.setStyleSheet("""QPushButton{
            background:#ddffdd;
            color:#009900;
            font-weight:bold;
            padding:7px 10px;
            border:none;
            border-radius:3px;
        }

        QPushButton:hover{
            background:#bcffbc;
        }""")
        a.addButton("Cancel", a.ButtonRole.RejectRole)
        a.exec()

    def open_settings_dialog(self):
        self.settings_dialog = SettingsDialog(
            self.db, PasswordManager, parent=self)
        self.settings_dialog.accepted.connect(self.after_settings_exit)
        self.settings_dialog.rejected.connect(self.after_settings_exit)
        self.settings_dialog.exec()

    def lock_app(self, optional_msg=""):
        if vault.mode(self.db) != vault.PASSWORD:
            if vault.mode(self.db) == vault.DEVICE:
                self.inform_user("Set a password in Settings before locking.")
            return
        if self.lock.isVisible():
            return  # already asking for the password
        self.flush_autosave()
        self.close_windows()  # nothing decrypted may stay on screen
        writing.clear_clipboard()
        self.keep_capture_draft()  # while the key is still here
        self.preview_action.setChecked(False)
        self.quick_capture.text.clear()
        self.quick_capture.hide()
        self.notes_list_search.blockSignals(True)
        self.notes_list_search.clear()
        self.notes_list_search.blockSignals(False)
        self.editor.blockSignals(True)
        self.title_entry.blockSignals(True)
        self.autolock_timer.blockSignals(True)
        self.notes_list_widget.clear()
        self.editor.clear()
        self.title_entry.clear()
        self.current_note_id = None
        self.stored = None
        self.forget_plaintext()
        navigation.clear(self)
        self.lock.lock_DEK()

        # make a new instance so that any data saved from the
        # prev instance disappears
        self.lock = PasswordManager(
            db=self.db, settings_manager=self.settings_manager)
        # self.db = None
        # self.lock.set_message(optional_msg)
        # self.lock.set_message(optional_msg)
        self.lock.exec()
        if not self.lock.correct:
            self.master.exit(0)
            sys.exit(0)
            return
        else:
            self.unlock_app()

    def close_windows(self):
        """Cancel every open window, so none shows notes over the lock screen."""
        for window in QApplication.topLevelWidgets():
            if isinstance(window, QDialog) and window.isVisible():
                window.reject()

    def keep_capture_draft(self):
        """Store unsaved quick-capture text, encrypted. Does nothing while
        locked, so a stored draft is never overwritten by an empty box."""
        self.service.keep_draft(self.quick_capture.text.toPlainText())

    def restore_capture_draft(self):
        if self.quick_capture.text.toPlainText():
            return
        try:
            text = self.service.draft()
        except Exception as e:
            print(f"draft not readable: {type(e).__name__}")
            return
        if not text:
            return
        self.quick_capture.text.setPlainText(text)
        self.inform_user("Your unsaved quick capture is kept (Ctrl+Shift+N).")

    def refresh_actions_UI(self):
        # self.action_sidebar.clear()
        for act in self.app_actions:
            if "new" in act.lower():
                self.action_sidebar.addWidget(self.new_note_btn)
                self.new_note_btn.show()

            elif "del" in act.lower():
                self.action_sidebar.addWidget(self.del_note_btn)
                self.del_note_btn.show()

            elif "lock" in act.lower():
                if self.settings_manager.require_password:
                    self.action_sidebar.addWidget(self.lock_app_btn)
                    self.lock_app_btn.show()
                else:
                    self.lock_app_btn.hide()

    def unlock_app(self):
        self.encrypt_old_titles()
        self.refresh_notes_list()
        extras.after_unlock(self)
        # self.refresh_actions_UI()
        self.editor.setFocus()
        self.editor.blockSignals(False)
        self.title_entry.blockSignals(False)
        self.autolock_timer.blockSignals(False)
        self.start_autolock_engine()
        self.restore_capture_draft()


    def after_settings_exit(self):
        """After we exit settings, this func will refresh the UI by checking all setting and applying those changes"""
        # self.refresh_actions_UI() XXX
        self.refresh_notes_list()

        if not self.settings_manager.autolock_enabled:
            try:
                self.master.removeEventFilter(self.autolock_event_listener)
                self.autolock_timer.stop()
            except Exception as e:
                print(type(e).__name__)

        else:
            # Do the actual enabling of the autolock
            self.start_autolock_engine()
        self.update_banner()

    def delete_current_note(self):
        if self.current_note_id is None:
            return

        self.flush_autosave()  # the Trash copy includes the latest typing
        self.preview_action.setChecked(False)
        self.db.delete_note(self.current_note_id)
        self.inform_user("Moved to Trash (Tools > Trash to restore).")

        self.refresh_notes_list()

        self.editor.blockSignals(True)
        self.title_entry.blockSignals(True)
        self.editor.clear()
        self.title_entry.clear()
        self.editor.blockSignals(False)
        self.title_entry.blockSignals(False)

        self.current_note_id = None
        self.update_editor_access()

    def _set_autolock_timer_interval(self):
        """Autolock timer similar to autosave. It will be triggered everytime you make an action within the app. meaning, that any action you do while the app has focus, then this will be triggered and set for the interval minutes you set.
        """
        if not self.is_premium_user():
            return

        interval_mins = self.settings_manager.autolock_minutes
        if interval_mins:
            self.autolock_timer.setInterval((interval_mins*60)*1000)
        else:
            self.autolock_timer.setInterval((5*60)*1000)
        # TODO: How to use events in pyqt5 to track usage so as to ensure user is using app, if not, then automatically lock after set minutes...

    def flush_autosave(self):
        """Save a pending edit now, before the editor changes."""
        if self.autosave_timer.isActive():
            self.autosave_timer.stop()
            self.auto_save_note()

    def trigger_autosave(self):
        self.save_state.setText("Saving…")
        # print("scheduling autosave")
        self.autosave_timer.setInterval(1000)
        self.autosave_timer.start()
        if not self.max_wait_timer.isActive():
            self.max_wait_timer.start()

    def lock_unlimited_notes(self):
        """Disallow further action through:
       ```python
       if lock_feature_until_paid():
            return
       ```"""

        checks = (
            (self.premium_tracker.note_count
             >= MAX_NOTE_AMOUNT) or (
                self.get_note_count() > MAX_NOTE_AMOUNT))

        if checks:
            if not self.is_premium_user():
                reminded_times = self.premium_tracker.reminders_given

                if not (reminded_times > MAX_REMINDER_ABOUT_UPGRADE):
                    self.prompt_buy()
                    self.premium_tracker.reminders_given = reminded_times+1
                else:
                    if not self.premium_button.isVisible():
                        self.premium_button.show()
                    else:
                        col = "#ffdcdc"
                        if self.buy_btn_col_flipper % 2 == 0:
                            col = "#ffb2b2"
                        else:
                            col = "#ffdcdc"
                        self.premium_button.setStyleSheet(
                            f"background:{col};")
                        self.buy_btn_col_flipper += 1

                # TODO: Open license buying page.
                return True
            else:
                # NOTE: this person has paid
                return False

    def is_premium_user(self):
        """This will be defined by the presence of the license key. If it has been tampered, then we automatically lock the app again by returning False. until the user resolves their issue, only then, we return True."""
        return self.license_man.is_premium_user()

    def inform_user(self, info, col="#f6f6f6", for_secs=8):
        if getattr(self, "light", False) and col == "#f6f6f6":
            col = "#222222"
        self.statusArea.showMessage(info, for_secs*1000)
        self.statusArea.setStyleSheet(f"color:{col};")

    def auto_save_note(self):
        if (self.current_note_id is not None
                and self.current_note_id == self.unreadable_id):
            return
        self.autosave_timer.stop()
        self.max_wait_timer.stop()
        c_title = self.title_entry.text()
        c_content = self.editor.toPlainText()

        if c_content and not c_title:
            self.title_entry.setText("Untitled")

        if self.current_note_id is None:
            self.create_new_note()
            return

        # Save even when empty, so erased text stays erased.
        saved = self.service.save(
            self.current_note_id, c_title, c_content, expected=self.stored)
        if saved.conflicted:
            self.current_note_id = saved.note_id
            self.title_entry.blockSignals(True)
            self.title_entry.setText(saved.title)
            self.title_entry.blockSignals(False)
            self.inform_user("This note changed elsewhere. Your text was saved "
                             "as a separate copy.", "#FF2424")
        self.stored = saved.stored
        self.save_state.setText("Saved ✓")

        self.refresh_notes_list()

        self.update_banner()

        self.select_note(self.current_note_id)

        # print("autosaved")

    def dismiss_banner(self):
        self.banner_dismissed = True
        self.banner.hide()

    def update_banner(self):
        """One calm reminder about protection, until dismissed."""
        protected = self.settings_manager.require_password
        need_password = not protected
        # autolock is premium only
        need_autolock = (protected and self.is_premium_user()
                         and not self.settings_manager.autolock_enabled)
        self.enablePassword.setVisible(need_password)
        self.enableAutolock.setVisible(need_autolock)
        self.banner_text.setText(
            "Your notes are not password protected." if need_password
            else "Autolock is off.")
        self.banner.setVisible(
            (need_password or need_autolock)
            and self.settings_manager.warn_if_unprotected
            and not self.banner_dismissed)

    def zoom(self, type_):
        step = 2 if "in" in type_ else -2
        self.main_text_size = max(8, min(48, self.main_text_size + step))
        self.editor_font.setPointSize(self.main_text_size)
        self.editor.setFont(self.editor_font)  # text, cursor, undo untouched
        self.settings_manager.editor_font_size = self.main_text_size

    def refresh_notes_list(self):
        """
        Reload every note from the database into the sidebar.
        """
        self.notes_list_widget.clear()
        # print("sdf")

        assert self.db is not None
        # decrypted titles, also used by search
        self.get_all_notes_with_contents()
        notes = self.notes
        self.folder_labels = {i: name for i, _, name in self.service.folders()}
        shown = navigation.apply(self, notes)
        self.favourite_ids = organize.favourites(self.db)

        # update the premium tracker number
        self.premium_tracker.note_count = len(notes)

        pins = organize.pinned(self.db)
        if self.view != "recent":
            shown = organize.sort_notes(shown, writing.sort_mode())
            shown = sorted(shown, key=lambda n: n["id"] not in pins)
        for note in shown:
            self.notes_list_widget.addItem(self.note_item(note, pins))

        if self.notes_list_search.text().strip():
            self.search()  # keep the filter applied
        self.update_editor_access()

    def create_new_note(self):
        """
        Prompt for a title and create a new note.
        """
        self.flush_autosave()
        self.preview_action.setChecked(False)
        folder_id = folder_ui.folder_of(self.view)
        if folder_id is None:
            self.view = "all"  # a new note must be visible in the list
        if self.lock_unlimited_notes():
            # print("Sorry, please buy me.")
            return

        title = ""
        c_content = ""
        if self.current_note_id is None:
            title = self.title_entry.text()
            c_content = self.editor.toPlainText()

        self.current_note_id = None

        created = self.service.create(title, c_content, folder_id)
        note_id, self.stored = created.note_id, created.stored

        self.current_note_id = note_id
        self.update_editor_access()

        # self.display_note_content()

        if (not title.strip()):
            self.title_entry.setText("Untitled")
            if not c_content.strip():
                self.editor.clear()
                self.title_entry.setFocus()
                self.title_entry.selectAll()
            return

        self.refresh_notes_list()
        self.select_note(note_id)

    def new_note_with(self, title, body):
        """A new note that starts with this text, in the folder being viewed."""
        self.flush_autosave()
        self.preview_action.setChecked(False)
        folder_id = folder_ui.folder_of(self.view)
        if folder_id is None:
            self.view = "all"
        if self.lock_unlimited_notes():
            return
        self.current_note_id = self.service.create(title, body, folder_id).note_id
        self.display_note_content()
        self.refresh_notes_list()
        self.select_note(self.current_note_id)
        self.editor.setFocus()

    def note_menu(self, position):
        """Right-click on a note card."""
        item = self.notes_list_widget.itemAt(position)
        if item is None:
            return
        self.handle_note_selection(item)
        menu = QMenu(self)
        menu.addAction("Add to / remove from Favourites",
                       self.favourite_action.trigger)
        menu.addAction("Version history…", lambda: history_ui.show(self))
        menu.addAction("Move to folder…", lambda: folder_ui.move_note(self))
        menu.addAction("Properties…", lambda: properties.show(self))
        colour_menu = menu.addMenu("Colour")
        current = organize.colours(self.db).get(self.current_note_id)
        for name in (None, *dict(organize.COLOURS)):
            choice = colour_menu.addAction(name or "None")
            if name:
                choice.setIcon(self.colour_dot(name))
            choice.setCheckable(True)
            choice.setChecked(name == current)
            choice.triggered.connect(lambda *_, c=name: self.colour_note(c))
        menu.addAction("Delete", self.delete_current_note)
        menu.exec(self.notes_list_widget.viewport().mapToGlobal(position))
        menu.deleteLater()

    def select_note(self, note_id):
        # Automatically select the new note
        for row in range(self.notes_list_widget.count()):

            item = self.notes_list_widget.item(row)

            if item.data(Qt.UserRole) == note_id:
                self.notes_list_widget.setCurrentItem(item)
                break

    def handle_note_selection(self, item):
        """
        User clicked a note in the sidebar.
        """

        note_id = item.data(Qt.UserRole)

        if note_id is None:
            return

        self.preview_action.setChecked(False)
        self.flush_autosave()  # may rebuild the list; note_id is already read
        self.current_note_id = note_id
        self.select_note(note_id)

        self.display_note_content()

    def display_note_content(self):
        """
        Load the selected note into the editor.
        """

        if self.current_note_id is None:
            return

        note = self.service.load(self.current_note_id)
        self.stored = note.stored
        self.title, c_content = note.title, note.body
        self.unreadable_id = None if note.readable else self.current_note_id
        if not note.readable:
            self.editor.setPlaceholderText(
                "This note cannot be decrypted. It is read-only so the stored "
                "data stays as it is. A backup may hold a good copy.")
        elif not c_content.strip():
            self.editor.setPlaceholderText(
                "Write like an independent thinker...")
        else:
            self.editor.setPlaceholderText("Think...")

        # Prevent autosave from firing while loading

        self.editor.blockSignals(True)
        self.title_entry.blockSignals(True)
        self.title_entry.setText(self.title)
        self.editor.setPlainText(c_content)
        self.title_entry.blockSignals(False)
        self.editor.blockSignals(False)

        # Always return to edit mode when opening a note
        self.is_read_mode = False
        self.update_editor_access()

    def update_editor_access(self):
        """At the free limit a blank editor is read-only. Existing notes stay
        fully editable."""
        blocked = (self.current_note_id is None
                   and not self.is_premium_user()
                   and self.get_note_count() >= MAX_NOTE_AMOUNT)
        unreadable = (self.current_note_id is not None
                      and self.current_note_id == self.unreadable_id)
        self.editor.setReadOnly(blocked or unreadable)
        self.title_entry.setReadOnly(blocked or unreadable)
        if blocked:
            self.editor.setPlaceholderText(
                f"You have {MAX_NOTE_AMOUNT} notes, the free limit. Select a "
                "note to keep writing, or buy a license to add more.")
        elif self.current_note_id is None:
            self.editor.setPlaceholderText("Think...")

    def get_note_count(self):
        try:
            assert self.db is not None
            return len(self.db.get_all_notes())
        except Exception as e:
            return 0

    def confirm_exit_without_protection(self):
        """Always check when exiting, whether protection is on or not, warn the user to turn on protection if warn if not protected setting is on else, just exit like that."""
        # If warn_if_not_protected is on then check
        
        if self.settings_manager.warn_if_unprotected:
            print("about to warn", self.settings_manager.require_password)
            if not self.settings_manager.require_password:
                print("Hey")
                # self.inform_user(
                #     f"Warning: Anyone can access your notes, the next time you open your {APP_NAME}")
                self.ask_question(
                    "Warning: Not Password Protected",
                    f"Warning: Anyone can access your notes, the next time {APP_NAME} is opened.\n\nAre you sure you want to exit without protection?")
                

    def abouttoquit(self):
        """What to do when user is leaving"""
        self.flush_autosave()
        self.keep_capture_draft()
        writing.clear_clipboard()
        self.confirm_exit_without_protection()
        print("bye")


def single_instance():
    """The held lock, or None if the app is already open on these notes."""
    lock = QLockFile(str(NOTES_FOLDER / "app.lock"))
    lock.setStaleLockTime(0)  # stale only if its process is gone, not by age
    return lock if lock.tryLock(100) else None


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(str(APP_PHOTO)))
    instance = single_instance()  # held until main() returns
    if instance is None:
        QMessageBox.information(
            None, APP_NAME,
            f"{APP_NAME} could not take its lock. It may already be open.")
        sys.exit(0)
    window = NoteApp(app)
    app.aboutToQuit.connect(window.abouttoquit)
    window.setWindowIcon(QIcon(str(APP_PHOTO)))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
