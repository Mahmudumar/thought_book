"""Rounded line icons, drawn in the theme's colours."""
from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLineEdit

SHAPES = {
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/>',
    "cloud": '<path d="M7 18a4 4 0 0 1-.5-8A6 6 0 0 1 18 9.5a4.3 4.3 0 0 1-.5 8.5zM12 17v-6M9.5 13.5L12 11l2.5 2.5"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 1.500-2s0-2.500 1.500-2.500h2.500c2 0 3.500-1.500 3.500-4C21 7 17 3 12 3zM7.500 11h.01M10 7.500h.01M15 7.500h.01"/>',
    "database": '<path d="M5 6c0-4 14-4 14 0s-14 4-14 0v12c0 4 14 4 14 0V6M5 12c0 4 14 4 14 0"/>',
    "editor": '<path d="M4 20h4L19 9l-4-4L4 16zM13 7l4 4"/>',
    "eye-off": '<path d="M3 3l18 18M10 6c6-1 10 4 11 6l-2.500 3.500M6 7.500C4 9 3 11 3 12c1 2 4 6 9 6 1.500 0 3-.500 4-1"/>',
    "drive": '<path d="M4 13h16v6H4zM4 13l3-8h10l3 8M8 16h.01"/>',
    "keyboard": '<path d="M3 6h18v12H3zM7 10h.01M11 10h.01M15 10h.01M8 14h8"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14-4L4 9M4 4v5h5M4 13a8 8 0 0 0 14 4l2-2M20 20v-5h-5"/>',
    "card": '<path d="M3 6h18v12H3zM3 10h18M7 15h4"/>',
    "info": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 11v6M12 7.500h.01"/>',
    "key": '<path d="M8 11a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM11 12l9-9M16 7l3 3"/>',
    "alert": '<path d="M12 4l9 16H3zM12 10v4M12 17h.01"/>',
    "restore": '<path d="M4 12a8 8 0 1 0 2.500-6L4 8M4 3v5h5M12 8v4l3 2"/>',
    "stop": '<path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM6 6l12 12"/>',
    "upload": '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
    "download": '<path d="M12 4v12M7 11l5 5 5-5M4 20h16"/>',
    "list": '<path d="M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01"/>',
    "columns": '<path d="M3 4h18v16H3zM12 4v16"/>',
    "bookmark": '<path d="M6 4h12v17l-6-4-6 4z"/>',
    "new": '<path d="M12 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6"/>'
           '<path d="M17.5 3.5a2.1 2.1 0 0 1 3 3L12 15l-4 1 1-4z"/>',
    "delete": '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12'
              'M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/>',
    "lock": '<rect x="4" y="10" width="16" height="11" rx="3"/>'
            '<path d="M8 10V7a4 4 0 0 1 8 0v3M12 14.5v2"/>',
    "settings": '<path d="M4 8h9M19 8h1M4 16h1M11 16h9"/>'
                '<circle cx="16" cy="8" r="2.5"/><circle cx="8" cy="16" r="2.5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5'
              'a2 2 0 0 1-2-2z"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
}


def icon(name, color):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
           f'stroke="{color}" stroke-width="1.75" stroke-linecap="round" '
           f'stroke-linejoin="round">{SHAPES[name]}</svg>')
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return QIcon(pixmap)


def apply(app, colors):
    for button, name, color in (
            (app.new_note_btn, "new", "#ffffff"),
            (app.del_note_btn, "delete", colors["text"]),
            (app.lock_app_btn, "lock", colors["text"]),
            (app.settings_button, "settings", colors["text"])):
        button.setIcon(icon(name, color))
        button.setIconSize(QSize(18, 18))
    if not hasattr(app, "search_icon"):
        app.search_icon = QAction(app)
        app.notes_list_search.addAction(app.search_icon, QLineEdit.LeadingPosition)
    app.search_icon.setIcon(icon("search", colors["muted"]))
