# Getting started

## Install the app

1. Open [Thought Book releases](https://github.com/Tech-Naija-Rise/thought_book/releases/latest).
2. Download the latest Windows installer.
3. Run it and follow the setup steps.
4. Start Thought Book from the shortcut created by the installer.

Only download releases from the official repository.

## Run from source

### Requirements

- Windows 10 or later.
- Python 3.12.
- Git.
- An internet connection for the initial clone and dependency installation. Everyday note-taking is designed to work offline.

### Setup using Windows Command Prompt

```cmd
git clone https://github.com/Tech-Naija-Rise/thought_book.git
cd thought_book
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

If the `py -3.12` command is not available, install Python 3.12 and make sure the Python launcher is enabled.

## Where your data lives

The app stores its local data under:

```text
%APPDATA%\BM\Thought Book
```

This normally resolves to the current Windows user's roaming AppData folder. The application creates its data files there. Do not delete this folder unless you intend to remove the local app data.

## Need help?

Open an issue using the question template and include your Windows version, Python version (if running from source), and the steps you took. Never attach your notes database, passwords, recovery codes, or private note content.
