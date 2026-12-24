# Stage 8h: clipboard and cleanup

Text copied from the app is cleared from the clipboard on lock and on quit
(View > Clear Copied Text on Lock, on by default). Unused recovery functions are
removed, and printed errors show only their type. Not yet run.

# Stage 8g: preview hardening and security check

Markdown preview no longer loads any file named in a note. See
docs/SECURITY_CHECK.md. Not yet run.

# Stage 8f: search filters, highlighting, shortcuts

- Search accepts tag:, is:favourite, is:pinned, after: and before: (last edited).
- Searched words are highlighted in the open note.
- Help > Keyboard Shortcuts.

No database upgrade. Not yet run.

# Stage 8e: writing and organising

- Ctrl+K command palette.
- Formatting toolbar that inserts Markdown. No underline: Markdown has none.
- View > Sort Notes; View > Serif Editor Font.
- Tools > Archive. Archived notes show only in the Archive view.

No database upgrade. Not yet run.

# Stage 8d: related notes, graph, duplicate, import

All under Tools; the graph is also Ctrl+Shift+G. Related notes are ranked on this
computer by shared tags and words; nothing is sent anywhere. Import takes UTF-8
.md or .txt files under 1 MB and leaves the original file as it was. The graph is
a simple circle and gets crowded with many notes. Not yet run.

# Stage 8c: calendar

Ctrl+Shift+C. Days with a daily note are bold and underlined. Opening a day
creates its note if there is none. Not yet run.

# Stage 8b: tests no longer touch real preferences

Before this, running the tests on Windows cleared the installed app's registry
preferences, including the saved licence. **Do not run the tests from an earlier
zip on Windows.** Adds a GitHub Actions workflow that runs the tests on Windows.

# Stage 8a: daily notes and links

- Ctrl+Shift+D opens today's note, creating it from the journal template.
- Write `[[Title]]` in a note. Ctrl+Shift+L lists what it links to and what
  links to it. Renaming a note does not update links to it.

No database upgrade. Not yet run: PySide6 was unavailable.

# Stage 7b: favourites

Ctrl+D, Tools, or right-click a note. Favourites have a ★ and their own view in
the sidebar. No database upgrade. Not yet run: PySide6 was unavailable.

# Stage 7a: history, folders, templates, welcome and licence windows

**The database upgrades itself from version 1 to 4 on first start.** A copy of the
version 1 database is written to the `backups` folder first. After the upgrade,
stage 6d and earlier 6-series builds refuse to open it. Installed 2.0.0 has no
version check: do not run it against upgraded data.

- **Version history** (Tools, Ctrl+Shift+H, or right-click a note): preview,
  compare, restore, delete history. A version is kept on the first change after
  opening a note, every ten minutes of editing, and before 200 or more characters
  (or most of a short note) are removed or overwritten. At most 100 per note; the
  oldest is always kept. Restoring keeps what it replaces.
- **Folders**, nested. Right-click the sidebar to add, rename, move or delete.
  Ctrl+Shift+M moves a note. Deleting a folder deletes no note.
- **Templates** (Ctrl+Shift+T): four built in, plus Tools > Save Note as Template.
- History, folder names and templates are encrypted with the same key as notes,
  and are included in backups. Restoring an older backup upgrades it first.
- **First run** is now one three-page welcome that can create the recovery key.
  The forced lock-and-unlock practice and the chain of pop-ups are gone.
- **Licence window** redesigned. Errors show inside it, the email prompt can be
  cancelled, payment requests time out, and the email is no longer logged.
- Locking now closes open windows, so none stays over the lock screen with note
  text in it. Saving an unchanged note no longer rewrites it.
- `THOUGHT_BOOK_DATA=<folder>` runs the app on a copy of your data, with its own
  settings.

Know before release:

- "Delete history" and "Delete forever" do not remove text from existing backups.
- Text removed a few characters at a time is covered only by the ten-minute and
  on-open versions.
- Folders cannot be dragged, collapsed or reordered; they sort by name.
- Markdown editing is as before. Search does not look inside history.
- Tested on Linux only. Windows, DPAPI and the installer have not been run.

