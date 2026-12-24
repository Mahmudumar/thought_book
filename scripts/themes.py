"""One stylesheet, two palettes."""
from string import Template

from PySide6.QtCore import QRect, QSettings, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QGuiApplication, QPainter, QPalette
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from scripts.store import STORE
from scripts import icons

# Ink on paper. One accent, also used as the bookmark ribbon on the open note.
DARK = dict(bg="#161a21", side="#1c212a", surface="#252b36", hover="#2e3542",
            text="#e6e9ef", muted="#9aa3b2", line="#333b49", accent="#62b6b7",
            on_accent="#0d1f21", soft="#213a40", banner="#3a3015", danger="#ff8a80")
LIGHT = dict(bg="#fcfcfd", side="#f1f3f5", surface="#e7eaee", hover="#dde1e7",
             text="#1d2430", muted="#535d6c", line="#d5dae1", accent="#1b6a72",
             on_accent="#ffffff", soft="#d9ecec", banner="#fbefc4", danger="#b3261e")
MODES = (("system", "System"), ("dark", "Premium Dark"), ("light", "Premium Light"))

STYLE = Template("""
QWidget {color:$text;}
QToolTip {background:$surface; color:$text; border:1px solid $line; padding:5px;}
QPushButton:focus {border:1px solid $accent;}
QPushButton:disabled, QMenu::item:disabled {color:$muted;}
QPushButton:default {background:$accent; color:$on_accent;}
QPushButton#danger {color:$danger;}
QLabel#heading {font-size:17pt; font-weight:700; padding-bottom:6px;}
QLabel#error {color:$danger;}
QLabel#muted {color:$muted;}
QCheckBox {spacing:8px; padding:4px 0;}
QTabWidget::pane {border:1px solid $line; border-radius:8px;}
QTabBar::tab {background:transparent; color:$muted; padding:8px 14px;}
QTabBar::tab:selected {color:$text; border-bottom:2px solid $accent;}
QTabBar::tab:left {border-left:3px solid transparent;}
QTabBar::tab:left:selected {background:$soft; border-bottom:none; border-left:3px solid $accent;}
QDialog QListWidget {background:$surface; border-radius:8px; padding:4px;}
QDialog QListWidget::item {padding:7px; border-radius:6px;}
QDialog QListWidget::item:selected {background:$soft; color:$text;}
QComboBox {background:$surface; border:1px solid $line; border-radius:8px; padding:6px 10px;}
QComboBox QAbstractItemView {background:$surface; color:$text; border:1px solid $line;
    selection-background-color:$soft; selection-color:$text; outline:none;}
QComboBox QAbstractItemView::item {min-height:28px; padding:2px 8px;}
QMainWindow, QDialog {background:$bg;}
QMenuBar, QStatusBar {background:$side; color:$muted;}
QMenuBar::item {padding:5px 10px; background:transparent; border-radius:6px;}
QMenuBar::item:selected {background:$hover; color:$text;}
QMenu {background:$surface; border:1px solid $line; border-radius:8px; padding:6px;}
QMenu::item {padding:7px 28px 7px 16px; border-radius:6px;}
QMenu::item:selected {background:$soft;}
QToolBar {background:$side; border:none; border-bottom:1px solid $line; spacing:6px; padding:8px;}
QPushButton {background:$surface; border:none; border-radius:8px; padding:7px 14px;}
QPushButton:hover {background:$hover;}
QToolBar QPushButton {background:transparent;}
QToolBar QPushButton:hover {background:$hover;}
QToolBar QPushButton#primary {background:$accent; color:$on_accent; font-weight:600;}
QLineEdit, QTextEdit, QTextBrowser, QPlainTextEdit {background:$surface; border:1px solid transparent;
    border-radius:8px; padding:7px 10px; selection-background-color:$accent;
    selection-color:$on_accent;}
QLineEdit:focus {border:1px solid $accent;}
QLineEdit#title {background:$bg; font-size:20pt; font-weight:700; border:none;}
QTextEdit#editor, QTextBrowser {background:$bg;}
#sidebar {background:$side;}
QListWidget {background:$side; border:none; outline:none;}
QWidget#banner, QWidget#banner QLabel {background:$banner;}
QSplitter::handle {background:$line;}
QListWidget#nav {padding:6px;}
QListWidget#nav::item {padding:7px 10px; border-radius:6px; color:$muted;}
QListWidget#nav::item:hover {background:$hover;}
QListWidget#nav::item:selected {background:$soft; color:$text;}
QScrollBar:vertical {background:transparent; width:8px; margin:0;}
QScrollBar::handle:vertical {background:$line; border-radius:4px; min-height:30px;}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page
    {height:0; background:transparent;}
""")


