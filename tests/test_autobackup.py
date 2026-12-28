"""AutoBackup: a daily safe copy of the databases, the newest seven days kept, an optional second place, and a failure that is told."""
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from app.autobackup import AutoBackup
from app.store import Store


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


def make(tmp_path, **kw):
    clock = Clock()
    store = Store(str(tmp_path / "agents.db"), clock=clock)
    with sqlite3.connect(tmp_path / "accounts.db") as c:
        c.execute("create table t (x)")
        c.execute("insert into t values ('kept')")
    return AutoBackup(store, str(tmp_path), clock, **kw), clock, store


def test_every_database_is_copied_and_readable(tmp_path):
    backup, clock, store = make(tmp_path)
    assert backup.maybe_run() is True
    day = tmp_path / "auto_backups" / "2026-12-06"
    assert sorted(os.listdir(day)) == ["accounts.db", "agents.db"]
    assert sqlite3.connect(day / "accounts.db").execute("select x from t").fetchone() == ("kept",)
    assert store.get_setting("auto_backup")["files"] == 2


def test_it_runs_once_a_day_not_every_half_minute(tmp_path):
    backup, clock, _ = make(tmp_path)
    assert backup.maybe_run() is True
    clock.now += timedelta(hours=23)
    assert backup.maybe_run() is False
    clock.now += timedelta(hours=2)
    assert backup.maybe_run() is True


def test_only_the_newest_seven_days_are_kept_and_nothing_else_is_touched(tmp_path):
    backup, clock, _ = make(tmp_path)
    keep = tmp_path / "auto_backups" / "notes"
    keep.mkdir(parents=True)
    for _ in range(10):
        backup.run()
        clock.now += timedelta(days=1)
    days = sorted(d for d in os.listdir(tmp_path / "auto_backups") if d != "notes")
    assert len(days) == 7 and days[-1] == "2026-12-15"
    assert keep.exists()


def test_a_second_folder_gets_the_same_copy(tmp_path):
    other = tmp_path / "other_drive"
    backup, _, store = make(tmp_path, extra_dir=str(other))
    backup.run()
    assert (other / "2026-12-06" / "agents.db").exists()
    assert store.get_setting("auto_backup")["folders"] == 2


def test_a_failure_is_told_and_tried_again_in_an_hour(tmp_path):
    blocker = tmp_path / "blocked"
    blocker.write_text("a file where a folder should be")
    backup, clock, store = make(tmp_path, extra_dir=str(blocker / "inside"))
    state = backup.run()
    assert state["error"]
    assert any("Backup problem" in e["message"] for e in store.events(10))
    clock.now += timedelta(minutes=30)
    assert backup.due() is False
    clock.now += timedelta(minutes=40)
    assert backup.due() is True


def test_the_heartbeat_has_the_backup_job(app):
    assert "backup" in [name for name, _ in app.extensions["hq"]["heartbeat"].jobs]


# ---- the encrypted full backup that leaves the computer ----
def test_with_a_folder_and_a_password_an_encrypted_full_backup_with_the_keys_goes_to_the_other_place(tmp_path):
    from app import backup as sealed
    (tmp_path / "connections.key").write_text("the-key-that-unseals-sign-ins")
    (tmp_path / "agent_hq.log").write_text("noise")
    other = tmp_path / "other_drive"
    backup, clock, store = make(tmp_path, extra_dir=str(other), password="a-long-backup-password")
    assert backup.protection()["encrypted"] is True
    backup.run()
    bundle = other / "agent-hq-backup-" f"{tmp_path.name}-2026-12-06.hqbackup"
    blob = bundle.read_bytes()
    assert b"the-key-that-unseals" not in blob and b"kept" not in blob          # nothing readable without the password
    restored = tmp_path / "restored"
    names = sealed.restore(blob, "a-long-backup-password", str(restored))
    assert "data/connections.key" in names and "data/accounts.db" in names and not any("auto_backups" in n for n in names)
    assert (restored / "data" / "connections.key").read_text() == "the-key-that-unseals-sign-ins"
    assert sqlite3.connect(restored / "data" / "accounts.db").execute("select x from t").fetchone() == ("kept",)
    try:
        sealed.restore(blob, "a-wrong-password-xx", str(tmp_path / "again"))
        raise AssertionError("a wrong password must not open it")
    except sealed.BackupError:
        pass
    assert store.get_setting("auto_backup")["encrypted_at"]


def test_without_a_folder_or_a_password_no_encrypted_backup_is_made_and_the_gap_is_visible(tmp_path):
    backup, _, _ = make(tmp_path, password="a-long-backup-password")             # a password but no second place
    backup.run()
    assert backup.protection() == {"offsite": False, "encrypted": False, "last_encrypted": ""}
    assert not [n for n in os.listdir(tmp_path) if n.endswith(".hqbackup")]
    other = tmp_path / "x"
    two = tmp_path / "two"
    two.mkdir()
    backup, _, _ = make(two, extra_dir=str(other), password="short")
    backup.run()
    assert backup.protection()["encrypted"] is False                              # too short a password: refused, plain copies only
    assert not list(other.glob("*.hqbackup"))


def test_only_the_newest_seven_encrypted_backups_are_kept_and_other_files_are_never_touched(tmp_path):
    other = tmp_path / "other_drive"
    other.mkdir()
    (other / "my-holiday-photos.hqbackup").write_text("not ours")
    (other / "agent-hq-backup-someone-else-2020-01-01.hqbackup").write_text("another install's")
    backup, clock, _ = make(tmp_path, extra_dir=str(other), password="a-long-backup-password")
    for _ in range(10):
        backup.run()
        clock.now += timedelta(days=1)
    ours = sorted(n for n in os.listdir(other) if n.startswith(f"agent-hq-backup-{tmp_path.name}-"))
    assert len(ours) == 7 and ours[-1].endswith("2026-12-15.hqbackup")
    assert (other / "my-holiday-photos.hqbackup").exists() and (other / "agent-hq-backup-someone-else-2020-01-01.hqbackup").exists()


def test_a_failed_encrypted_backup_is_told_not_hidden(tmp_path):
    other = tmp_path / "other_drive"
    backup, _, store = make(tmp_path, extra_dir=str(other), password="a-long-backup-password")
    other.write_text("a file where the folder should be")                         # the drive is not there / not writable
    backup.run()
    assert store.get_setting("auto_backup")["error"]
