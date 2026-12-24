"""Is a downloaded installer the one the developer released?

A release has a manifest (version, file name, SHA-256) and an Ed25519 signature
of the manifest's exact bytes. The private key never ships with the app.
"""
import base64
import hashlib
import json
import os

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from packaging import version

# Base64, printed by "python sign_release.py keygen". Empty refuses everything.
PUBLIC_KEY = ""


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(installer, manifest, signature, current, public_key=None):
    """The new version number. Raises on any doubt.
    manifest and signature are bytes, current is the running version."""
    key = PUBLIC_KEY if public_key is None else public_key
    if not key:
        raise ValueError("No release key is built into this app")
    Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(
        base64.b64decode(signature), manifest)  # before reading the manifest
    info = json.loads(manifest)
    if info["file"] != os.path.basename(installer):
        raise ValueError("Wrong file name")
    if version.parse(info["version"]) <= version.parse(current):
        raise ValueError("Not newer than this version")
    if file_hash(installer) != info["sha256"]:
        raise ValueError("The file does not match the release")
    return info["version"]
