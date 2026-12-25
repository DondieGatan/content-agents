"""SQLite storage for posts and the event log. One short-lived connection per call, so the web request threads, the
background pipeline threads and the ticker never share a connection."""
import json
import os
import sqlite3
from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken

STATUSES = (
    "new", "editing", "checking_edit", "thumbnail", "drafting", "reviewing", "ready_for_approval", "blocked",
    "scheduled", "posted", "failed", "rejected",
)
WORKING = ("new", "editing", "checking_edit", "thumbnail", "drafting", "reviewing")
DELIVERY_STATUSES = ("scheduled", "posted", "inbox", "failed", "cancelled")   # inbox: uploaded, not public yet (a TikTok draft, or booked on YouTube)

SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  brief TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new',
  caption TEXT NOT NULL DEFAULT '',
  issues TEXT NOT NULL DEFAULT '[]',
  notes TEXT NOT NULL DEFAULT '[]',
  revisions INTEGER NOT NULL DEFAULT 0,
  has_media INTEGER NOT NULL DEFAULT 0,
  approved_at TEXT,
  scheduled_at TEXT,
  posted_at TEXT,
  error TEXT NOT NULL DEFAULT '',
  attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  agent TEXT NOT NULL,
  post_id INTEGER,
  message TEXT NOT NULL,
  level TEXT NOT NULL DEFAULT 'info'
);
CREATE TABLE IF NOT EXISTS deliveries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL,
  platform TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'scheduled',
  scheduled_at TEXT,
  posted_at TEXT,
  ref TEXT NOT NULL DEFAULT '',
  error TEXT NOT NULL DEFAULT '',
  attempts INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL,
  UNIQUE (post_id, platform)
);
CREATE TABLE IF NOT EXISTS connections (
  platform TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  account TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meetings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topic TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'running',
  engine TEXT NOT NULL DEFAULT '',
  talk TEXT NOT NULL DEFAULT '[]',
  summary TEXT NOT NULL DEFAULT '',
  error TEXT NOT NULL DEFAULT '',
  started_by TEXT NOT NULL DEFAULT 'owner',
  created_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE TABLE IF NOT EXISTS ideas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  meeting_id INTEGER NOT NULL,
  title TEXT NOT NULL,
  data TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'new',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""

# columns added after the first version: an older database is upgraded in place when the app starts
ADDED = {
    "posts": [("kind", "TEXT NOT NULL DEFAULT 'photo'"), ("platforms", "TEXT NOT NULL DEFAULT '[]'"), ("seo", "TEXT NOT NULL DEFAULT '{}'"),
              ("edit", "TEXT NOT NULL DEFAULT '{}'"), ("thumb", "TEXT NOT NULL DEFAULT '{}'"), ("requeues", "INTEGER NOT NULL DEFAULT 0")],
    "events": [("level", "TEXT NOT NULL DEFAULT 'info'"), ("actor", "TEXT NOT NULL DEFAULT ''")],
    "meetings": [("pitch", "TEXT NOT NULL DEFAULT ''")],
}

UPDATABLE = {
    "title", "brief", "status", "caption", "issues", "notes", "revisions", "has_media", "approved_at",
    "scheduled_at", "posted_at", "error", "attempts", "kind", "platforms", "seo", "edit", "thumb", "requeues",
}
JSON_FIELDS = {"issues": "[]", "notes": "[]", "platforms": "[]", "seo": "{}", "edit": "{}", "thumb": "{}"}


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


SEAL = "enc1:"


class Store:
    def __init__(self, path: str, clock=utcnow):
        self.path = path
        self.clock = clock
        self._fernet = None
        with self._conn() as c:
            c.execute("PRAGMA journal_mode=WAL")   # readers never wait for the writer, and writers queue instead of failing "database is locked"
            c.executescript(SCHEMA)
            for table, cols in ADDED.items():
                have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
                for name, decl in cols:
                    if name not in have:
                        c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

    def _vault(self):
        """The key that seals platform sign-ins in the database: a file next to it (connections.key), made on first use. A copy of
        agents.db alone (a backup, a synced folder) then holds no usable token. None when the folder cannot be written."""
        if self._fernet is None:
            folder = os.path.dirname(os.path.abspath(self.path))
            key_file = os.path.join(folder, "connections.key")
            try:
                if not os.path.isfile(key_file):
                    with open(key_file, "wb") as f:
                        f.write(Fernet.generate_key())
                    try:
                        os.chmod(key_file, 0o600)
                    except OSError:
                        pass
                with open(key_file, "rb") as f:
                    self._fernet = Fernet(f.read().strip())
            except (OSError, ValueError):
                self._fernet = False
        return self._fernet or None

    def _seal(self, data: dict) -> str:
        raw = json.dumps(data)
        vault = self._vault()
        return SEAL + vault.encrypt(raw.encode()).decode() if vault else raw

    def _open(self, text: str) -> dict:
        if text.startswith(SEAL):
            vault = self._vault()
            if vault is None:
                raise ValueError("the sign-in key (connections.key) is missing")
            try:
                return json.loads(vault.decrypt(text[len(SEAL):].encode()).decode())
            except InvalidToken:
                raise ValueError("the saved sign-ins cannot be opened with this connections.key") from None
        return json.loads(text)

    def seal_connections(self) -> int:
        """Seal any sign-in still stored as plain text (from before sealing existed). Returns how many were sealed."""
        if self._vault() is None:
            return 0
        done = 0
        with self._conn() as c:
            for row in c.execute("SELECT platform, data FROM connections").fetchall():
                if not row["data"].startswith(SEAL):
                    c.execute("UPDATE connections SET data = ? WHERE platform = ?", (self._seal(json.loads(row["data"])), row["platform"]))
                    done += 1
        return done

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA synchronous=NORMAL")   # safe with WAL: a crash can lose the last moment, never corrupt the file
        return c

    @staticmethod
    def _row(row):
        if row is None:
            return None
        d = dict(row)
        for f, empty in JSON_FIELDS.items():
            d[f] = json.loads(d.get(f) or empty)
        d["has_media"] = bool(d["has_media"])
        return d

    def create_post(self, title: str, brief: str, kind: str = "photo", platforms=None) -> int:
        now = iso(self.clock())
        with self._conn() as c:
            cur = c.execute(
                "INSERT INTO posts (title, brief, kind, platforms, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (title, brief, kind, json.dumps(platforms or []), now, now),
            )
            return cur.lastrowid

    def get_post(self, post_id: int):
        with self._conn() as c:
            return self._row(c.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone())

    def update_post(self, post_id: int, **fields):
        bad = set(fields) - UPDATABLE
        if bad:
            raise ValueError(f"cannot update {sorted(bad)}")
        if "status" in fields and fields["status"] not in STATUSES:
            raise ValueError(f"unknown status {fields['status']!r}")
        for f in JSON_FIELDS:
            if f in fields:
                fields[f] = json.dumps(fields[f])
        if "has_media" in fields:
            fields["has_media"] = int(bool(fields["has_media"]))
        fields["updated_at"] = iso(self.clock())
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE posts SET {cols} WHERE id = ?", (*fields.values(), post_id))

    def list_posts(self, limit: int = 50):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM posts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._row(r) for r in rows]

    def counts(self):
        with self._conn() as c:
            rows = c.execute("SELECT status, COUNT(*) AS n FROM posts GROUP BY status").fetchall()
        return {r["status"]: r["n"] for r in rows}

    def scheduled_times(self):
        """Every slot already taken (scheduled or posted), as datetimes."""
        with self._conn() as c:
            rows = c.execute(
                "SELECT scheduled_at FROM posts WHERE scheduled_at IS NOT NULL AND kind = 'photo' AND status IN ('scheduled', 'posted', 'failed')"
            ).fetchall()
        return [parse_iso(r["scheduled_at"]) for r in rows]

    def due_posts(self, now: datetime):
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM posts WHERE status = 'scheduled' AND kind = 'photo' AND scheduled_at <= ? ORDER BY scheduled_at", (iso(now),)
            ).fetchall()
        return [self._row(r) for r in rows]

    def log(self, agent: str, post_id, message: str, level: str = "info", actor: str = ""):
        with self._conn() as c:
            c.execute(
                "INSERT INTO events (ts, agent, post_id, message, level, actor) VALUES (?, ?, ?, ?, ?, ?)",
                (iso(self.clock()), agent, post_id, message[:300], level, actor[:120]),
            )

    def audit(self, limit: int = 500):
        """Who did what: every decision a person made (approve, reject, edit ...), newest first."""
        with self._conn() as c:
            rows = c.execute("SELECT ts, actor, post_id, message FROM events WHERE actor != '' ORDER BY id DESC LIMIT ?",
                             (max(1, min(int(limit), 5000)),)).fetchall()
        return [dict(r) for r in rows]

    def events(self, limit: int = 40):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # ---- what the manager looks at -----------------------------------------------------------------------------------------
    def posts_in(self, statuses):
        marks = ",".join("?" * len(statuses))
        with self._conn() as c:
            rows = c.execute(f"SELECT * FROM posts WHERE status IN ({marks}) ORDER BY id", tuple(statuses)).fetchall()
        return [self._row(r) for r in rows]

    def agent_activity(self, since: datetime):
        """{agent: {"done": n, "errors": n, "last": ts}}: work logged since `since`, and each agent's last entry ever."""
        with self._conn() as c:
            rows = c.execute(
                "SELECT agent, SUM(level = 'info') AS done, SUM(level = 'error') AS errors FROM events WHERE ts >= ? GROUP BY agent",
                (iso(since),)).fetchall()
            last = c.execute("SELECT agent, MAX(ts) AS last FROM events GROUP BY agent").fetchall()
        out = {r["agent"]: {"done": r["done"] or 0, "errors": r["errors"] or 0, "last": None} for r in rows}
        for r in last:
            out.setdefault(r["agent"], {"done": 0, "errors": 0, "last": None})["last"] = r["last"]
        return out

    # ---- deliveries: one per platform for a video post ---------------------------------------------------------------------
    def add_delivery(self, post_id: int, platform: str, scheduled_at: str):
        now = iso(self.clock())
        with self._conn() as c:
            c.execute(
                "INSERT INTO deliveries (post_id, platform, status, scheduled_at, updated_at) VALUES (?, ?, 'scheduled', ?, ?) "
                "ON CONFLICT (post_id, platform) DO UPDATE SET status = 'scheduled', scheduled_at = excluded.scheduled_at, "
                "error = '', updated_at = excluded.updated_at", (post_id, platform, scheduled_at, now))

    def update_delivery(self, delivery_id: int, **fields):
        allowed = {"status", "scheduled_at", "posted_at", "ref", "error", "attempts"}
        if set(fields) - allowed:
            raise ValueError("cannot update that")
        if "status" in fields and fields["status"] not in DELIVERY_STATUSES:
            raise ValueError("unknown delivery status")
        fields["updated_at"] = iso(self.clock())
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE deliveries SET {cols} WHERE id = ?", (*fields.values(), delivery_id))

    def deliveries_for(self, post_id: int):
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM deliveries WHERE post_id = ? ORDER BY platform", (post_id,)).fetchall()]

    def due_deliveries(self, now: datetime):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM deliveries WHERE status = 'scheduled' AND scheduled_at <= ? ORDER BY scheduled_at",
                             (iso(now),)).fetchall()
        return [dict(r) for r in rows]

    def platform_times(self, platform: str):
        with self._conn() as c:
            rows = c.execute("SELECT scheduled_at FROM deliveries WHERE platform = ? AND scheduled_at IS NOT NULL "
                             "AND (status IN ('scheduled', 'posted', 'failed') OR status = 'inbox' AND ref LIKE '%booked on YouTube%')",
                             (platform,)).fetchall()
        return [parse_iso(r["scheduled_at"]) for r in rows]

    def platform_deliveries(self, platform: str):
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM deliveries WHERE platform = ?", (platform,))]

    def recent_deliveries(self, platform: str, limit: int = 5):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM deliveries WHERE platform = ? AND status IN ('posted', 'failed') "
                             "ORDER BY updated_at DESC, id DESC LIMIT ?", (platform, limit)).fetchall()
        return [dict(r) for r in rows]

    # ---- connected accounts (tokens stay here: never in responses or logs) ------------------------------------------------
    def save_connection(self, platform: str, data: dict, account: str):
        self.set_connection_problem(platform, "")      # a sign-in that was just saved works until a platform says otherwise
        with self._conn() as c:
            c.execute("INSERT INTO connections (platform, data, account, updated_at) VALUES (?, ?, ?, ?) ON CONFLICT (platform) "
                      "DO UPDATE SET data = excluded.data, account = excluded.account, updated_at = excluded.updated_at",
                      (platform, self._seal(data), account[:80], iso(self.clock())))

    def get_connection(self, platform: str):
        with self._conn() as c:
            row = c.execute("SELECT * FROM connections WHERE platform = ?", (platform,)).fetchone()
        if row is None:
            return None
        try:
            data = self._open(row["data"])
        except ValueError as exc:          # the key is gone: treat it as not connected and say why, instead of breaking every page
            self.set_connection_problem(platform, f"Connect {platform} again: {exc}.")
            return None
        return {"data": data, "account": row["account"], "updated_at": row["updated_at"]}

    def delete_connection(self, platform: str):
        self.set_connection_problem(platform, "")
        with self._conn() as c:
            c.execute("DELETE FROM connections WHERE platform = ?", (platform,))

    def connection_problem(self, platform: str) -> str:
        """Why the saved sign-in no longer works ("" while nothing is known to be wrong). The card must not say Connected then."""
        return str((self.get_setting("connection_problems", {}) or {}).get(platform, ""))

    def set_connection_problem(self, platform: str, why: str):
        found = dict(self.get_setting("connection_problems", {}) or {})
        if bool(found.get(platform)) == bool(why) and found.get(platform, "") == why:
            return
        found.pop(platform, None)
        if why:
            found[platform] = why[:200]
        self.set_setting("connection_problems", found)

    # ---- small settings (for example the platforms the manager paused) -----------------------------------------------------
    def get_setting(self, key: str, default=None):
        with self._conn() as c:
            row = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set_setting(self, key: str, value):
        with self._conn() as c:
            c.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                      (key, json.dumps(value)))

    # ---- the team room: meetings (who said what) and the project ideas they end with ------------------------------------------
    @staticmethod
    def _meeting(row):
        if row is None:
            return None
        d = dict(row)
        d["talk"] = json.loads(d["talk"] or "[]")
        return d

    def create_meeting(self, topic: str, started_by: str = "owner", engine: str = "", pitch: str = "") -> int:
        with self._conn() as c:
            return c.execute("INSERT INTO meetings (topic, started_by, engine, pitch, created_at) VALUES (?, ?, ?, ?, ?)",
                             (topic, started_by, engine, pitch, iso(self.clock()))).lastrowid

    def update_meeting(self, meeting_id: int, **fields):
        allowed = {"status", "talk", "summary", "error", "engine", "finished_at"}
        fields = {k: (json.dumps(v, ensure_ascii=False) if k == "talk" else v) for k, v in fields.items() if k in allowed}
        if fields:
            with self._conn() as c:
                c.execute(f"UPDATE meetings SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?", (*fields.values(), meeting_id))

    def get_meeting(self, meeting_id: int):
        with self._conn() as c:
            return self._meeting(c.execute("SELECT * FROM meetings WHERE id = ?", (meeting_id,)).fetchone())

    def latest_meeting(self):
        with self._conn() as c:
            return self._meeting(c.execute("SELECT * FROM meetings ORDER BY id DESC LIMIT 1").fetchone())

    def list_meetings(self, limit: int = 30):
        """Past meetings, newest first, without their talk: for the history list."""
        with self._conn() as c:
            rows = c.execute("SELECT m.id, m.topic, m.pitch, m.started_by, m.status, m.engine, m.created_at, m.finished_at, "
                             "(SELECT COUNT(*) FROM ideas i WHERE i.meeting_id = m.id) AS idea_count "
                             "FROM meetings m ORDER BY m.id DESC LIMIT ?", (limit,))
            return [dict(r) for r in rows]

    def recent_idea_titles(self, limit: int = 40):
        """Every idea suggested lately, whatever happened to it: so the team does not pitch the same thing twice."""
        with self._conn() as c:
            return [r[0] for r in c.execute("SELECT title FROM ideas ORDER BY id DESC LIMIT ?", (limit,))]

    def meeting_ideas(self, meeting_id: int):
        with self._conn() as c:
            return [self._idea(r) for r in c.execute("SELECT * FROM ideas WHERE meeting_id = ? ORDER BY id", (meeting_id,))]

    def running_meetings(self):
        with self._conn() as c:
            return [self._meeting(r) for r in c.execute("SELECT * FROM meetings WHERE status = 'running'")]

    def add_idea(self, meeting_id: int, title: str, data: dict) -> int:
        now = iso(self.clock())
        with self._conn() as c:
            return c.execute("INSERT INTO ideas (meeting_id, title, data, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                             (meeting_id, title, json.dumps(data, ensure_ascii=False), now, now)).lastrowid

    @staticmethod
    def _idea(row):
        if row is None:
            return None
        d = dict(row)
        d.update(json.loads(d.pop("data") or "{}"))
        return d

    def get_idea(self, idea_id: int):
        with self._conn() as c:
            return self._idea(c.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone())

    def list_ideas(self, statuses=("new", "used"), limit: int = 12):
        marks = ",".join("?" * len(statuses))
        with self._conn() as c:
            rows = c.execute(f"SELECT * FROM ideas WHERE status IN ({marks}) ORDER BY meeting_id DESC, id ASC LIMIT ?", (*statuses, limit))
            return [self._idea(r) for r in rows]

    def delete_post(self, post_id: int):
        with self._conn() as c:
            c.execute("DELETE FROM deliveries WHERE post_id = ?", (post_id,))
            c.execute("DELETE FROM posts WHERE id = ?", (post_id,))

    def set_idea_status(self, idea_id: int, status: str):
        with self._conn() as c:
            c.execute("UPDATE ideas SET status = ?, updated_at = ? WHERE id = ?", (status, iso(self.clock()), idea_id))
