"""SEC-02 to SEC-04: the app never downloads or runs an installer."""
import pytest

from scripts import auto_updater
from scripts.threading import Signals


class Reply:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


@pytest.mark.parametrize("latest, expected", [
    ("999.0.0", True), ("0.1.0", False), ("", False), ("not a version", None)])
def test_check(qt, monkeypatch, latest, expected):
    monkeypatch.setattr(auto_updater.requests, "post",
                        lambda *a, **k: Reply({"latest_version": latest}))
    assert auto_updater.AutoUpdater(None)._check(Signals()) is expected


def test_server_cannot_choose_what_opens(qt, monkeypatch):
    opened = []
    monkeypatch.setattr(auto_updater.requests, "post", lambda *a, **k: Reply(
        {"latest_version": "999.0.0", "url": "http://evil.invalid/x.exe"}))
    monkeypatch.setattr(auto_updater.webbrowser, "open_new_tab",
                        lambda url: opened.append(url) or True)
    updater = auto_updater.AutoUpdater(None)
    updater._check(Signals())
    updater.open_download_page()
    assert opened == [auto_updater.DOWNLOAD_PAGE]


def test_no_way_to_launch_a_program():
    assert not hasattr(auto_updater, "subprocess")
    assert not hasattr(auto_updater.AutoUpdater, "launch_installer")
    assert not hasattr(auto_updater.AutoUpdater, "download_update")
