"""Platform sign-ins are sealed in the database: a copy of agents.db alone holds no usable token."""
import json
import sqlite3

from app.store import Store


def raw(store):
    with sqlite3.connect(store.path) as c:
        return c.execute("SELECT data FROM connections WHERE platform = 'youtube'").fetchone()[0]


def test_tokens_are_not_readable_in_the_database_file(tmp_path):
    store = Store(str(tmp_path / "a.db"))
    store.save_connection("youtube", {"refresh_token": "SECRET-REFRESH", "access_token": "SECRET-ACCESS"}, "Tan Tan")
    text = raw(store)
    assert "SECRET" not in text and text.startswith("enc1:")
    assert store.get_connection("youtube")["data"]["refresh_token"] == "SECRET-REFRESH"


def test_plain_sign_ins_from_before_are_sealed_on_start(tmp_path):
    store = Store(str(tmp_path / "a.db"))
    with sqlite3.connect(store.path) as c:
        c.execute("INSERT INTO connections (platform, data, account, updated_at) VALUES ('youtube', ?, 'x', 'now')", (json.dumps({"refresh_token": "OLD"}),))
    assert store.get_connection("youtube")["data"]["refresh_token"] == "OLD"        # still readable before sealing
    assert store.seal_connections() == 1 and "OLD" not in raw(store)
    assert store.get_connection("youtube")["data"]["refresh_token"] == "OLD" and store.seal_connections() == 0


def test_a_second_store_on_the_same_folder_opens_them_and_a_lost_key_is_said_plainly(tmp_path):
    Store(str(tmp_path / "a.db")).save_connection("youtube", {"refresh_token": "R"}, "x")
    assert Store(str(tmp_path / "a.db")).get_connection("youtube")["data"]["refresh_token"] == "R"
    (tmp_path / "connections.key").unlink()
    again = Store(str(tmp_path / "a.db"))
    assert again.get_connection("youtube") is None                   # not connected, not a crash: the owner just connects again
    assert "connections.key" in again.get_setting("connection_problems")["youtube"]


def test_the_sealed_backup_carries_the_key(tmp_path):
    from app import backup
    store = Store(str(tmp_path / "a.db"))
    store.save_connection("youtube", {"refresh_token": "R"}, "x")
    names = [name for _, name in backup.files(str(tmp_path))]
    assert "data/connections.key" in names
