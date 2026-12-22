# Testing

The project is building out its automated test coverage. The current automated suite includes an application import smoke test; it does not yet cover every feature or user workflow.

## Set up test dependencies

From the repository root, with the virtual environment active:

```cmd
pip install -r requirements-dev.txt
```

## Run automated tests

```cmd
python -m compileall -q .
python -m pytest -q
```

The import test loads the application modules without launching the GUI. Run the actual application separately:

```cmd
python main.py
```

Check the flows affected by your change. For example, a change to note storage should be checked with a temporary test database, not with your personal notes database.

## Before submitting a pull request

- Run the syntax check.
- Run the automated tests.
- Launch the app if your change affects startup or the UI.
- Exercise the affected feature manually.
- Add or update automated tests for changed behaviour.
- Record any check you could not run and why.

## GitHub Actions

The pull-request workflow runs the automated checks on Windows. Passing CI is useful, but it does not replace testing the feature that your change affects.

## Safe test data

Never use your personal notes database, password, recovery code, licence information, or private note content as test fixtures. Create disposable test data in a temporary directory.
