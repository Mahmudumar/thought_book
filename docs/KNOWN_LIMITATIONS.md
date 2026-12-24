# Known limitations (stage 8d)

## Not verified
- Stages 7b to 8d (favourites, daily notes, links, calendar, graph, related
  notes, duplicate, import) and the test-settings fix have not run in the app.
- Windows, DPAPI and the installer have not been run.

## Data and security
- "Delete history" and "Delete forever" do not remove text from existing backups.
- Backups sit beside the database unless you set a second folder.
- The unlock delay slows guessing in the app only, not against a copied database.
- A no-password vault opens only under the same Windows account.
- Installed 2.0.0 has no database version check: never run it on upgraded data.

## Features
- Renaming a note does not update [[links]] to it.
- Folders cannot be dragged, collapsed or reordered.
- Search does not look inside version history.
- The note graph gets crowded with many notes.

## Not built
Encrypted attachments, a backup history screen, a configurable backup schedule
(automatic daily backups do exist), in-app update installation, AI
features, and performance testing with large collections.
