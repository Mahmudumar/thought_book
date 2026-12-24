from PySide6.QtCore import QUrl
from PySide6.QtGui import QTextDocument

from scripts import extras


def test_preview_loads_no_files(qt, tmp_path):
    secret = tmp_path / "a.txt"
    secret.write_text("x")
    preview = extras.Preview()
    url = QUrl.fromLocalFile(str(secret))
    assert preview.loadResource(QTextDocument.ImageResource, url) is None
