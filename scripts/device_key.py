"""Protects the data key with something only this user account holds.

Windows: DPAPI. Elsewhere (development only): a random key in a 0600 file.
"""
import base64
import os
import sys

from cryptography.fernet import Fernet

from scripts.constants import HIDDEN_FOLDER

KEY_FILE = HIDDEN_FOLDER / "device.key"


def _dpapi(data, protect):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD),
                    ("data", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = Blob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    flags = 0x1  # CRYPTPROTECT_UI_FORBIDDEN
    if not function(ctypes.byref(source), None, None, None, None, flags,
                    ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        kernel32.LocalFree(result.data)


def _file_cipher(create):
    if create and not KEY_FILE.exists():
        fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
            f.flush()
            os.fsync(f.fileno())
    return Fernet(KEY_FILE.read_bytes())


def protect(data: bytes) -> str:
    if sys.platform == "win32":
        return base64.b64encode(_dpapi(data, True)).decode()
    return _file_cipher(True).encrypt(data).decode()


def unprotect(token: str) -> bytes:
    if sys.platform == "win32":
        return _dpapi(base64.b64decode(token), False)
    return _file_cipher(False).decrypt(token.encode())
