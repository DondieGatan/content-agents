"""AutoBackup: a daily copy of the databases, so a broken file or a bad update never loses the post history, the accounts or the platform tokens.

Once a day (from the heartbeat) every top-level *.db in the data folder is copied with SQLite's own backup call (safe while the app uses it)
into data/auto_backups/<date>/, the newest seven days are kept and older ones are removed. If the BACKUP_DIR setting in .env names another
folder (another drive, OneDrive, a USB stick) the same copy goes there too, which is what protects against a dead disk. If BACKUP_PASSWORD
(10 characters or more) is also set, that folder gets a daily ENCRYPTED full backup as well (accounts, posts, platform sign-in keys, lessons,
characters, own music: the same as the on-request backup), so a lost disk loses neither the data nor the keys that unseal the sign-ins, and
nobody who finds the folder can read it. The password stays in .env on this PC: keep a copy somewhere else, because nothing can open the
backup without it. Only copies this job made are ever removed. A failed copy is logged and tried again in an hour; it is never silent."""
import os
import re
import shutil
import sqlite3
from datetime import timedelta

from . import backup as sealed, trace
from .store import iso, parse_iso

EVERY = timedelta(hours=24)
RETRY = timedelta(hours=1)
KEEP = 7


class AutoBackup:
    def __init__(self, store, data_dir, clock, extra_dir=None, keep=KEEP, password=None):
        self.store, self.data_dir, self.clock, self.keep = store, data_dir, clock, keep
        self.extra_dir = extra_dir or None
        self.password = password if password and len(str(password)) >= sealed.MIN_PASSWORD else None
        self.folders = [os.path.join(data_dir, "auto_backups")] + ([extra_dir] if extra_dir else [])

    def protection(self) -> dict:
        """What would survive a dead disk: {"offsite": copies go to another folder, "encrypted": a full encrypted backup goes there too}."""
        s = self.state()
        return {"offsite": bool(self.extra_dir), "encrypted": bool(self.extra_dir and self.password), "last_encrypted": s.get("encrypted_at", "")}

    def state(self) -> dict:
        return self.store.get_setting("auto_backup", {}) or {}

    def due(self) -> bool:
        s = self.state()
        if not s.get("at"):
            return True
        return self.clock() - parse_iso(s["at"]) >= (RETRY if s.get("error") else EVERY)

    def maybe_run(self) -> bool:
        if not self.due():
            return False
        self.run()
        return True

    def databases(self) -> list:
        return sorted(os.path.join(self.data_dir, n) for n in os.listdir(self.data_dir)
                      if n.lower().endswith(".db") and os.path.isfile(os.path.join(self.data_dir, n)))

    def run(self) -> dict:
        day = self.clock().strftime("%Y-%m-%d")
        copied, error = [], ""
        for root in self.folders:
            try:
                target = os.path.join(root, day)
                os.makedirs(target, exist_ok=True)
                for path in self.databases():
                    self._copy(path, os.path.join(target, os.path.basename(path)))
                    copied.append(os.path.join(target, os.path.basename(path)))
                self._trim(root)
            except (OSError, sqlite3.Error) as e:
                error = f"{type(e).__name__}: {trace.scrub(str(e))}"
                trace.note("auto backup")
        encrypted_at = self.state().get("encrypted_at", "")
        if self.extra_dir and self.password:
            try:
                self._full_backup(day)
                encrypted_at = iso(self.clock())
            except (OSError, sqlite3.Error, sealed.BackupError) as e:
                error = error or f"{type(e).__name__}: {trace.scrub(str(e))}"
                trace.note("auto backup (encrypted)")
        state = {"at": iso(self.clock()), "files": len(copied), "error": error, "folders": len(self.folders), "encrypted_at": encrypted_at}
        self.store.set_setting("auto_backup", state)
        self.store.log("chief", None, f"Backup problem: {error}. I will try again in an hour." if error else f"Backed up {len(copied)} database file(s).",
                       level="error" if error else "info")
        return state

    def _prefix(self):
        return f"agent-hq-backup-{os.path.basename(os.path.normpath(self.data_dir)) or 'data'}-"

    def _name(self, day):
        return f"{self._prefix()}{day}.hqbackup"

    def _full_backup(self, day):
        """The encrypted full backup, written beside the plain copies in the second folder (never half-written: made aside, then renamed)."""
        os.makedirs(self.extra_dir, exist_ok=True)
        blob = sealed.make(self.data_dir, self.password)
        final = os.path.join(self.extra_dir, self._name(day))
        with open(final + ".part", "wb") as f:
            f.write(blob)
        os.replace(final + ".part", final)
        pattern = re.compile(re.escape(self._prefix()) + r"\d{4}-\d{2}-\d{2}" + re.escape(".hqbackup"))
        mine = sorted(n for n in os.listdir(self.extra_dir) if pattern.fullmatch(n))          # only this job's own files, never anything else
        for old in mine[:-self.keep]:
            os.remove(os.path.join(self.extra_dir, old))

    @staticmethod
    def _copy(source_path, target_path):
        source, target = sqlite3.connect(source_path, timeout=30), sqlite3.connect(target_path)
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()

    def _trim(self, root):
        """Remove the oldest day folders beyond the newest `keep`. Only folders named like a date are touched."""
        days = sorted(d for d in os.listdir(root) if len(d) == 10 and d[4] == "-" and d[7] == "-" and os.path.isdir(os.path.join(root, d)))
        for old in days[:-self.keep]:
            shutil.rmtree(os.path.join(root, old), ignore_errors=True)
