# Thought Book

**A place to think in peace.**

Thought Book is a Windows desktop note-taking app designed for quick, private note capture. It keeps your notes on your computer and is built to work without requiring an internet connection for everyday note-taking.

[Download the latest release](https://github.com/Tech-Naija-Rise/thought_book/releases/latest) · [Read the documentation](docs/README.md) · [Report a problem](https://github.com/Tech-Naija-Rise/thought_book/issues)

## What it does

- Capture and manage notes in a desktop app.
- Store the notes database locally on your Windows account.
- Protect note content with the app's encryption and password features.
- Use the app offline for normal note-taking.
- Choose whether to use optional online services such as update and licence checks.

## Screenshots

![Thought Book application screenshot](https://raw.githubusercontent.com/Tech-Naija-Rise/BMTB_webpage/main/imgs/Screenshot%202026-09-04%20081020.png)

## Get the app

The easiest way to use Thought Book is to download the latest installer from [GitHub Releases](https://github.com/Tech-Naija-Rise/thought_book/releases/latest). Run the installer and follow its instructions.

## Run from source

**Current support target: Windows.** The app uses Windows-specific features for paths, shortcuts, and system integration.

You will need Python 3.12 and Git.

```cmd
git clone https://github.com/Tech-Naija-Rise/thought_book.git
cd thought_book
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python dev.py
```

Main is the file that is deployed so to test the app, the entry point is `dev.py`

To build a Windows installer, install and configure the tools required by the deployment script, including NSIS, then follow [the development guide](docs/development.md). **Do not run `deploy.py` just to start the app:** it is a release/build workflow.

## Your first contribution

You do not need to know the whole codebase to help.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md).
2. Look for an issue labelled **good first issue** or **help wanted**.
3. Ask a question or share an idea in the issue before starting larger work.
4. Fork the repository, make a branch, and open a pull request.

Documentation fixes, clear bug reports, testing, and thoughtful design ideas are all useful contributions.

## Project guide

- [Documentation home](docs/README.md)
- [Getting started](docs/getting_started.md)
- [Architecture and folder guide](docs/architecture.md)
- [Development setup](docs/development.md)
- [Testing](docs/testing.md)
- [Backup guide](docs/how_to.md)
- [Contribution guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)

## Project status and licence

Thought Book is maintained by Tech-Naija-Rise. Contributions are welcome, but the project is **not distributed under a standard open-source licence**. The repository's existing custom licence remains in force. Read [LICENSE](LICENSE) before using, modifying, or sharing the software.

If you are unsure whether a proposed use is permitted, ask the maintainers before proceeding.
