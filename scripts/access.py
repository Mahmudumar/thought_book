"""Password operations on a vault. No user interface here."""
import base64
import time

from scripts import hashing, vault


class VaultExists(Exception):
    """A new key would make the existing notes unreadable."""


def match(db, typed):
    """The password as it should be used, or None. Exactly as typed first;
    older versions trimmed it, so a stray space still opens one without."""
    stored = db.get_config("password_hash")
    return next((p for p in (typed, typed.strip()) if hashing.verify(p, stored)), None)


def open_key(db, crypto, password):
    salt = base64.urlsafe_b64decode(db.get_config("salt").encode())
    crypto.unlock(password, salt, db.get_config("encDEK").encode())


FREE_TRIES, MAX_WAIT = 5, 300


def wait_seconds(db, now=None):
    """How long before another unlock attempt. Capped, so a changed clock
    cannot lock anyone out for longer."""
    until = float(db.get_config("unlock_after") or 0)
    return int(min(MAX_WAIT, max(0, until - (now or time.time()))) + 0.999)


def note_failure(db):
    """From the fifth wrong password on: 5 s, then doubling."""
    count = int(db.get_config("unlock_failures") or 0) + 1
    db.set_config("unlock_failures", str(count))
    if count >= FREE_TRIES:
        delay = min(MAX_WAIT, 5 * 2 ** min(count - FREE_TRIES, 10))
        db.set_config("unlock_after", str(time.time() + delay))


def clear_failures(db):
    db.set_config("unlock_failures", "")
    db.set_config("unlock_after", "")


def unlock(db, crypto, typed):
    """The password that opened the vault, or None if it is wrong. Raises if
    it is right but the stored key cannot be opened."""
    password = match(db, typed)
    if password is None:
        return None
    open_key(db, crypto, password)
    if hashing.is_legacy(db.get_config("password_hash")):
        db.set_config("password_hash", hashing.make(password))
    return password


def create(db, crypto, password, hint=""):
    if vault.initialized(db) or vault.has_notes(db):
        raise VaultExists()
    vault.set_password(db.conn, crypto.generate_new_DEK(), password, hint)
    open_key(db, crypto, password)


def change(db, crypto, old, new, hint=""):
    open_key(db, crypto, old)
    vault.set_password(db.conn, crypto.dek, new, hint)
    open_key(db, crypto, new)


def enable(db, crypto, new, hint=""):
    """Put a password on a vault whose key is held by this computer account."""
    vault.set_password(db.conn, vault.open_device(db), new, hint)
    open_key(db, crypto, new)
