"""The graph of [[links]] between notes."""
import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QGraphicsScene, QGraphicsView, QLabel,
                               QMessageBox, QVBoxLayout)

from scripts import links, organize, themes


class GraphView(QGraphicsView):
    def __init__(self, scene, chosen):
        super().__init__(scene)
        self.chosen = chosen
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)

    def mouseDoubleClickEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        if item is not None and item.data(0) is not None:
            self.chosen(item.data(0))


class GraphDialog(QDialog):
    def __init__(self, app, titles, edges):
        super().__init__(app)
        self.picked = None
        self.setWindowTitle("Note graph")
        self.resize(760, 600)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Linked notes. Double-click one to open it."))
        colors = themes.LIGHT if app.light else themes.DARK
        scene = QGraphicsScene(self)

        ids = sorted({i for edge in edges for i in edge})
        radius = max(160, len(ids) * 22)
        at = {note_id: (radius * math.cos(2 * math.pi * n / len(ids)),
                        radius * math.sin(2 * math.pi * n / len(ids)))
              for n, note_id in enumerate(ids)}
        line = QPen(QColor(colors["muted"]))
        for a, b in edges:
            scene.addLine(*at[a], *at[b], line)
        for note_id in ids:
            x, y = at[note_id]
            dot = scene.addEllipse(x - 7, y - 7, 14, 14, QPen(Qt.NoPen),
                                   QBrush(QColor(colors["accent"])))
            label = scene.addSimpleText((titles[note_id] or "Untitled")[:30])
            label.setBrush(QColor(colors["text"]))
            label.setPos(x + 10, y - 9)
            for item in (dot, label):
                item.setData(0, note_id)
        layout.addWidget(GraphView(scene, self.pick))

    def pick(self, note_id):
        self.picked = note_id
        self.accept()


def show(app):
    app.flush_autosave()
    app.get_all_notes_with_contents()
    notes = [(n["id"], n["title"], app.service.readable(n["content"]))
             for n in app.notes]
    edges = organize.graph_edges(notes)
    if not edges:
        QMessageBox.information(
            app, "Note graph",
            "Nothing to show yet. Write [[Another note's title]] to link two notes.")
        return
    dialog = GraphDialog(app, {i: title for i, title, _ in notes}, edges)
    if dialog.exec() and dialog.picked is not None:
        links.open_note(app, dialog.picked)
    dialog.deleteLater()
