"""Password-encrypted backup of the whole database (titles included)."""
import base64
import os
import sqlite3
import tempfile
from datetime import date, datetime

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from scripts import device_key, vault
from scripts.database_manager import (MIGRATIONS, NewerDatabase,
                                      check_crypto_format, upgrade, version)

MAGIC = b"TBBK1"


def _cipher(password, salt):
    key = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode())
    return Fernet(base64.urlsafe_b64encode(key))


def _dump(conn):
    """SQL text of the database. iterdump leaves out the schema version."""
    number = version(conn)
    return "\n".join([*conn.iterdump(), f"PRAGMA user_version = {number};"]).encode()


def create(conn, path, password):
    salt = os.urandom(16)
    data = _portable_dump(conn, password)
    blob = MAGIC + salt + _cipher(password, salt).encrypt(data)
    _publish(path, blob, lambda saved: _cipher(password, salt).decrypt(saved[21:]))


def _publish(path, blob, open_dump):
    """Write beside the target and replace it only once the copy on disk has
    been read back, decrypted and loaded."""
    fd, temp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)),
                                suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        with open(temp, "rb") as f:
            _load(open_dump(f.read()).decode()).close()
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def _load(dump):
    """The dump as an in-memory database. Raises if it is not a usable vault."""
    memory = sqlite3.connect(":memory:")
    try:
        memory.executescript(dump)
        if version(memory) > len(MIGRATIONS):
            raise ValueError("Backup is from a newer version of the app")
        if memory.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Damaged data")
        try:
            check_crypto_format(memory)
        except NewerDatabase:
            raise ValueError("Backup is from a newer version of the app")
        notes = memory.execute("SELECT id, title, content FROM notes LIMIT 1").fetchone()
        keys = memory.execute(
            "SELECT 1 FROM config WHERE key IN ('encDEK', 'device_key')").fetchone()
        if notes and not keys:
            raise ValueError("Notes without a key")
    except BaseException:
        memory.close()
        raise
    return memory


def _portable_dump(conn, password):
    """SQL dump. A device-held key cannot leave this computer, so in the copy
    it is re-wrapped under the backup password."""
    copy = sqlite3.connect(":memory:")
    try:
        conn.backup(copy)
        config = dict(copy.execute("SELECT key, value FROM config"))
        if config.get("protection") == vault.DEVICE:
            dek = device_key.unprotect(config["device_key"])
            vault.set_password(copy, dek, password)
        return _dump(copy)
    finally:
        copy.close()


def password_for(path, ask):
    """The password to restore path with. ask(automatic) is only called when
    one is needed; automatic backups made without a password open unprompted."""
    with open(path, "rb") as f:
        automatic = f.read(len(AUTO)) == AUTO
    if automatic:
        try:
            with open(path, "rb") as f:
                _open_auto(f.read(), vault.LEGACY_PASSWORD)
            return vault.LEGACY_PASSWORD
        except Exception:
            pass
    return ask(automatic)


def _read(path, password):
    """The backup at path, decrypted and loaded in memory."""
    with open(path, "rb") as f:
        blob = f.read()
    if blob.startswith(AUTO):
        data = _open_auto(blob, password).decode()
    elif blob.startswith(MAGIC):
        data = _cipher(password, blob[5:21]).decrypt(blob[21:]).decode()
    elif blob[:4] in (MAGIC[:4], AUTO[:4]) and blob[4:5] in b"23456789":
        raise ValueError("Backup is from a newer version of the app")
    else:
        raise ValueError("Not a Thought Book backup")
    return _load(data)


def verify(path, password):
    """How many notes the backup holds. Raises if it would not restore."""
    memory = _read(path, password)
    try:
        upgrade(memory)  # on the copy in memory, as a restore would
        return memory.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    finally:
        memory.close()


def restore(conn, path, password):
    """Replace the database behind conn. Raises before touching it on bad input."""
    memory = _read(path, password)
    try:
        upgrade(memory)  # the running app must never see an older schema
        memory.backup(conn)
    finally:
        memory.close()

# ---- automatic backups: locked with the app password, no prompt needed ----
AUTO = b"TBAU1"
KEEP = 7
DEVICE_MARK = b"device"


def create_auto(conn, path, dek):
    config = dict(conn.execute("SELECT key, value FROM config"))
    data = _dump(conn)
    if config.get("protection") == vault.DEVICE:
        key_lines = [DEVICE_MARK, config["device_key"].encode()]
    else:
        key_lines = [config["salt"].encode(), config["encDEK"].encode()]
    blob = b"\n".join([AUTO, *key_lines, Fernet(dek).encrypt(data)])
    _publish(path, blob,
             lambda saved: Fernet(dek).decrypt(saved.split(b"\n", 3)[3]))


def snapshot(conn, folder, dek):
    """A new file every time, taken before a restore. Without a key (the case
    where a restore is most needed) the database is copied as it is."""
    os.makedirs(folder, exist_ok=True)
    name = f"before-restore-{datetime.now():%Y%m%d-%H%M%S-%f}"
    if dek is not None:
        create_auto(conn, os.path.join(folder, name + ".tbbackup"), dek)
        return
    copy = sqlite3.connect(os.path.join(folder, name + ".db"))
    try:
        conn.backup(copy)
    finally:
        copy.close()


def _due(folder, today, every):
    """Is the newest automatic backup at least every days old?"""
    days = []
    for name in os.listdir(folder):
        if name.startswith("auto-") and name.endswith(".tbbackup"):
            try:
                days.append(date.fromisoformat(name[5:-9]))
            except ValueError:
                pass
    if not days:
        return True
    age = (date.fromisoformat(today) - max(days)).days
    return age < 0 or age >= every  # a wrong clock must not stop backups


def daily(conn, folder, dek, today, every=1, keep=KEEP):
    """At most one backup per every days, keeping the newest keep."""
    # an empty vault must not push older backups out
    if not conn.execute("SELECT 1 FROM notes LIMIT 1").fetchone():
        return
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"auto-{today}.tbbackup")
    if not os.path.exists(path) and _due(folder, today, every):
        create_auto(conn, path, dek)
    old = sorted(n for n in os.listdir(folder)
                 if n.startswith("auto-") and n.endswith(".tbbackup"))[:-max(1, keep)]
    for name in old:
        os.remove(os.path.join(folder, name))


def _open_auto(blob, password):
    _, salt, enc_dek, token = blob.split(b"\n", 3)
    if salt == DEVICE_MARK:  # opens only for the same user account
        return Fernet(device_key.unprotect(enc_dek.decode())).decrypt(token)
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                     salt=base64.urlsafe_b64decode(salt), iterations=600_000)
    kek = base64.urlsafe_b64encode(kdf.derive(password.encode()))
    return Fernet(Fernet(kek).decrypt(enc_dek)).decrypt(token)
