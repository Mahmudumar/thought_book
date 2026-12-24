from types import SimpleNamespace

from scripts import attachments, transfer
from scripts.database_manager import DatabaseManager


def test_export_never_overwrites_and_reads_back(tmp_path):
    service = SimpleNamespace(
        list=lambda: [{"title": "a/b", "content": "x"}] * 2,
        _body=lambda content: "hello")
    assert transfer.export_folder(service, str(tmp_path)) == (2, 0)
    files = sorted(tmp_path.glob("*.md"))
    assert len(files) == 2
    assert transfer.read_markdown(str(files[0])) == ("a/b", "hello")


def test_attachment_round_trip_and_purge(tmp_path):
    app = SimpleNamespace(
        db=DatabaseManager(str(tmp_path / "notes.db")),
        service=SimpleNamespace(encrypt=lambda t: "E" + t[::-1],
                                decrypt=lambda t: t[1:][::-1]))
    source = tmp_path / "photo.png"
    source.write_bytes(b"\x89PNG data")
    attachments.add(app, 1, str(source))
    attachments.add(app, 11, str(source))
    ref, name = attachments.names(app, 1)[0]
    assert name == "photo.png"
    attachments.save_copy(app, ref, str(tmp_path / "out"))
    assert (tmp_path / "out").read_bytes() == source.read_bytes()
    app.db.purge_note(1)
    assert not attachments.names(app, 1) and attachments.names(app, 11)
