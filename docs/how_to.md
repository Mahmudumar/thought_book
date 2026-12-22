# Backing up your notes

Thought Book stores its local app data in the current Windows user's AppData folder. The normal location is:

```text
%APPDATA%\BM\Thought Book
```

## Make a backup

1. Close Thought Book so that its database is not being changed while you copy it.
2. Press `Windows + R`.
3. Enter `%APPDATA%\BM` and press Enter.
4. Copy the `Thought Book` folder to a safe backup location, such as an external drive.
5. Keep the backup somewhere private and protected.

The folder can contain your notes database and other app data. Protect the whole backup as private information. Do not upload it to a public issue, pull request, or shared repository.

## Restore a backup

1. Close Thought Book.
2. Make a copy of the current `Thought Book` folder in case you need to undo the restore.
3. Copy the backed-up `Thought Book` folder into `%APPDATA%\BM`.
4. Start Thought Book and check that your notes are available.

Restoring an old backup replaces the current local app data. Make sure you understand which copy you are restoring before replacing anything.

## Important

This guide describes a manual local-folder backup. It does not promise that a cloud sync provider encrypts or protects the backup for you. Choose a backup location you trust and protect access to it.
