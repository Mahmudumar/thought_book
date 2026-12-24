"""Update check only.

The app does not download or run installers: releases are not signed yet, so
there is nothing to verify them against. Only the version number is taken from
the server; the page that opens is fixed here.
"""
import webbrowser

import requests
from packaging import version

from .constants import APP_NAME, APP_VERSION, TNR_BMTB_SERVER, logging
from .threading import Signals

DOWNLOAD_PAGE = "https://github.com/Tech-Naija-Rise/thought_book/releases/latest"


class AutoUpdater:
    def __init__(self, parent):
        self.parent = parent
        self.update_available = False  # None means the check failed

    def get_update_available(self):
        return self.update_available

    def _check(self, signal: Signals):
        try:
            response = requests.post(
                f"{TNR_BMTB_SERVER}/check_updates",
                json={"app_name": APP_NAME, "app_version": APP_VERSION},
                timeout=10)
            response.raise_for_status()
            latest = response.json().get("latest_version", "")
            self.update_available = bool(latest) and (
                version.parse(latest) > version.parse(APP_VERSION))
        except Exception as e:
            self.update_available = None
            logging.error(f"Update check failed: {e}")
        signal.finished.emit()
        return self.update_available

    def open_download_page(self):
        return webbrowser.open_new_tab(DOWNLOAD_PAGE)
