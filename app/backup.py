"""A password-protected copy of what cannot be made again: accounts, posts, platform tokens, keys, lessons, characters, own music.

Finished and half-made videos, downloaded voice models and previews are left out (they are big and can be remade). The copy is a zip
sealed with AES-256-GCM under a key stretched from the password (scrypt): without the password it cannot be read, and a changed
file is refused. Restoring never overwrites anything: it unpacks into a new, empty folder.

    python -m app.backup restore agent-hq-backup-2026-12-05.hqbackup --to restored
"""
import argparse
import getpass
import hashlib
import io
import os
import secrets
import sqlite3
import tempfile
import zipfile

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"AGENTHQ1"
MIN_PASSWORD = 10
SKIP_DIRS = {"media", "models", "previews", "voice_samples", "dev_backups", "auto_backups", "outbox", "tmp", "__pycache__"}
SKIP_ENDS = (".log", ".lock", "-wal", "-shm", "-journal", ".tmp", ".part")
TOO_BIG = 100 * 1024 * 1024


class BackupError(ValueError):
    pass


def _key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2 ** 15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)


def _database(path: str) -> bytes:
    """A consistent copy of a database that may be in use."""
    with tempfile.TemporaryDirectory() as folder:
        copy = os.path.join(folder, "copy.db")
        source, target = sqlite3.connect(path, timeout=30), sqlite3.connect(copy)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        with open(copy, "rb") as f:
            return f.read()


def files(data_dir: str):
    """(path on disk, name in the copy) for everything worth keeping."""
    for folder, dirs, names in os.walk(data_dir):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS]
        for name in names:
            path = os.path.join(folder, name)
            if not name.lower().endswith(SKIP_ENDS) and os.path.getsize(path) <= TOO_BIG:
                yield path, "data/" + os.path.relpath(path, data_dir).replace(os.sep, "/")


def make(data_dir: str, password: str, extra=()) -> bytes:
    """extra: more files as (path, name), such as .env."""
    if len(str(password or "")) < MIN_PASSWORD:
        raise BackupError(f"Give the backup a password of at least {MIN_PASSWORD} characters.")
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for path, name in [*files(data_dir), *extra]:
            if not os.path.isfile(path):
                continue
            if path.endswith(".db"):
                z.writestr(name, _database(path))
            else:
                z.write(path, name)
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    return MAGIC + salt + nonce + AESGCM(_key(password, salt)).encrypt(nonce, packed.getvalue(), MAGIC)


def restore(blob: bytes, password: str, folder: str) -> list:
    """Unpack into `folder`, which must be new or empty. Returns the names written."""
    if not blob.startswith(MAGIC) or len(blob) < 52:
        raise BackupError("That is not an Agent HQ backup.")
    salt, nonce, sealed = blob[8:24], blob[24:36], blob[36:]
    try:
        plain = AESGCM(_key(password, salt)).decrypt(nonce, sealed, MAGIC)
    except InvalidTag:
        raise BackupError("Wrong password, or the file was changed.") from None
    if os.path.exists(folder) and os.listdir(folder):
        raise BackupError("Restore into a new or empty folder: nothing is overwritten.")
    root = os.path.realpath(folder)
    with zipfile.ZipFile(io.BytesIO(plain)) as z:
        names = z.namelist()
        for name in names:
            if not os.path.realpath(os.path.join(root, name)).startswith(root + os.sep):
                raise BackupError("The backup holds a path that leaves the folder.")
        z.extractall(root)
    return names


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m app.backup", description="Unpack an Agent HQ backup into a new folder.")
    parser.add_argument("action", choices=["restore"])
    parser.add_argument("file")
    parser.add_argument("--to", default="restored")
    args = parser.parse_args(argv)
    with open(args.file, "rb") as f:
        blob = f.read()
    try:
        names = restore(blob, getpass.getpass("Backup password: "), args.to)
    except BackupError as exc:
        raise SystemExit(str(exc))
    print(f"Unpacked {len(names)} files into {args.to}. To use them: stop Agent HQ, keep your current data folder aside, "
          f"then move {args.to}/data (and .env) into the project.")


if __name__ == "__main__":
    main()
