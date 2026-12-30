"""Create the local release key and sign a Windows installer manifest."""
import base64
import getpass
import hashlib
import json
import re
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

KEY = Path.home() / "nhu-release-key.pem"
MAX_SIZE = 600 * 1024 * 1024
VERSION_RE = re.compile(r"\d{1,4}(?:\.\d{1,4}){2}\Z")


def fail(message):
    raise SystemExit(message)


def keygen():
    if KEY.exists():
        fail(f"A release key already exists at {KEY}; it was not replaced.")
    password = getpass.getpass("Choose a password for the release key: ")
    if len(password) < 12:
        fail("Use a passphrase with at least 12 characters.")
    if password != getpass.getpass("Enter the password again: "):
        fail("Passwords did not match. No key was created.")

    key = Ed25519PrivateKey.generate()
    encoded = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password.encode("utf-8")),
    )
    temporary = KEY.with_suffix(KEY.suffix + ".tmp")
    try:
        temporary.write_bytes(encoded)
        temporary.replace(KEY)
    finally:
        temporary.unlink(missing_ok=True)

    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    print(f"Private key saved outside the repository: {KEY}")
    print("Back it up securely. Never commit or share it.")
    print("PUBLIC_KEY = " + base64.b64encode(public).decode("ascii"))


def sign(args):
    if len(args) < 3:
        fail('Usage: python app/sign_release.py sign <installer.exe> <X.Y.Z> ["release note" ...]')
    installer = Path(args[1]).expanduser().resolve()
    version = args[2]
    notes = args[3:]
    if not VERSION_RE.fullmatch(version):
        fail("Version must use X.Y.Z format, for example 1.0.8.")
    if installer.name != f"NativeHomeUse-Setup-{version}.exe" or not installer.is_file():
        fail(f"Expected an existing NativeHomeUse-Setup-{version}.exe installer.")
    size = installer.stat().st_size
    if not 0 < size <= MAX_SIZE:
        fail("Installer is empty or exceeds the 600 MiB signing limit.")
    if any(len(note) > 160 for note in notes) or len(notes) > 6:
        fail("Provide at most 6 release notes, each no longer than 160 characters.")
    if not KEY.is_file():
        fail(f"Release key not found at {KEY}. Run the keygen command first.")

    password = getpass.getpass("Password for the release key: ").encode("utf-8")
    key = serialization.load_pem_private_key(KEY.read_bytes(), password=password)
    with installer.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    payload = json.dumps(
        {"version": version, "size": size, "notes": notes, "sha256": digest},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    manifest = installer.with_name("update.json")
    signature = installer.with_name("update.json.sig")
    manifest_tmp = manifest.with_suffix(manifest.suffix + ".tmp")
    signature_tmp = signature.with_suffix(signature.suffix + ".tmp")
    try:
        manifest_tmp.write_bytes(payload)
        signature_tmp.write_bytes(base64.b64encode(key.sign(payload)))
        manifest_tmp.replace(manifest)
        signature_tmp.replace(signature)
    finally:
        manifest_tmp.unlink(missing_ok=True)
        signature_tmp.unlink(missing_ok=True)
    print(f"Signed {installer.name}; created {manifest.name} and {signature.name}.")


def main(argv):
    if len(argv) < 2 or argv[1] not in {"keygen", "sign"}:
        fail('Usage: python app/sign_release.py keygen | sign <installer.exe> <X.Y.Z> ["release note" ...]')
    if argv[1] == "keygen":
        if len(argv) != 2:
            fail("Usage: python app/sign_release.py keygen")
        keygen()
    else:
        sign(argv[1:])


if __name__ == "__main__":
    main(sys.argv)
