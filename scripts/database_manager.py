
import os
import sqlite3
from datetime import datetime

# import markdown
from scripts.constants import NOTES_DB


def _baseline(conn):
    """Version 1. Safe on any older database: only adds what is missing."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT DEFAULT '',
            is_markdown INTEGER DEFAULT 1
        )""")
    conn.execute("CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT)")
    have = {r[1] for r in conn.execute("PRAGMA table_info(notes)")}
    for column in ("updated_at", "deleted_at"):
        if column not in have:
            conn.execute(f"ALTER TABLE notes ADD COLUMN {column} TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS notes_live ON notes(deleted_at, id)")


def _history(conn):
    """Version 2. Earlier versions of notes, stored as encrypted as the note."""
    conn.execute("""
        CREATE TABLE note_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            note_id INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
    conn.execute("CREATE INDEX versions_of_note ON note_versions(note_id, id)")


def _folders(conn):
    """Version 3. Nested folders; a note with no folder_id is unfiled."""
    conn.execute("""
        CREATE TABLE folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id INTEGER,
            name TEXT NOT NULL
        )""")
    conn.execute("ALTER TABLE notes ADD COLUMN folder_id INTEGER")


def _templates(conn):
    """Version 4. The user's own note templates."""
    conn.execute("""
        CREATE TABLE templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            content TEXT NOT NULL
        )""")


# Append only. A database at version N has run the first N of these.
MIGRATIONS = [_baseline, _history, _folders, _templates]

# per note; the oldest one is always kept
MAX_VERSIONS = 100


class NewerDatabase(Exception):
    """Written by a later app version: opening it here could damage it."""


def version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


# How keys, titles and note bodies are encrypted. Raise this when that changes.
# 1: Fernet data key, wrapped with PBKDF2-SHA256 or held by the device.
CRYPTO_FORMAT = 1


def check_crypto_format(conn):
    """Refuse a vault encrypted in a way this version does not know.
    Vaults made before the number was recorded are format 1."""
    row = conn.execute(
        "SELECT value FROM config WHERE key='crypto_format'").fetchone()
    if row and row[0] not in {str(n) for n in range(1, CRYPTO_FORMAT + 1)}:
        raise NewerDatabase()


def migrate(conn, path):
    current = version(conn)
    if current > len(MIGRATIONS):
        raise NewerDatabase()
    if current == len(MIGRATIONS):
        return
    # Version 0 is not copied: it may hold plain titles or the old built-in
    # key, and the first migration only adds to it.
    if current:
        folder = os.path.join(os.path.dirname(path), "backups")
        os.makedirs(folder, exist_ok=True)
        copy = sqlite3.connect(os.path.join(
            folder, f"pre-migration-v{current}-{datetime.now():%Y%m%d-%H%M%S-%f}.db"))
        try:
            conn.backup(copy)
        finally:
            copy.close()
    upgrade(conn)


def upgrade(conn):
    """Run the missing migrations. No snapshot: see migrate()."""
    conn.execute("BEGIN IMMEDIATE")
    try:  # every step and the version number, or nothing
        for number in range(version(conn), len(MIGRATIONS)):
            MIGRATIONS[number](conn)
            conn.execute(f"PRAGMA user_version = {number + 1}")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


