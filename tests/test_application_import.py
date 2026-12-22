def test_application_entry_point_imports():
    """The main entry point should import without launching the desktop UI."""
    import main

    assert callable(main.main)
