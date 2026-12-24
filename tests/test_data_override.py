"""THOUGHT_BOOK_DATA must isolate preferences as well as notes."""
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_a_test_copy_keeps_notes_and_settings_in_its_folder(tmp_path):
    code = ("from PySide6.QtCore import QSettings\n"
            "from scripts import Settings\n"
            "from scripts.premium_manager import PremiumTracker\n"
            "from scripts.store import STORE\n"
            "from scripts.constants import NOTES_DB\n"
            "print(NOTES_DB)\n"
            "for s in (Settings(), PremiumTracker(None), QSettings(*STORE)):\n"
            "    print(s.fileName())\n")
    env = dict(os.environ, THOUGHT_BOOK_DATA=str(tmp_path))
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                         capture_output=True, text=True, check=True).stdout.split("\n")
    paths = [p for p in out if p]
    assert len(paths) == 4
    assert all(pathlib.Path(p).is_relative_to(tmp_path) for p in paths), paths


def test_no_settings_bypass_the_store():
    files = [ROOT / "note_app.py", *(ROOT / "scripts").glob("*.py")]
    assert not [f.name for f in files if f.name != "store.py"
                and 'QSettings("' in f.read_text(encoding="utf-8")]
