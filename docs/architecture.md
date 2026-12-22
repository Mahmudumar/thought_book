# Architecture and folder guide

This guide describes the repository as it exists today. It is intended to help a new contributor find the right place before changing code.

## Application flow

`main.py` is the small application entry point. It imports and calls `main` from `note_app.py`.

`note_app.py` contains the main PyQt5 window and coordinates the user-facing application. Supporting code lives in the `scripts` Python package.

## Repository map

```text
thought_book/
├── .github/
│   ├── ISSUE_TEMPLATE/       # Forms for bug reports, ideas, and questions
│   ├── workflows/            # GitHub Actions automation
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/                     # User and contributor documentation
│   ├── development/          # Engineering notes and implementation plans
│   ├── ideas/                # Unimplemented project ideas
│   └── archive/              # Older documentation retained for reference
├── imgs/                     # App icons and installer artwork
├── scripts/                  # Python package used by the application
├── tests/                    # Automated tests
├── main.py                   # Application entry point
├── note_app.py               # Main PyQt5 application window
├── deploy.py                 # Windows executable and installer build workflow
├── installer_template.py     # Installer template helper
├── ico_maker.py              # Standalone icon conversion utility
├── requirements.txt          # Application and packaging dependencies
└── update.json               # Update metadata consumed by the updater
```

## The `scripts` package

| Module | Responsibility |
| --- | --- |
| `constants.py` | App identity, resource paths, local data paths, logging, and shared helpers |
| `database_manager.py` | SQLite database access |
| `password_manager.py` | Password flow and cryptographic operations |
| `settings_manager.py` | App settings and settings dialog |
| `license_manager.py` | Licence validation and related UI |
| `premium_manager.py` | Premium state tracking |
| `auto_updater.py` | Update checks, download flow, and progress UI |
| `threading.py` | Qt signals used to report worker progress |
| `utils.py` | Shared Windows and application utilities |
| `__init__.py` | Package-level settings interface used by existing imports |

Some modules have similar names or older alternatives. Do not delete or combine them based only on their names. Check their imports and runtime use first.

## Why application modules remain in place

The current application imports modules using the `scripts.*` package path. The packaging workflow also refers to root-level entry points and assets. Keeping these paths stable avoids changing how the existing application starts or is packaged.

Standalone root-level scripts are kept in place as well, so existing manual commands and workflows are not silently broken. A future move into a new package layout should be handled as its own reviewed migration, with import compatibility and installer tests.

## Data and privacy boundary

The app's local data folder is defined in `scripts/constants.py` and is normally:

```text
%APPDATA%\BM\Thought Book
```

Do not commit real user databases, settings, password files, recovery material, licence data, logs, or screenshots containing private notes. Use temporary test data only.
