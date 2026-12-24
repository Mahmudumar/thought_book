"""Where the data key lives. The database, not the registry, is the authority.

Every change of protection is one transaction, checked before it is written.
"""
import base64
import os

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from scripts import device_key, hashing

PASSWORD, DEVICE = "password", "device"
MIN_PASSWORD = 8
# Only for reading vaults and backups made by older versions.
LEGACY_PASSWORD = "user123"


def _get(db, key):
    row = db.conn.execute("SELECT value FROM config WHERE key=?", (key,)).fetchone()
    return row[0] if row and row[0] else ""


def initialized(db):
    return bool(_get(db, "encDEK") or _get(db, "device_key"))


def has_notes(db):
    """Includes the Trash."""
    return db.conn.execute("SELECT 1 FROM notes LIMIT 1").fetchone() is not None


def mode(db):
    return _get(db, "protection")


def wrap(dek, password):
    """(salt, wrapped key) as stored text. Raises unless it unwraps again."""
    salt = os.urandom(16)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=600_000)
    kek = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    wrapped = Fernet(kek).encrypt(dek)
    if Fernet(kek).decrypt(wrapped) != dek:
        raise ValueError("Key check failed")
    return base64.urlsafe_b64encode(salt).decode(), wrapped.decode()


def _replace(conn, values, remove):
    with conn:  # all or nothing
        for key, value in values.items():
            conn.execute(
                "INSERT INTO config(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        for key in remove:
            conn.execute("DELETE FROM config WHERE key=?", (key,))
    # leave no copy of the replaced key settings in the write-ahead log
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def set_password(conn, dek, password, hint=""):
    Fernet(dek)  # refuse to store something that is not a key
    salt, wrapped = wrap(dek, password)
    _replace(conn, {"encDEK": wrapped, "salt": salt,
                    "password_hash": hashing.make(password),
                    "password_hint": hint, "protection": PASSWORD},
             remove=("device_key",))


def set_device(db, dek):
    Fernet(dek)
    token = device_key.protect(dek)
    if device_key.unprotect(token) != dek:
        raise ValueError("Device key check failed")
    _replace(db.conn, {"device_key": token, "protection": DEVICE},
             remove=("encDEK", "salt", "password_hash", "password_hint"))


def open_device(db):
    return device_key.unprotect(_get(db, "device_key"))


def upgrade(db):
    """Give a vault from an older version an explicit protection mode."""
    if mode(db) or not _get(db, "encDEK"):
        return
    if not hashing.verify(LEGACY_PASSWORD, _get(db, "password_hash")):
        db.set_config("protection", PASSWORD)
        return
    salt = base64.urlsafe_b64decode(_get(db, "salt"))
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=600_000)
    kek = base64.urlsafe_b64encode(kdf.derive(LEGACY_PASSWORD.encode()))
    set_device(db, Fernet(kek).decrypt(_get(db, "encDEK").encode()))