class DatabaseManager:
    def __init__(self, db_name=f"{NOTES_DB}"):
        self.conn = sqlite3.connect(db_name, timeout=5)
        try:
            self.conn.row_factory = sqlite3.Row
            self.cursor = self.conn.cursor()
            migrate(self.conn, str(db_name))
            check_crypto_format(self.conn)  # before anything is written
            with self.conn:
                self.conn.execute(
                    "INSERT OR IGNORE INTO config(key, value) "
                    "VALUES('crypto_format', ?)", (str(CRYPTO_FORMAT),))
            self.conn.execute("PRAGMA journal_mode = WAL")
            self.conn.execute("PRAGMA foreign_keys = ON")
            self.conn.execute("PRAGMA secure_delete = ON")
        except BaseException:
            self.conn.close()
            raise

    # ------------------------
    # Configuration
    # ------------------------

    def get_config(self, key):
        self.cursor.execute(
            "SELECT value FROM config WHERE key=?",
            (key,)
        )

        row = self.cursor.fetchone()
        return str(row["value"]) if row else ""

    def set_config(self, key, value):
        self.cursor.execute("""
            INSERT INTO config(key, value)
            VALUES(?, ?)
            ON CONFLICT(key)
            DO UPDATE SET value=excluded.value
        """, (key, value))

        self.conn.commit()

    # ------------------------
    # Notes
    # ------------------------

    def get_all_notes_with_content(self):
        self.cursor.execute("""
            SELECT id, title, content, updated_at, folder_id
            FROM notes
            WHERE deleted_at IS NULL
            ORDER BY id DESC
        """)

        return self.cursor.fetchall()

    def get_all_notes(self):
        self.cursor.execute("""
            SELECT id, title
            FROM notes
            WHERE deleted_at IS NULL
            ORDER BY id DESC
        """)

        return self.cursor.fetchall()

    def get_note_content(self, note_id):
        self.cursor.execute("""
            SELECT content, title
            FROM notes
            WHERE id=?
        """, (note_id,))

        row = self.cursor.fetchone()
        return (row["title"], row["content"]) if row else ""

    def create_note(self, title, content, folder_id=None):
        self.cursor.execute("""
            INSERT INTO notes(title, content, is_markdown, updated_at, folder_id)
            VALUES(?, ?, 1, datetime('now'), ?)
        """, (title, content, folder_id))

        self.conn.commit()
        return self.cursor.lastrowid

    def save_note_content(self, note_id, title, content, keep=None):
        """keep is the (title, content) being replaced, to add to the history.
        Both writes happen or neither does."""
        with self.conn:
            if keep is not None:
                self._add_version(note_id, *keep)
            self.conn.execute("""
                UPDATE notes
                SET content=?, title=?, updated_at=datetime('now')
                WHERE id=?
            """, (content, title, note_id))

    # ------------------------
    # History
    # ------------------------

    def _add_version(self, note_id, title, content):
        self.conn.execute(
            "INSERT INTO note_versions(note_id, title, content, created_at) "
            "VALUES(?, ?, ?, datetime('now'))", (note_id, title, content))
        self.conn.execute("""
            DELETE FROM note_versions WHERE note_id=:note
            AND id != (SELECT MIN(id) FROM note_versions WHERE note_id=:note)
            AND id NOT IN (SELECT id FROM note_versions WHERE note_id=:note
                           ORDER BY id DESC LIMIT :newest)
        """, {"note": note_id, "newest": MAX_VERSIONS - 1})

    def get_versions(self, note_id):
        """Newest first."""
        return self.conn.execute(
            "SELECT id, title, content, created_at FROM note_versions "
            "WHERE note_id=? ORDER BY id DESC", (note_id,)).fetchall()

    def delete_versions(self, note_id):
        with self.conn:
            self.conn.execute(
                "DELETE FROM note_versions WHERE note_id=?", (note_id,))
        # do not leave the removed text in the write-ahead log
        self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    # ------------------------
    # Folders
    # ------------------------

    def get_folders(self):
        return self.conn.execute(
            "SELECT id, parent_id, name FROM folders ORDER BY id").fetchall()

    def create_folder(self, name, parent_id=None):
        with self.conn:
            return self.conn.execute(
                "INSERT INTO folders(name, parent_id) VALUES(?, ?)",
                (name, parent_id)).lastrowid

    def rename_folder(self, folder_id, name):
        with self.conn:
            self.conn.execute(
                "UPDATE folders SET name=? WHERE id=?", (name, folder_id))

    def move_folder(self, folder_id, parent_id):
        with self.conn:
            self.conn.execute(
                "UPDATE folders SET parent_id=? WHERE id=?", (parent_id, folder_id))

    def delete_folder(self, folder_id):
        """Its notes and subfolders move up one level. No note is deleted."""
        with self.conn:
            row = self.conn.execute(
                "SELECT parent_id FROM folders WHERE id=?", (folder_id,)).fetchone()
            if row is None:
                return
            for sql in ("UPDATE folders SET parent_id=? WHERE parent_id=?",
                        "UPDATE notes SET folder_id=? WHERE folder_id=?"):
                self.conn.execute(sql, (row["parent_id"], folder_id))
            self.conn.execute("DELETE FROM folders WHERE id=?", (folder_id,))

    def note_folder(self, note_id):
        row = self.conn.execute(
            "SELECT folder_id FROM notes WHERE id=?", (note_id,)).fetchone()
        return row["folder_id"] if row else None

    def set_note_folder(self, note_id, folder_id):
        with self.conn:
            self.conn.execute(
                "UPDATE notes SET folder_id=? WHERE id=?", (folder_id, note_id))

    # ------------------------
    # Templates
    # ------------------------

    def get_templates(self):
        return self.conn.execute(
            "SELECT id, name, content FROM templates ORDER BY id").fetchall()

    def create_template(self, name, content):
        with self.conn:
            return self.conn.execute(
                "INSERT INTO templates(name, content) VALUES(?, ?)",
                (name, content)).lastrowid

    def delete_template(self, template_id):
        with self.conn:
            self.conn.execute("DELETE FROM templates WHERE id=?", (template_id,))

    def rename_note(self, note_id, new_title):
        self.cursor.execute("""
            UPDATE notes
            SET title=?
            WHERE id=?
        """, (new_title, note_id))

        self.conn.commit()

    def delete_note(self, note_id):
        """Move to Trash."""
        self.cursor.execute(
            "UPDATE notes SET deleted_at=datetime('now') WHERE id=?", (note_id,))
        self.conn.commit()

    def get_trash(self):
        self.cursor.execute(
            "SELECT id, title FROM notes WHERE deleted_at IS NOT NULL "
            "ORDER BY deleted_at DESC")
        return self.cursor.fetchall()

    def restore_note(self, note_id):
        self.cursor.execute(
            "UPDATE notes SET deleted_at=NULL WHERE id=?", (note_id,))
        self.conn.commit()

    def purge_note(self, note_id):
        self.cursor.execute("DELETE FROM notes WHERE id=?", (note_id,))
        self.cursor.execute("DELETE FROM config WHERE key=?",
                            (f"props_{note_id}",))
        self.cursor.execute(
            "DELETE FROM config WHERE key GLOB ? OR key GLOB ?",
            (f"att_{note_id}_*", f"attname_{note_id}_*"))
        self.conn.commit()

    def trash_all_notes(self):
        self.cursor.execute(
            "UPDATE notes SET deleted_at=datetime('now') WHERE deleted_at IS NULL")
        self.conn.commit()

    # ------------------------
    # Cleanup
    # ------------------------

    def close(self):
        self.conn.close()
