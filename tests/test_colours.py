from scripts import organize
from scripts.database_manager import DatabaseManager


def test_a_note_has_at_most_one_colour(tmp_path):
    db = DatabaseManager(str(tmp_path / "notes.db"))
    organize.set_colour(db, 1, "Red")
    organize.set_colour(db, 2, "Blue")
    organize.set_colour(db, 1, "Green")
    assert organize.colours(db) == {1: "Green", 2: "Blue"}
    organize.set_colour(db, 1, None)
    assert organize.colours(db) == {2: "Blue"}
