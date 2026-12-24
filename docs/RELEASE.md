# Releasing Thought Book (Windows)

Written from the build scripts. These steps have not been run for this version.

## Before you start
- Python 3.12 or newer (deploy.py needs it), and NSIS with `makensis` on PATH.
- `pip install -r requirements.txt pytest`
- All tests pass, and docs/TEST_CHECKLIST.md is done on a copy of your data.
- Decide which GitHub repository holds releases. `DOWNLOAD_PAGE` in
  scripts/auto_updater.py and update.json point to Tech-Naija-Rise/thought_book.
  If releases move elsewhere, installed copies will not see them there.

## Build
1. `python -m pytest -q tests`
2. `python deploy.py`, then choose the version. The code says 2.0.0 and
   update.json says 2.0.1, so enter a version above both, for example `2.1.0`.
   It updates scripts/constants.py, builds with PyInstaller and NSIS, and moves
   the installer to `Documents\PROGRAMMING\FINISHED APPS`.
3. Commit the version change.

## Check the installer
- Install over 2.0.0 on a test account: notes open, a pre-upgrade copy appears
  in the backups folder.
- Uninstall: notes under `%APPDATA%\BM` remain. The uninstaller removes the
  registry settings, including the saved licence, so keep the licence key.

## Publish
1. Create a GitHub release tagged `v<version>` and attach
   `BMTB_Installer_<version>.exe` under exactly that name.
2. The workflow in .github/workflows/auto_deploy.yml updates update.json on
   `main` with that version and link.
3. Confirm your update server returns the same version.

## Release notes must say
- The database is upgraded on first start and older versions cannot open it.
- Keep a backup before upgrading.

## Rolling back
Close the app. Keep a copy of `%APPDATA%\BM`. Replace the database with the
`pre-migration-v1-*.db` copy from the backups folder before running the old
version. Notes written after the upgrade are not in that copy.
