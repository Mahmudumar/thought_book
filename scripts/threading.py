from __future__ import annotations
from PySide6.QtCore import QObject, Signal

class Signals(QObject):
    progress = Signal(str)
    update_percent = Signal(int)
    update_cancelled = Signal()
    finished = Signal()

