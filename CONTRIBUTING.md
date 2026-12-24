# Contributing to Thought Book

Thank you for considering a contribution. Thought Book should be a friendly place to learn, improve an existing feature, and build useful things together. You do not need to be an expert or have a large change to help.

Before contributing, read the repository's [LICENSE](LICENSE). It is a custom, restrictive licence, not a standard open-source licence. Forking and contributing do not remove its terms.

## Ways to help

- Report a bug with clear steps to reproduce it.
- Improve setup instructions or explain confusing code.
- Test the app on a supported Windows setup and report what happened.
- Suggest a feature or improve an existing one.
- Fix an issue labelled `good first issue` or `help wanted`.

For a large change, open an issue or comment on an existing one first. Explain the problem and the approach you have in mind. This helps avoid duplicated work and makes room for discussion before anyone spends time coding.

## Before you start

1. Check open issues and pull requests to see whether the work is already in progress.
2. Ask questions if the issue is unclear.
3. For a new feature, describe the user problem it solves before proposing implementation details.
4. Do not include real personal notes, passwords, recovery codes, licence data, database files, or other private user data in issues, commits, screenshots, or tests.

## Development setup

The current application targets Windows and Python 3.12.

```cmd
git clone https://github.com/<your-account>/thought_book.git
cd thought_book
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python main.py
```

See [docs/development.md](docs/development.md) for the folder guide and additional notes.
Building the Windows installer is optional and requires NSIS; see the development guide before running `deploy.py`.

## Branch and commit workflow

Use a short, descriptive branch name:

- `docs/clarify-installation`
- `fix/note-save-error`
- `feat/note-search`
- `test/database-manager`

Keep each pull request focused on one related change. Use clear commit messages, for example:

- `docs: explain Windows setup`
- `fix: handle empty note title`
- `test: cover database creation`

Do not commit generated installers, build folders, virtual environments, personal databases, credentials, or local configuration.

## Make and check your change

- Follow the existing code style unless the issue agrees on a change.
- Prefer small, clear functions and useful names.
- Add or update tests when behaviour changes.
- Update documentation when setup, behaviour, or developer workflows change.
- Avoid unrelated formatting or refactoring in a focused bug fix.
- Do not change encryption, storage formats, update behaviour, licensing, or user-data paths without an issue and explicit maintainer agreement.

Before opening a pull request, run the checks in [docs/testing.md](docs/testing.md). If you cannot run a check, say so clearly in the pull request.

## Pull requests

1. Push your branch to your fork.
2. Open a pull request against `Tech-Naija-Rise/thought_book:main`.
3. Use the pull request template.
4. Explain the problem, the change, and how you checked it.
5. Link related issues with `Closes #<issue-number>` when appropriate.
6. Be open to questions and requested changes. Review is a normal part of working together.

A maintainer may ask for changes, suggest a smaller approach, or close a pull request that does not fit the project's direction. Please keep the discussion respectful and focused on the work.

## What maintainers look for

- The change solves the agreed problem.
- Existing behaviour is preserved unless a behaviour change was agreed.
- The code is understandable and maintainable.
- Tests or clear manual verification are included.
- No secrets or private user data are added.
- Documentation is updated where needed.

## Questions and ideas

If you are unsure where to begin, open an issue with the **question** template. It is fine to ask before writing code. Good collaboration starts with a clear conversation.