## Test on a copy (Windows, Command Prompt, app closed)

    xcopy "%APPDATA%\BM" "C:\tb-test\BM" /E /I /H
    set THOUGHT_BOOK_DATA=C:\tb-test
    python main.py

The title bar must say "(test copy)". If it does not, close the app.

# Stage 6d: settings, Trash, unlock delay

Settings has Security, Backup, Appearance, Data and About tabs. Trash explains
when it is empty and disables buttons without a selection. After five wrong
passwords, unlock waits 5 s, doubling up to 5 minutes, kept across restarts.
This slows guessing in the app only, not against a copied database file.

Not redesigned: onboarding and licence windows. Message boxes take the theme but
their wording and layout are unchanged.

# Stage 6c: unlock and recovery screens

Set, change, unlock and recovery have headings, a Show password box (not on
recovery) and errors inside the window. Recovery is one window instead of three
prompts. Success messages are still pop-ups. There is still no delay after
repeated wrong passwords.

# Stage 6b: three panes

Navigation (All notes, Pinned, Recent 20, tags, Trash), note list and editor, with
draggable dividers. Ctrl+B or View > Show Sidebar hides navigation. Tags are the
`#words` in note text; the pane is emptied on lock. Trash opens its existing
window. Not built yet: folders, favourites, daily notes, templates.

# Stage 6a: theme

Tools > Theme: System, Premium Dark, Premium Light. An earlier light or
dark choice is kept; otherwise System. Inline colours that ignored the theme were
removed and contrast of the main text pairs is tested. Only the main window was
checked by eye, on Linux. Layouts are unchanged.

# Stage 5b: password and restore logic out of the dialogs

Behaviour is meant to be unchanged. `scripts/access.py` holds unlock, create,
change and enable. Restore and startup recovery now share one rule for when to ask
for a password. Two unused toy ciphers and unused imports were removed. The
stray script `__crypto.py` still imports pycryptodome, so the requirement stays.

Still inside UI code: recovery prompts, protection and autolock settings,
onboarding, trash and pins.

# Stage 5a: note logic out of the window

Behaviour is meant to be unchanged. `scripts/crypto.py` holds the cipher (moved
as it was) and `scripts/notes.py` reads, writes, searches and caches notes.

Still inside UI code: password, recovery, backup and settings actions, trash,
pins and the list queries behind the Trash and note count.

# Stage 3e: second backup folder, faster saves

| Finding | Fix |
|---|---|
| DB-13 | Tools > Second Backup Folder copies each daily backup to a folder you choose. The local copy is always made. A missing drive is reported, not recreated. |
| ARC-02 | Titles and previews are cached, so a save decrypts only what changed. Locking drops the cache. |

Know before release:

- Once a day per folder, like the local backup. Tools > Stop Second Backup turns it
  off. Two computers should not share one folder.
- A slow network folder can freeze the window while it is written.
- While a search is active, note bodies stay decrypted in memory until the search
  is cleared or the app locks. Python cannot wipe freed memory.
- The list is still rebuilt in full on each save.

# Stage 3d: clearing notes and schema versions

| Finding | Fix |
|---|---|
| DB-17 | Clear All asks for the app password (if set), takes a snapshot and moves notes to the Trash. |
| DB-18 | `PRAGMA user_version` migrations, all or nothing, with a snapshot before any step after version 1. WAL, foreign keys on, explicit busy timeout, index. A database or backup from a newer version is refused. |

Know before release:

- With WAL, recent writes can sit in `BMTbnotes.db-wal`. Copying only the `.db`
  file while the app is open can miss them. Use Back Up Notes.
- No snapshot is taken before the version 1 upgrade, which only adds columns and
  an index. Old files can hold plain titles. Back up the folder when testing.
- A no-password user can Clear All without a prompt.

# Stage 3c: autosave

| Finding | Fix |
|---|---|
| DB-14 | Deleting a note saves the pending edit first. |
| DB-15 | Continuous typing is saved at least every 5 seconds. |
| DB-16 | A second instance does not open. If the open note changed on disk, the text is saved as a "conflicted copy" instead of overwriting it. |

