"""Where preferences are kept. Every QSettings is built from STORE."""
from PySide6.QtCore import QSettings

from scripts.constants import DATA_FOLDER, TEST_DATA

# A test run keeps them in its own folder. QSettings("BM", "BMTB") would still
# use the registry on Windows, whatever the default format is set to.
STORE = ((str(DATA_FOLDER / "settings.ini"), QSettings.IniFormat)
         if TEST_DATA else ("BM", "BMTB"))
