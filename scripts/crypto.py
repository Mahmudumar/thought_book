"""Key derivation and encryption. No user interface here."""
import base64
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from scripts import hashing


class Cryptography:
    def __init__(self) -> None:
        self.dek = None
        self.kek = None

    def lock(self):
        self.dek = None
        self.kek = None

    def unlock(self, password, salt, encrypted_dek):
        self.kek = self.derive_KEK(password, salt)
        self.dek = self.decrypt_DEK(
            self.kek,
            encrypted_dek
        )

    def derive_KEK(self, master_password: str, salt: bytes) -> bytes:
        """
        Derive a Fernet-compatible encryption key from a master password.

        Args:
            master_password: The user's master password.
            salt: The vault's random salt.

        Returns:
            A 32-byte Base64-encoded key suitable for Fernet.
        """

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=600_000,
        )

        derived_key = kdf.derive(master_password.encode("utf-8"))

        return base64.urlsafe_b64encode(derived_key)

    def generate_new_DEK(self):
        """Only when creating a fresh new DB alone should this """
        return Fernet.generate_key()

    def generate_salt(self):
        return os.urandom(16)

    def encrypt_DEK(self, key, dek):
        return Fernet(key).encrypt(dek)

    def decrypt_DEK(self, key, dek):
        return Fernet(key).decrypt(dek)

    def encrypt_note(self, key, text: str):
        return Fernet(key).encrypt(text.encode())

    def decrypt_note(self, key, text: bytes):
        return Fernet(key).decrypt(text).decode()

    def pass_hash(self, text: str) -> str:
        """Salted scrypt hash. Check it with hashing.verify, never ==."""
        return hashing.make(text)
