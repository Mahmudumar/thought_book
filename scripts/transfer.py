"""Markdown import and export of many notes."""
import os
import re

from PySide6.QtWidgets import QFileDialog, QMessageBox

LIMIT = 5 * 1024 * 1024


def export_folder(service, folder):
    """One unencrypted .md file per note; never overwrites. (written, skipped)."""
    written = skipped = 0
    for note in service.list():
        body = service._body(note["content"])
        if body is None:
            skipped += 1
            continue
        title = note["title"] or "Untitled"
        stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", title)[:80].strip(". ")
        number = 1
        while True:  # "note" also keeps Windows device names such as CON safe
            path = os.path.join(folder, f"note - {stem} ({number}).md")
            try:
                with open(path, "x", encoding="utf-8") as f:
                    f.write(f"# {title}\n\n{body}\n")
                break
            except FileExistsError:
                number += 1
        written += 1
    return written, skipped


def read_markdown(path):
    """(title, body). A leading "# Heading" is the title, else the file name."""
    if os.path.getsize(path) > LIMIT:
        raise ValueError("File is too large")
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    first, _, rest = text.partition("\n")
    if first.startswith("# ") and first[2:].strip():
        return first[2:].strip(), rest.strip("\n")
    return os.path.splitext(os.path.basename(path))[0], text


def install(app, menu_action):
    def export():
        if app.lock.crypto.dek is None or QMessageBox.question(
                app, "Export all notes",
                "The exported files will NOT be encrypted. Continue?"
                ) != QMessageBox.Yes:
            return
        app.flush_autosave()
        folder = QFileDialog.getExistingDirectory(app, "Export to folder")
        if not folder or app.lock.crypto.dek is None:
            return
        try:
            written, skipped = export_folder(app.service, folder)
        except OSError as e:
            app.inform_user(f"Export stopped: {e}", "#FF2424")
            return
        app.inform_user(f"Exported {written} notes, skipped {skipped}.")

    def bring_in():
        if app.lock.crypto.dek is None:
            return
        paths, _ = QFileDialog.getOpenFileNames(
            app, "Import notes", "", "Text and Markdown (*.md *.markdown *.txt)")
        app.flush_autosave()
        done = 0
        for path in paths:
            if app.lock.crypto.dek is None or app.lock_unlimited_notes():
                break
            try:
                title, body = read_markdown(path)
            except (OSError, ValueError):
                continue
            app.service.create(title, body, None)
            done += 1
            app.refresh_notes_list()  # keeps the free-plan count right
        if paths:
            app.select_note(app.current_note_id)
            app.inform_user(f"Imported {done} of {len(paths)} files.")

    menu_action("Export All Notes…", "", lambda *_: export())
    menu_action("Import Notes…", "", lambda *_: bring_in())