class NoteCard(QStyledItemDelegate):
    """Bold title with a muted date and preview underneath."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app

    def sizeHint(self, option, index):
        return QSize(100, 62)

    def paint(self, painter, option, index):
        colors = LIGHT if self.app.light else DARK
        title, _, details = (index.data() or "").partition("\n")
        card = option.rect.adjusted(8, 3, -8, -3)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        if option.state & (QStyle.State_Selected | QStyle.State_MouseOver):
            key = "soft" if option.state & QStyle.State_Selected else "hover"
            painter.setBrush(QColor(colors[key]))
            painter.drawRoundedRect(card, 6, 6)
        if option.state & QStyle.State_Selected:  # the ribbon
            painter.setBrush(QColor(colors["accent"]))
            painter.drawRect(card.left(), card.top() + 8, 3, card.height() - 16)
        inner = card.adjusted(12, 8, -12, -8)
        for text, color, weight, top in (
                (title, colors["text"], QFont.DemiBold, 0),
                (details, colors["muted"], QFont.Normal, inner.height() // 2)):
            font = QFont(option.font)
            font.setWeight(weight)
            painter.setFont(font)
            painter.setPen(QColor(color))
            line = QRect(inner.left(), inner.top() + top, inner.width(), inner.height() // 2)
            painter.drawText(line, Qt.AlignVCenter,
                             painter.fontMetrics().elidedText(text, Qt.ElideRight, line.width()))
        painter.restore()


def use_light(mode):
    """System follows the computer, and falls back to dark if it does not say."""
    if mode == "system":
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light
    return mode == "light"


def palette(colors):
    """For everything the stylesheet does not draw: dropdown lists, check
    boxes, dialogs. Without it they take the desktop's colours."""
    result = QPalette()
    for role, key in (
            (QPalette.Window, "bg"), (QPalette.WindowText, "text"),
            (QPalette.Base, "bg"), (QPalette.AlternateBase, "side"),
            (QPalette.Text, "text"), (QPalette.Button, "surface"),
            (QPalette.ButtonText, "text"), (QPalette.BrightText, "danger"),
            (QPalette.ToolTipBase, "surface"), (QPalette.ToolTipText, "text"),
            (QPalette.PlaceholderText, "muted"), (QPalette.Highlight, "accent"),
            (QPalette.HighlightedText, "on_accent"), (QPalette.Link, "accent"),
            (QPalette.Light, "surface"), (QPalette.Midlight, "hover"),
            (QPalette.Mid, "line"), (QPalette.Dark, "muted"),
            (QPalette.Shadow, "line")):
        result.setColor(role, QColor(colors[key]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        result.setColor(QPalette.Disabled, role, QColor(colors["muted"]))
    return result


def install(app, menu):
    settings = QSettings(*STORE)
    widgets = [app.menuArea, app.statusArea, app.action_sidebar, app.banner]
    app.notes_list_widget.setItemDelegate(NoteCard(app))
    # keep the choice of anyone who had picked a theme before
    old = settings.value("ui/light", None)
    default = "system" if old is None else (
        "light" if settings.value("ui/light", False, type=bool) else "dark")
    app.theme_mode = settings.value("ui/theme", default, type=str)

    def apply():
        app.light = use_light(app.theme_mode)
        colors = LIGHT if app.light else DARK
        for widget in widgets:
            widget.setStyleSheet("")
        QGuiApplication.setPalette(palette(colors))
        app.master.setStyleSheet(STYLE.substitute(colors))
        icons.apply(app, colors)
        app.notes_list_widget.viewport().update()

    def choose(mode):
        app.theme_mode = mode
        settings.setValue("ui/theme", mode)
        apply()

    # the same widget style on every desktop, so the palette is respected
    app.master.setStyle("Fusion")
    submenu = menu.addMenu("Theme")
    group = QActionGroup(app)
    for mode, label in MODES:
        action = QAction(label, group, checkable=True)
        action.setChecked(mode == app.theme_mode)
        action.triggered.connect(lambda *_, m=mode: choose(m))
        submenu.addAction(action)
    QGuiApplication.styleHints().colorSchemeChanged.connect(lambda _: apply())
    apply()