Installed 2.0.0 copies do not check the lock. A crash can still lose the last few
seconds. Each save still reloads the whole list (ARC-02). The single-instance lock
was not tried with two real processes on Windows.

# Stage 3b: damaged data and backups

| Finding | Fix |
|---|---|
| DB-10 | A note whose text or title cannot be decrypted opens read-only and is never written. It no longer breaks search. |
| DB-11 | A bad licence file is set aside and the app starts on the free tier. A damaged database is detected at start, kept as `.damaged-<time>`, and replaced only by a restore that worked. |
| DB-13 (part) | Backups are read back and decrypted before replacing a file. Pre-restore snapshots are never overwritten. An empty vault no longer rotates out older automatic backups. |
| New | Restore works when the encryption key is missing from the database. |

Still open in DB-13: backups sit beside the database by default, and the location
cannot be changed. Snapshots accumulate, one per restore attempt. A snapshot taken
with no key is a plain `.db` copy (contents stay as stored) that the Restore menu
does not list. Partly deleted vaults still rotate backups normally.
The damaged-database prompt is tested with scripted answers, not clicked by hand.

# Stage 2a: data-loss fixes

| Finding | Fix |
|---|---|
| DB-01 | First run is decided by the database. Setup never replaces an existing key. The onboarding "Go back" button, which re-ran setup, is removed. |
| DB-02 | Password set, change, recovery and protection switches are single transactions. |
| DB-03 | Passwords are stored exactly as typed. Unlock also tries the trimmed text, as older versions did. |
| DB-04, SEC-01 | "No password" now uses a random key protected by Windows DPAPI. Old `user123` vaults convert on first start. |
| DB-05 | Cancelling a protection change changes nothing. |
| DB-06 | Lock does nothing without a password (and says why). |
| DB-12 | Uninstall removes only installed files. |
| SEC-05, SEC-08 | Minimum 8 characters for new passwords; unlock succeeds only when the key opens. |

## Know before release

- **DPAPI and the Windows installer have not been run.** Tests ran on Linux, where a key file stands in for DPAPI. On Windows, test: upgrade an unprotected 2.0.0 vault, restart, back up, restore on a second account, uninstall.
- A no-password vault now opens only under the same Windows account. An administrator password reset can also break DPAPI. Keep a recovery key or a password-protected backup.
- A password-protected backup made from a no-password vault restores on any computer, and the restored vault then asks for the backup password.
- Automatic backups of a no-password vault open only under the same account.
- Automatic backups made earlier by no-password users are still readable with the old constant. They are not deleted. The data key is not rotated.
- Conversion changes only key settings, in one transaction, and leaves no copy readable with the old constant. Back up the database folder before testing.
- Uninstallers already on users' machines keep the old behaviour until an update replaces them.

## Updater (SEC-02, SEC-03, SEC-04)

In-app download and install is removed. The app checks the version number and opens the GitHub releases page.

- Publish each release there, or the button leads to an old version.
- Installed 2.0.0 copies still have the old updater, and will use it to fetch this version. Make sure the update server returns only your own HTTPS release URL.
- The check itself still uses your server. It was tested with a fake reply, not the real one.
- To restore in-app install later: sign releases, then verify signature and hash before launching.

## Text safety and idle CPU

| Finding | Fix |
|---|---|
| DB-07, DB-19 | Text is saved exactly as typed, always encrypted and stored as text. |
| DB-08 | At the free limit a blank editor is read-only and says why. Existing notes stay editable. |
| DB-09 | Unsaved quick capture is kept as an encrypted draft through lock and quit. |
| ARC-01, ARC-03 | The idle timer runs only when autolock applies, fires once, and stops when switched off. |

The draft is written on lock and on normal quit, not after a crash.
`audit/reproduce.py` describes the original code. Its free-limit case sets the
editor text from code, which a read-only box does not block; the tests cover it.

## Tests

`pip install pytest`, then `python -m pytest -q tests`.

## Still open

the rest of DB-13 (verification of old copies), the whole-vault decryption on every save (ARC-02) and the rest of the roadmap.
