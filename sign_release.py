"""Release signing, run by the developer only.

    python sign_release.py keygen <private key file, outside the repository>
    python sign_release.py sign <private key file> <installer> <version>
"""
import base64
import getpass
import json
import os
import sys

from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from scripts.release_check import file_hash


def keygen(path, password):
    key = Ed25519PrivateKey.generate()
    data = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8,
                             ser.BestAvailableEncryption(password))
    with open(path, "xb") as f:  # never replace an existing key
        f.write(data)
    public = key.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw)
    return base64.b64encode(public).decode()


def sign(key_path, password, installer, number):
    """Writes <installer>.json and <installer>.sig beside the installer."""
    with open(key_path, "rb") as f:
        key = ser.load_pem_private_key(f.read(), password)
    manifest = json.dumps({"version": number, "file": os.path.basename(installer),
                           "sha256": file_hash(installer)}).encode()
    with open(installer + ".json", "wb") as f:
        f.write(manifest)
    with open(installer + ".sig", "wb") as f:
        f.write(base64.b64encode(key.sign(manifest)))


if __name__ == "__main__":
    command, *args = sys.argv[1:] or [""]
    if command == "keygen" and len(args) == 1:
        first = getpass.getpass("New key password: ")
        if not first or first != getpass.getpass("Again: "):
            sys.exit("Passwords are empty or differ.")
        print("PUBLIC_KEY =", repr(keygen(args[0], first.encode())))
    elif command == "sign" and len(args) == 3:
        sign(args[0], getpass.getpass("Key password: ").encode(), *args[1:])
    else:
        sys.exit(__doc__)
