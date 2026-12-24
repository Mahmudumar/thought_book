"""Reading and writing notes: the only place note text meets the database."""
import os
import time
from typing import NamedTuple

from scripts import folders, organize, titles
from scripts.crypto import Cryptography
from scripts.search import rank

PREVIEW = 32
DRAFT = "capture_draft"
KEEP_EVERY = 600      # seconds of editing between two history entries
BIG_CHANGE = 200      # characters removed or overwritten in one save
NAME_LIMIT = 100


class Version(NamedTuple):
    version_id: int
    created_at: str   # UTC
    title: str
    body: str         # None if it cannot be decrypted


class Note(NamedTuple):
    title: str
    body: str
    stored: tuple    # (title, content) exactly as on disk
    readable: bool


class Saved(NamedTuple):
    note_id: int
    title: str
    stored: tuple
    conflicted: bool


class NoteService:
    def __init__(self, db, key):
        """key() returns the data key, or None while locked."""
        self.db = db
        self.key = key
        self.crypto = Cryptography()
        self.forget()

    def forget(self):
        """Drop every decrypted string."""
        self.titles = {}    # stored token -> title
        self.previews = {}  # stored token -> short preview
        self.bodies = {}    # stored token -> body, only during a search
        self.names = {}     # stored token -> folder name
        self.kept = {}      # note id -> when its history was last added to
        self.open = ("", "")  # (stored token, text) of the note last read or written

    def encrypt(self, text):
        return self.crypto.encrypt_note(self.key(), text).decode()

    def decrypt(self, token):
        return self.crypto.decrypt_note(self.key(), token)

    def seal_title(self, title):
        return titles.seal(title, lambda t: self.encrypt(t).encode())

    def open_title(self, stored):
        if stored not in self.titles:
            self.titles[stored] = titles.open_(stored, self.decrypt)
        return self.titles[stored]

    def readable(self, content):
        """Note text, or "" when empty or unreadable."""
        try:
            return self.decrypt(content) if content else ""
        except Exception:
            return ""

    def _summary(self, content):
        if content not in self.previews:
            body = self.readable(content)
            text = " ".join(body.split())
            short = text[:PREVIEW] + "…" if len(text) > PREVIEW else text
            self.previews[content] = (short, set(organize.tags([body])))
        return self.previews[content]

    def preview(self, content):
        return self._summary(content)[0]

    def tags(self, content):
        return self._summary(content)[1]

    def list(self):
        rows = self.db.get_all_notes_with_content()
        notes = [dict(n, title=self.open_title(n["title"])) for n in rows]
        # a saved note gets a new token, so drop entries for replaced ones
        for cache, column in ((self.titles, "title"), (self.previews, "content")):
            for token in cache.keys() - {n[column] for n in rows}:
                del cache[token]
        return notes

    def search(self, term, notes):
        """The matching notes from list(), best first."""
        seen = self.bodies
        self.bodies = {
            n["content"]: seen[n["content"]] if n["content"] in seen
            else self.readable(n["content"]) for n in notes}
        found = rank(term, [n["title"] or "" for n in notes],
                     [self.bodies[n["content"]] for n in notes])
        return [notes[i] for i in found]

    def load(self, note_id):
        # the next change keeps the note as it was just opened
        self.kept.pop(note_id, None)
        stored = self.db.get_note_content(note_id)
        title, content = self.open_title(stored[0]), stored[1]
        try:
            body = self.decrypt(content) if content.strip() else content
            self.open = (content, body)
            if title.startswith(titles.PREFIX):
                raise ValueError("title not readable")
        except Exception as e:
            print(f"note {note_id} not readable: {type(e).__name__}")
            return Note("Unreadable note", "", stored, False)
        return Note(title, body, stored, True)

    def create(self, title, body, folder_id=None):
        stored = (self.seal_title(title), self.encrypt(body) if body else "")
        note_id = self.db.create_note(*stored, folder_id)
        self.kept[note_id] = time.monotonic()  # its first keystrokes are not history
        return Saved(note_id, title, stored, False)

    def save(self, note_id, title, body, expected=None):
        """expected is what the caller last saw on disk. If that has changed,
        the text becomes a second note and nothing is overwritten."""
        title = title or "Untitled"
        current = self.db.get_note_content(note_id)
        if expected is not None and current != expected:
            return self.create(f"{title} (conflicted copy)", body,
                               self.db.note_folder(note_id))._replace(conflicted=True)
        keep = None
        if current:
            old_body = self._body(current[1])
            if old_body == body and self.open_title(current[0]) == title:
                return Saved(note_id, title, current, False)  # nothing to write
            if old_body is not None and self._worth_keeping(note_id, old_body, body):
                keep = current
        stored = (self.seal_title(title), self.encrypt(body) if body else "")
        self.db.save_note_content(note_id, *stored, keep=keep)
        self.open = (stored[1], body)
        return Saved(note_id, title, stored, False)

    def _body(self, content):
        """Note text, or None if it cannot be read."""
        if content and content == self.open[0]:
            return self.open[1]
        try:
            return self.decrypt(content) if content else ""
        except Exception:
            return None

    def _worth_keeping(self, note_id, old, new):
        """Whether the text about to be replaced belongs in the history: the
        first change after opening, every ten minutes of editing, and always
        before a large deletion or overwrite."""
        if not old.strip():
            return False
        start = len(os.path.commonprefix((old, new)))
        end = len(os.path.commonprefix((old[start:][::-1], new[start:][::-1])))
        replaced = len(old) - start - end
        big = replaced >= BIG_CHANGE or (len(old) >= 40 and replaced > len(old) / 2)
        last = self.kept.get(note_id)
        now = time.monotonic()
        if not (big or last is None or now - last >= KEEP_EVERY):
            return False
        self.kept[note_id] = now
        versions = self.db.get_versions(note_id)
        return not versions or self._body(versions[0]["content"]) != old

    # ---- history ----

    def history(self, note_id):
        """Earlier versions, newest first."""
        found = []
        for row in self.db.get_versions(note_id):
            title = self.open_title(row["title"])
            body = self._body(row["content"])
            found.append(Version(row["id"], row["created_at"], title or "Untitled", body))
        return found

    def restore_version(self, note_id, version_id):
        """Bring a version back. What it replaces joins the history first."""
        row = next((r for r in self.db.get_versions(note_id)
                    if r["id"] == version_id), None)
        if row is None or self._body(row["content"]) is None:
            raise ValueError("That version cannot be read")
        current = self.db.get_note_content(note_id)
        # kept even if unreadable: the stored bytes may still be recoverable
        keep = current if current and current[1] else None
        self.db.save_note_content(
            note_id, row["title"], row["content"], keep=keep)
        self.kept.pop(note_id, None)

    # ---- folders ----

    def folders(self):
        """(id, parent_id, name) with names decrypted."""
        found = []
        for row in self.db.get_folders():
            token = row["name"]
            name = self.names.get(token) or titles.open_(token, self.decrypt)
            if name.startswith(titles.PREFIX):
                name = "Unreadable folder"  # not remembered: try again later
            else:
                self.names[token] = name
            found.append((row["id"], row["parent_id"], name))
        return found

    def _name(self, name):
        name = " ".join(name.split())[:NAME_LIMIT]
        if not name:
            raise ValueError("A name is needed")
        return name

    def create_folder(self, name, parent_id=None):
        return self.db.create_folder(self.seal_title(self._name(name)), parent_id)

    def rename_folder(self, folder_id, name):
        self.db.rename_folder(folder_id, self.seal_title(self._name(name)))

    def move_folder(self, folder_id, parent_id):
        if parent_id in folders.subtree(self.folders(), folder_id):
            raise ValueError("A folder cannot go inside itself")
        self.db.move_folder(folder_id, parent_id)

    # ---- templates ----

    def templates(self):
        """(id, name, body) of the user's templates that can be read."""
        found = []
        for row in self.db.get_templates():
            body = self._body(row["content"])
            name = titles.open_(row["name"], self.decrypt)
            if body is not None and not name.startswith(titles.PREFIX):
                found.append((row["id"], name, body))
        return found

    def create_template(self, name, body):
        return self.db.create_template(
            self.seal_title(self._name(name)), self.encrypt(body))

    def encrypt_old_titles(self):
        titles.migrate(self.db.conn, lambda t: self.encrypt(t).encode(),
                       self.decrypt)

    def keep_draft(self, text):
        """Does nothing while locked, so a stored draft is never overwritten."""
        if self.key() is not None:
            self.db.set_config(DRAFT, self.encrypt(text) if text.strip() else "")

    def draft(self):
        sealed = self.db.get_config(DRAFT)
        return self.decrypt(sealed) if sealed else ""
