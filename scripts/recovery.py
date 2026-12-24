"""A recovery key is a second lock on the same data key."""
import base64
import hashlib
import os

from cryptography.fernet import Fernet

from scripts import vault


def _wrapper(key):
    clean = "".join(c for c in key.upper() if c.isalnum())
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(clean.encode()).digest()))


def create(db, dek):
    """Returns the key to show the user. It is never stored."""
    raw = base64.b32encode(os.urandom(20)).decode()  # 160 random bits
    key = "-".join(raw[i:i + 4] for i in range(0, len(raw), 4))
    db.set_config("recovery_DEK", _wrapper(key).encrypt(dek).decode())
    return key


def reset_password(db, crypto, key, new_password):
    """Raises on a wrong key, before anything is changed."""
    dek = _wrapper(key).decrypt(db.get_config("recovery_DEK").encode())
    vault.set_password(db.conn, dek, new_password)
    crypto.dek = dek
