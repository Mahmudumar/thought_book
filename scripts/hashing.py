"""Salted, slow password hashes, still able to check old SHA-256 ones."""
import hashlib
import hmac
import os


def _scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1,
                          maxmem=64 * 1024 * 1024, dklen=32)


def make(password):
    salt = os.urandom(16)
    return f"scrypt${salt.hex()}${_scrypt(password, salt).hex()}"


def is_legacy(stored):
    return not stored.startswith("scrypt$")


def verify(password, stored):
    if not stored:
        return False
    if is_legacy(stored):
        return hmac.compare_digest(
            hashlib.sha256(password.encode()).hexdigest(), stored)
    try:
        _, salt, digest = stored.split("$")
        return hmac.compare_digest(
            _scrypt(password, bytes.fromhex(salt)).hex(), digest)
    except ValueError:
        return False
