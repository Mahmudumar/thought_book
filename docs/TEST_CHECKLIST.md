# Windows test checklist (stage 8d)

Use a copy of your data, with the app closed first:

    xcopy "%APPDATA%\BM" "C:\tb-test\BM" /E /I /H
    set THOUGHT_BOOK_DATA=C:\tb-test
    python main.py

The title bar must say "(test copy)". If it does not, close the app.

Automated tests: run them in a new Command Prompt, or through GitHub Actions.

    pip install -r requirements.txt pytest
    python -m pytest -q tests

## By hand

| # | Do | Expect | Pass? |
|---|---|---|---|
| 1 | Unlock with your password | Existing notes open and read correctly | |
| 2 | Type, wait 2 s, close, reopen | Text is exactly as typed | |
| 3 | Lock (Ctrl+L) with a note open | No note text stays on screen | |
| 4 | Edit, then Ctrl+Shift+H and restore | Earlier text returns | |
| 5 | Make a folder, Ctrl+Shift+M | Note appears in the folder | |
| 6 | Ctrl+Shift+T | Note created from template | |
| 7 | Ctrl+D, open Favourites | Note is listed with a star | |
| 8 | Ctrl+Shift+D twice | One note for today, not two | |
| 9 | Ctrl+Shift+C, open a past day | Note dated that day | |
| 10 | Write [[another title]], Ctrl+Shift+L | Link opens the other note | |
| 11 | Ctrl+Shift+G, double-click a dot | That note opens | |
| 12 | Tools > Related Notes | Similar notes, or a clear message | |
| 13 | Duplicate, then edit the copy | Original is unchanged | |
| 14 | Import a .md file | Note matches the file | |
| 15 | Back up, change a note, restore | Backup state returns | |
| 16 | Enter your licence key | Accepted | |

Also check on a second Windows account or PC: restoring a password-protected backup.
