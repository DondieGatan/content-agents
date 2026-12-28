"""Checkup: asks every real service you depend on, right now, whether it still works. Read-only: it posts nothing, changes nothing.

Everything else in Agent HQ is tested against stand-ins, so a revoked sign-in, a full disk or a dead tunnel is otherwise only found when a
post fails. One command (*checkup* on WhatsApp or in the Ask box, or /api/checkup) tries each for real, about 20 seconds in all:
YouTube (the sign-in works and the channel can be read), TikTok (the direct sign-in, if there is one), Buffer (the key is accepted),
WhatsApp (the token and number are accepted), the public tunnel, the video tools (ffmpeg), disk space, the daily backup, the timer
that posts by itself, and the "Agent HQ stopped" alert. Each line says what is wrong and what to do. No secret is ever shown."""
import os
import shutil

import requests

from . import media, trace

MIN_FREE = 2 * 1024 ** 3          # under 2 GB free, videos can no longer be made


def row(name, ok, detail, fix=""):
    """ok: True works, False needs you, None not used here."""
    return {"name": name, "ok": ok, "detail": str(detail)[:200], "fix": fix}


class Checkup:
    def __init__(self, store, youtube, tiktok, buffer, data_dir, clock, backup=None, heartbeat=None, uptime=None, http=requests):
        self.store, self.youtube, self.tiktok, self.buffer, self.data_dir = store, youtube, tiktok, buffer, data_dir
        self.clock, self.backup, self.heartbeat, self.uptime, self.http = clock, backup, heartbeat, uptime, http
        self.extra = []          # more checks the hub adds: callables returning a row (WhatsApp, the tunnel)

    def run(self) -> list:
        checks = [self._youtube, self._tiktok, self._buffer, *self.extra, self._tools, self._disk, self._backup, self._timer, self._alert]
        out = []
        for check in checks:
            try:
                out.append(check())
            except Exception as exc:        # a check that breaks is itself a finding, never a crash
                trace.note("checkup " + getattr(check, "__name__", "check"))
                out.append(row(getattr(check, "__name__", "check").strip("_").title(), False, f"the check itself failed: {type(exc).__name__}"))
        return out

    # ---- the services ----
    def _youtube(self):
        if not self.store.get_connection("youtube"):
            return row("YouTube", None, "not connected", "Platforms, Connect YouTube, sign in as the channel's own account.")
        if not getattr(self.youtube, "configured", False):
            return row("YouTube", False, "connected, but the Google keys are missing from .env", "Add YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET.")
        try:
            token = self.youtube._token()
            r = self.http.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                              headers={"Authorization": f"Bearer {token}"}, timeout=15)
        except Exception as exc:
            reason = str(exc)
            return row("YouTube", False, "Google refused the sign-in" if "expired" in reason.lower() or "revoked" in reason.lower() or "invalid_grant" in reason
                       else "could not reach YouTube", "Platforms, Disconnect then Connect YouTube, signing in yourself.")
        items = (r.json() or {}).get("items") if r.status_code == 200 else None
        if r.status_code != 200 or not items:
            return row("YouTube", False, f"the channel could not be read (HTTP {r.status_code})", "Reconnect YouTube as the account that owns the channel.")
        return row("YouTube", True, f"signed in, channel \"{items[0]['snippet']['title']}\" readable")

    def _tiktok(self):
        direct = self.store.get_connection("tiktok")
        via_buffer = self.buffer.has("tiktok") if self.buffer else False
        if not direct and not via_buffer:
            return row("TikTok", None, "not connected", "Platforms: connect Buffer (or TikTok).")
        if via_buffer:
            return row("TikTok", True, "posts go through Buffer" + (" (a direct sign-in is also saved)" if direct else ""))
        try:
            token = self.tiktok._token()
            r = self.http.get("https://open.tiktokapis.com/v2/user/info/", params={"fields": "display_name"},
                              headers={"Authorization": f"Bearer {token}"}, timeout=15)
            body = r.json() if r.status_code == 200 else {}
        except Exception:
            return row("TikTok", False, "the direct sign-in no longer works", "Platforms, Disconnect then Connect TikTok.")
        if (body.get("error") or {}).get("code", "ok") != "ok":
            return row("TikTok", False, "TikTok refused the sign-in", "Platforms, Disconnect then Connect TikTok.")
        return row("TikTok", True, "the direct sign-in works")

    def _buffer(self):
        if not self.buffer or not self.buffer.status()["key_saved"]:
            return row("Buffer", None, "no key saved", "Optional: a Buffer key lets TikTok and Facebook go out without the TikTok app review.")
        try:
            self.buffer.refresh()
        except Exception as exc:
            return row("Buffer", False, "Buffer did not accept the key" if "refused" in str(exc).lower() else "could not reach Buffer",
                       "Make a new key in Buffer (Settings, API) and save it in the Buffer card.")
        st = self.buffer.status("tiktok")
        if st["problem"]:
            return row("Buffer", False, st["problem"], "Make a new key in Buffer (Settings, API) and save it in the Buffer card.")
        return row("Buffer", True, "the key is accepted" + (f", channel \"{st['account']}\"" if st["account"] else ""))

    # ---- this computer ----
    def _tools(self):
        try:
            ok = media.run(["-version"], timeout=20).returncode == 0
        except Exception:
            ok = False
        return row("Video tools (ffmpeg)", ok, "runs" if ok else "cannot run", "" if ok else "Reinstall ffmpeg: nothing can be edited without it.")

    def _disk(self):
        free = shutil.disk_usage(self.data_dir).free
        gb = free / 1024 ** 3
        return row("Disk space", free >= MIN_FREE, f"{gb:.1f} GB free", "" if free >= MIN_FREE else "Free some space: videos cannot be made under 2 GB.")

    def _backup(self):
        if not self.backup:
            return row("Backup", None, "off")
        p, s = self.backup.protection(), self.backup.state()
        if s.get("error"):
            return row("Backup", False, "the last backup failed", "Look at the Activity screen for why; it tries again every hour.")
        if not s.get("at"):
            return row("Backup", None, "has not run yet")
        if not p["encrypted"]:
            return row("Backup", False, "backups exist but only on this computer's disk",
                       "Set BACKUP_DIR (another drive) and BACKUP_PASSWORD in .env: a dead disk would lose everything.")
        return row("Backup", True, "daily, encrypted, also in the second folder")

    def _timer(self):
        problems = self.heartbeat.problems() if self.heartbeat else []
        return row("Background timer", not problems, "running" if not problems else problems[0],
                   "" if not problems else "Restart Agent HQ; if it keeps happening write *fix: ...* on WhatsApp.")

    def _alert(self):
        if not self.uptime or not self.uptime.configured():
            return row("\"Agent HQ stopped\" alert", None, "not set up", "Set HEARTBEAT_URL (a free healthchecks.io check) in .env.")
        s = self.uptime.status()
        return row("\"Agent HQ stopped\" alert", bool(s["recent"]), "the service is being told every 5 minutes" if s["recent"]
                   else (s["error"] or "no visit has gone out yet"), "" if s["recent"] else "Check the HEARTBEAT_URL address in .env.")


def text(rows) -> str:
    bad = [r for r in rows if r["ok"] is False]
    lines = [f"🔎 Checkup: {len(rows) - len(bad)} fine or unused, {len(bad)} need you." if bad else "🔎 Checkup: everything that is set up works."]
    for r in rows:
        mark = "✅" if r["ok"] else "➖" if r["ok"] is None else "⚠️"
        lines.append(f"{mark} {r['name']}: {r['detail']}" + (f"\n    → {r['fix']}" if r["ok"] is False and r["fix"] else ""))
    return "\n".join(lines)
