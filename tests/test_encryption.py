"""Encryption round trips against an isolated copy of the test vault."""

import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from scripts.api_service import VaultService
from scripts.password_manager import Cryptography


TEST_DATABASE = Path(__file__).resolve().parents[1] / "BMTbnotes_test.db"


def test_password_wrapped_dek_and_note_round_trip():
    crypto = Cryptography()
    password = " password with spaces "
    salt = crypto.generate_salt()
    dek = crypto.generate_new_DEK()
    kek = crypto.derive_KEK(password, salt)
    wrapped_dek = crypto.encrypt_DEK(kek, dek)

    crypto.unlock(password, salt, wrapped_dek)
    encrypted_note = crypto.encrypt_note(crypto.dek, "Line one\nLine two — ✓")

    assert crypto.dek == dek
    assert crypto.decrypt_note(crypto.dek, encrypted_note) == "Line one\nLine two — ✓"
    assert crypto.decrypt_note(crypto.dek, encrypted_note.decode("ascii")) == (
        "Line one\nLine two — ✓"
    )


@pytest.mark.parametrize("storage_type", ["text", "blob"])
def test_test_database_copy_reads_and_appends_both_sqlite_ciphertext_types(storage_type):
    """Exercise the real test-vault schema without changing its checked-in file."""
    with tempfile.TemporaryDirectory() as directory:
        copied_database = Path(directory) / "test-vault.db"
        shutil.copy2(TEST_DATABASE, copied_database)

        key = Fernet.generate_key()
        plaintext = "Round-trip test note"
        token = Fernet(key).encrypt(plaintext.encode("utf-8"))
        stored_value = token.decode("ascii") if storage_type == "text" else token

        with closing(sqlite3.connect(copied_database)) as connection, connection:
            # Existing fixture rows use their own vault key. Test only the
            # controlled row while retaining the checked-in schema/config.
            connection.execute("DELETE FROM notes")
            connection.execute(
                "INSERT INTO notes(id, title, content, is_markdown) "
                "VALUES (?, ?, ?, 1)",
                (900001, "Encryption test", stored_value),
            )

        service = VaultService(copied_database)
        service.unlock(key)

        assert service.get_note(900001)["content"] == plaintext
        assert service.search_notes("round-trip") == [
            {
                "id": 900001,
                "title": "Encryption test",
                "preview": plaintext,
            }
        ]

        appended = service.append_note(900001, "Appended safely")
        expected_content = f"{plaintext}\nAppended safely"
        assert appended["content"] == expected_content

        with closing(sqlite3.connect(copied_database)) as connection, connection:
            stored_after_append = connection.execute(
                "SELECT content FROM notes WHERE id=?", (900001,)
            ).fetchone()[0]
        ciphertext = (
            stored_after_append.encode("ascii")
            if isinstance(stored_after_append, str)
            else stored_after_append
        )
        assert Fernet(key).decrypt(ciphertext).decode("utf-8") == expected_content
