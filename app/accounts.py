"""People and workspaces: who may sign in, which brands (workspaces) they may open, and what they may do there.

  * an account is an e-mail and a password (stored only as a salted scrypt hash), with an optional second step: a 6-digit code
    from an authenticator app (TOTP, RFC 6238);
  * a workspace is one brand with its own Agent HQ (its own posts, music, lessons, schedule and platform connections);
  * a membership gives an account a role in a workspace: owner (everything, including settings, platform keys and people),
    editor (make posts, run the team, Autopilot and music), approver (approve, reject, ask for changes) or viewer (look only).
The first account made is the admin: owner of every workspace, and the only one who can add people and workspaces."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import struct
import time
from contextlib import contextmanager

from werkzeug.security import check_password_hash, generate_password_hash

ROLES = ("viewer", "approver", "editor", "owner")
RANK = {r: i for i, r in enumerate(ROLES)}
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,24}$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,30}$")
MIN_PASSWORD = 10
LINK_TRIES, LINK_TRIES_ALL = 5, 20      # wrong WhatsApp linking codes: from one number in an hour, from everyone in 15 minutes

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', password TEXT NOT NULL,
  totp_secret TEXT NOT NULL DEFAULT '', totp_on INTEGER NOT NULL DEFAULT 0, admin INTEGER NOT NULL DEFAULT 0,
  wa_id TEXT NOT NULL DEFAULT '', failed INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS workspaces (
  slug TEXT PRIMARY KEY, name TEXT NOT NULL, data_dir TEXT NOT NULL, brand_file TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS members (
  user_id INTEGER NOT NULL, slug TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY (user_id, slug));
CREATE TABLE IF NOT EXISTS hub_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class AccountError(ValueError):
    pass


# ---- one-time codes (TOTP) ----------------------------------------------------------------------------------------------------
def new_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def totp(secret, at=None, step=30, digits=6):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    counter = int((at if at is not None else time.time()) // step)
    mac = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    return str((struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % 10 ** digits).zfill(digits)


def totp_ok(secret, code, at=None):
    code = re.sub(r"\s", "", str(code or ""))
    now = at if at is not None else time.time()
    return bool(secret) and len(code) == 6 and any(hmac.compare_digest(totp(secret, now + k * 30), code) for k in (-1, 0, 1))


class Accounts:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = path, clock
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with self._conn() as c:
            c.execute("PRAGMA journal_mode=WAL")   # see Store: readers do not wait for the writer, writers queue
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA synchronous=NORMAL")
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ---- settings (WhatsApp keys, linking codes) ----
    def get(self, key, default=None):
        with self._conn() as c:
            r = c.execute("SELECT value FROM hub_settings WHERE key = ?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def set(self, key, value):
        with self._conn() as c:
            c.execute("INSERT INTO hub_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                      (key, json.dumps(value)))

    # ---- people ----
    def count(self):
        with self._conn() as c:
            return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    @staticmethod
    def _public(row):
        if row is None:
            return None
        return {"id": row["id"], "email": row["email"], "name": row["name"], "admin": bool(row["admin"]), "totp_on": bool(row["totp_on"]),
                "whatsapp": bool(row["wa_id"])}

    def user(self, user_id):
        with self._conn() as c:
            return self._public(c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def users(self):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM users ORDER BY id").fetchall()
            members = c.execute("SELECT * FROM members").fetchall()
        out = []
        for r in rows:
            u = self._public(r)
            u["roles"] = {m["slug"]: m["role"] for m in members if m["user_id"] == r["id"]}
            out.append(u)
        return out

    def create_user(self, email, password, name="", admin=False):
        email = str(email or "").strip().lower()
        if not EMAIL.match(email):
            raise AccountError("Use a real e-mail address.")
        if len(str(password or "")) < MIN_PASSWORD:
            raise AccountError(f"Use a password of at least {MIN_PASSWORD} characters.")
        try:
            with self._conn() as c:
                uid = c.execute("INSERT INTO users (email, name, password, admin, created_at) VALUES (?, ?, ?, ?, ?)",
                                (email, " ".join(str(name or "").split())[:60], generate_password_hash(password), int(admin), self.clock())).lastrowid
        except sqlite3.IntegrityError:
            raise AccountError("Someone already uses that e-mail.") from None
        if admin:
            for w in self.workspaces():
                self.set_role(uid, w["slug"], "owner")
        return uid

    def remove_user(self, user_id):
        with self._conn() as c:
            row = c.execute("SELECT admin FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None:
                return False
            if row["admin"] and c.execute("SELECT COUNT(*) FROM users WHERE admin = 1").fetchone()[0] <= 1:
                raise AccountError("The last admin cannot be removed.")
            c.execute("DELETE FROM members WHERE user_id = ?", (user_id,))
            c.execute("DELETE FROM users WHERE id = ?", (user_id,))
        return True

    def check_login(self, email, password, code=""):
        """The user id, or an AccountError that does not say which part was wrong. Five wrong tries lock the account for 10 minutes."""
        email = str(email or "").strip().lower()
        with self._conn() as c:
            row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row is None:
            check_password_hash(generate_password_hash("x"), "y")   # same work either way, so timing does not tell
            raise AccountError("Wrong e-mail or password.")
        if row["locked_until"] > self.clock():
            raise AccountError("Too many tries: wait ten minutes and try again.")
        if not check_password_hash(row["password"], str(password or "")):
            self._failed(row["id"], row["failed"] + 1)
            raise AccountError("Wrong e-mail or password.")
        if row["totp_on"]:
            if not code:
                raise AccountError("CODE_NEEDED")
            if not totp_ok(row["totp_secret"], code, self.clock()):
                self._failed(row["id"], row["failed"] + 1)
                raise AccountError("That code is not right. Use the newest one from your authenticator app.")
        with self._conn() as c:
            c.execute("UPDATE users SET failed = 0, locked_until = 0 WHERE id = ?", (row["id"],))
        return row["id"]

    def _failed(self, user_id, n):
        with self._conn() as c:
            c.execute("UPDATE users SET failed = ?, locked_until = ? WHERE id = ?",
                      (0 if n >= 5 else n, self.clock() + 600 if n >= 5 else 0, user_id))

    def confirm_password(self, user_id, password):
        """Ask again before something that would hurt in the wrong hands. Wrong tries count towards the lock."""
        with self._conn() as c:
            row = c.execute("SELECT password, failed, locked_until FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise AccountError("Sign in first.")
        if row["locked_until"] > self.clock():
            raise AccountError("Too many tries: wait ten minutes and try again.")
        if not check_password_hash(row["password"], str(password or "")):
            self._failed(user_id, row["failed"] + 1)
            raise AccountError("Your current password is not right.")

    # ---- signed-in browsers ----
    def session_version(self, user_id):
        return (self.get("session_versions", {}) or {}).get(str(user_id), 0)

    def session_user(self, session):
        """The user id of this signed cookie, unless the password or the second step changed since it was made."""
        uid = session.get("uid")
        return uid if uid and session.get("v", 0) == self.session_version(uid) else None

    def end_sessions(self, user_id):
        versions = self.get("session_versions", {}) or {}
        versions[str(user_id)] = versions.get(str(user_id), 0) + 1
        self.set("session_versions", versions)

    def change_password(self, user_id, old, new):
        with self._conn() as c:
            row = c.execute("SELECT password FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None or not check_password_hash(row["password"], str(old or "")):
            raise AccountError("Your current password is not right.")
        if len(str(new or "")) < MIN_PASSWORD:
            raise AccountError(f"Use a password of at least {MIN_PASSWORD} characters.")
        with self._conn() as c:
            c.execute("UPDATE users SET password = ? WHERE id = ?", (generate_password_hash(new), user_id))
        self.end_sessions(user_id)

    # ---- the second step ----
    def start_totp(self, user_id):
        secret = new_totp_secret()
        with self._conn() as c:
            on = c.execute("SELECT totp_on FROM users WHERE id = ?", (user_id,)).fetchone()
            if on and on["totp_on"]:     # starting again would switch it off without a code
                raise AccountError("Two-step sign-in is already on: turn it off with a code first.")
            c.execute("UPDATE users SET totp_secret = ?, totp_on = 0 WHERE id = ?", (secret, user_id))
            email = c.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()["email"]
        return secret, f"otpauth://totp/Agent%20HQ:{email}?secret={secret}&issuer=Agent%20HQ"

    def confirm_totp(self, user_id, code):
        with self._conn() as c:
            row = c.execute("SELECT totp_secret FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None or not totp_ok(row["totp_secret"], code, self.clock()):
                raise AccountError("That code is not right. Type the 6 digits your app shows now.")
            c.execute("UPDATE users SET totp_on = 1 WHERE id = ?", (user_id,))
        self.end_sessions(user_id)

    def stop_totp(self, user_id, code):
        with self._conn() as c:
            row = c.execute("SELECT totp_secret, totp_on FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None or (row["totp_on"] and not totp_ok(row["totp_secret"], code, self.clock())):
                raise AccountError("That code is not right.")
            c.execute("UPDATE users SET totp_on = 0, totp_secret = '' WHERE id = ?", (user_id,))
        self.end_sessions(user_id)

    # ---- WhatsApp: a number is linked by sending the 6-digit code from it ----
    def pairing_code(self, user_id):
        code = f"{secrets.randbelow(10 ** 6):06d}"
        codes = {k: v for k, v in (self.get("wa_codes", {}) or {}).items() if v["at"] > self.clock() - 900}
        codes[code] = {"user": user_id, "at": self.clock()}
        self.set("wa_codes", codes)
        return code

    def pair_chat(self, code, chat_id):
        """The linked user id, None for a wrong or old code, False when there were too many wrong ones to even answer."""
        now = self.clock()
        fails = [f for f in (self.get("wa_link_fails", []) or []) if f[1] > now - 3600]
        if sum(f[0] == str(chat_id) for f in fails) >= LINK_TRIES:
            return False
        codes = self.get("wa_codes", {}) or {}
        entry = codes.pop(str(code).strip(), None)
        if not entry or entry["at"] < now - 900:
            fails.append([str(chat_id), now])
            self.set("wa_link_fails", fails[-200:])
            if sum(f[1] > now - 900 for f in fails) >= LINK_TRIES_ALL:     # many numbers guessing: drop every waiting code
                codes = {}
            self.set("wa_codes", codes)
            return None
        self.set("wa_codes", codes)
        with self._conn() as c:
            c.execute("UPDATE users SET wa_id = '' WHERE wa_id = ?", (str(chat_id),))
            c.execute("UPDATE users SET wa_id = ? WHERE id = ?", (str(chat_id), entry["user"]))
        return entry["user"]

    def unpair(self, user_id):
        with self._conn() as c:
            c.execute("UPDATE users SET wa_id = '' WHERE id = ?", (user_id,))

    def user_by_chat(self, chat_id):
        with self._conn() as c:
            row = c.execute("SELECT id FROM users WHERE wa_id = ? AND wa_id != ''", (str(chat_id),)).fetchone()
        return row["id"] if row else None

    def chats_for(self, slug, min_role="approver"):
        with self._conn() as c:
            rows = c.execute("SELECT u.wa_id, m.role FROM users u JOIN members m ON m.user_id = u.id "
                             "WHERE m.slug = ? AND u.wa_id != ''", (slug,)).fetchall()
        return [r["wa_id"] for r in rows if RANK.get(r["role"], -1) >= RANK[min_role]]

    # ---- workspaces and roles ----
    def workspaces(self):
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM workspaces ORDER BY created_at")]

    def workspace(self, slug):
        with self._conn() as c:
            r = c.execute("SELECT * FROM workspaces WHERE slug = ?", (slug,)).fetchone()
        return dict(r) if r else None

    def add_workspace(self, slug, name, data_dir, brand_file):
        if not SLUG.match(slug):
            raise AccountError("Use 2 to 31 lower-case letters, digits or dashes for the workspace's short name.")
        with self._conn() as c:
            if c.execute("SELECT 1 FROM workspaces WHERE slug = ?", (slug,)).fetchone():
                raise AccountError("There is already a workspace with that name.")
            c.execute("INSERT INTO workspaces (slug, name, data_dir, brand_file, created_at) VALUES (?, ?, ?, ?, ?)",
                      (slug, name[:60], data_dir, brand_file, self.clock()))
            admins = [r["id"] for r in c.execute("SELECT id FROM users WHERE admin = 1")]
        for uid in admins:
            self.set_role(uid, slug, "owner")

    def set_role(self, user_id, slug, role):
        if role not in ROLES and role != "none":
            raise AccountError("Pick a role: owner, editor, approver or viewer.")
        with self._conn() as c:
            if role == "none":
                c.execute("DELETE FROM members WHERE user_id = ? AND slug = ?", (user_id, slug))
            else:
                c.execute("INSERT INTO members (user_id, slug, role) VALUES (?, ?, ?) ON CONFLICT(user_id, slug) DO UPDATE SET role = excluded.role",
                          (user_id, slug, role))

    def role(self, user_id, slug):
        with self._conn() as c:
            r = c.execute("SELECT role FROM members WHERE user_id = ? AND slug = ?", (user_id, slug)).fetchone()
        return r["role"] if r else None

    def my_workspaces(self, user_id):
        with self._conn() as c:
            rows = c.execute("SELECT w.slug, w.name, m.role FROM workspaces w JOIN members m ON m.slug = w.slug WHERE m.user_id = ? "
                             "ORDER BY w.created_at", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def required_role(method, path):
    """What a request needs: looking is for viewers, deciding for approvers, making for editors, settings and keys for owners."""
    if method in ("GET", "HEAD") and path != "/api/audit":
        return "viewer"
    if re.match(r"^/api/posts/\d+/(approve|publish_at|reject|revise|caption|seo|posted|finish|thumbnail|recut|retry)$", path):
        return "approver"
    if path == "/api/audit":
        return "owner"                  # who did what is for the owner, as a file
    if path.startswith(("/api/ideas/", "/api/learning/")):
        return "approver"
    if path in ("/api/posts", "/api/videos", "/api/montages", "/api/team/meetings", "/api/music", "/api/autopilot/run", "/api/translate",
                "/api/prompts", "/api/picture", "/api/characters", "/api/hooks", "/api/replies",
                "/api/trends/check", "/api/trends/notes",
                "/api/tick", "/api/chief/check") or re.match(r"^/api/posts/\d+/(remove|translate)$|^/api/(characters|trends/notes)/[0-9a-f]+/remove$", path):
        return "editor"
    return "owner"
