import pytest
from cryptography.exceptions import InvalidSignature

import sign_release
from scripts import release_check


def test_only_the_signed_newer_installer_is_accepted(tmp_path):
    installer = tmp_path / "setup.exe"
    installer.write_bytes(b"real installer")
    public = sign_release.keygen(str(tmp_path / "key.pem"), b"pw")
    sign_release.sign(str(tmp_path / "key.pem"), b"pw", str(installer), "2.1.0")
    manifest = (tmp_path / "setup.exe.json").read_bytes()
    signature = (tmp_path / "setup.exe.sig").read_bytes()

    def check(current="2.0.0", data=manifest, key=public):
        return release_check.verify(str(installer), data, signature, current, key)

    assert check() == "2.1.0"
    with pytest.raises(ValueError):
        check(current="2.1.0")  # no downgrade or replay
    with pytest.raises(InvalidSignature):
        check(data=manifest.replace(b"2.1.0", b"9.9.9"))
    with pytest.raises(ValueError):
        check(key="")
    installer.write_bytes(b"tampered")
    with pytest.raises(ValueError):
        check()
