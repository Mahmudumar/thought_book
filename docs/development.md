# Development guide

## Environment

The current application is a Windows desktop app built with PyQt5. Use Windows and Python 3.12 for the supported development path.

Create and activate a virtual environment from Windows Command Prompt:

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run the application:

```cmd
python main.py
```

Do not use `deploy.py` as the development launch command. It is a release/build script: it changes version metadata and invokes packaging tools.

## Important paths

- `main.py`: development entry point.
- `note_app.py`: main application window and UI coordination.
- `scripts/`: imported application modules.
- `imgs/`: application and installer artwork.
- `docs/`: user and developer documentation.
- `tests/`: automated checks.

Read [architecture.md](architecture.md) before moving modules or changing imports.

## Building a Windows installer

The deployment script expects Windows packaging tools, including PyInstaller and NSIS (`makensis`). It is intended for maintainers preparing a release, not for first-time setup.

Before running it, review the current deployment script and release process. It prompts for a version change and may clean local build output. Do not run it against a production release workflow unless you intend to prepare a new build.

## Development rules

- Keep pull requests focused and explain the user problem they solve.
- Preserve existing app behaviour unless a behaviour change has been agreed.
- Do not change local data paths, database formats, encryption, licence checks, or updater behaviour as part of unrelated cleanup.
- Do not commit generated files, secrets, user data, or local environment files.
- Update docs when a developer workflow changes.
- Add tests for new behaviour where practical.

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the full contribution process.
