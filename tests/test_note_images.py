from types import SimpleNamespace

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage, QTextDocument

from scripts import attachments, extras
from scripts.database_manager import DatabaseManager


def test_preview_loads_only_attached_images(qt, tmp_path):
    app = SimpleNamespace(
        db=DatabaseManager(str(tmp_path / "notes.db")), current_note_id=1,
        lock=SimpleNamespace(crypto=SimpleNamespace(dek=b"unlocked")),
        service=SimpleNamespace(encrypt=lambda t: "E" + t[::-1],
                                decrypt=lambda t: t[1:][::-1]))
    source = tmp_path / "my photo (1).png"
    picture = QImage(8, 8, QImage.Format_RGB32)
    picture.fill(0)
    assert picture.save(str(source))
    attachments.add(app, 1, str(source))

    preview = extras.Preview()
    preview.app = app
    preview.setMarkdown(attachments.markdown(source.name))
    url = attachments.markdown(source.name).split("](")[1][:-1]
    found = preview.document().resource(QTextDocument.ImageResource, QUrl(url))
    assert found is not None and found.width() == 8
    assert preview.loadResource(
        QTextDocument.ImageResource, QUrl.fromLocalFile(str(source))) is None
    app.current_note_id = 2
    assert attachments.image(app, url) is None
