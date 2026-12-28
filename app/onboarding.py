"""Setup checklist: what a new brand still needs before Agent HQ works for it, in plain words.

Only reads. The dashboard (GET /api/onboarding) and WhatsApp (*setup*) show the same list."""
from . import trace

DEFAULT_VOICE = "Friendly, clear and short."      # the starting voice of a new brand (web/hub_common.TEMPLATE_BRAND)

PLATFORM_NAMES = {"youtube": "YouTube", "tiktok": "TikTok"}


def steps(hq, accounts, slug):
    """[{id, title, done, hint}] for one brand, in the order a new owner should do them."""
    store, brand, pipeline = hq["store"], hq["brand"], hq["pipeline"]
    posts = store.list_posts(500)
    videos = [p for p in posts if p["kind"] == "video"]
    connected = [PLATFORM_NAMES[p] for p in PLATFORM_NAMES if store.get_connection(p)]
    try:
        if hq["buffer"].connected():
            connected.append("Buffer")
    except Exception:
        trace.note("setup checklist: Buffer")
    members = [u for u in accounts.users() if u["roles"].get(slug) or u["admin"]] if accounts else []
    approvers = accounts.chats_for(slug, "approver") if accounts else []
    return [
        {"id": "brand", "title": "Describe your brand", "done": bool(brand.get("hashtags")) and brand.get("voice") != DEFAULT_VOICE,
         "hint": "Open Brand settings: write how you sound, your hashtags and words that must never be used."},
        {"id": "platform", "title": "Connect a platform", "done": bool(connected),
         "hint": "Platforms: press Connect YouTube or Connect TikTok and sign in yourself (Buffer works for TikTok and Facebook)."
                 + (f" Connected: {', '.join(connected)}." if connected else "")},
        {"id": "whatsapp", "title": "Link WhatsApp to approve from your phone", "done": bool(approvers),
         "hint": "Account: Link WhatsApp shows a code to send to the Agent HQ number. Optional but handy."},
        {"id": "team", "title": "Invite a teammate", "done": len(members) > 1,
         "hint": "Account (admin): make an invite link and send it. They choose their own password. Optional."},
        {"id": "video", "title": "Make your first video", "done": bool(videos),
         "hint": "Make a video from photos or a clip, or press Make one now in Autopilot."},
        {"id": "approve", "title": "Approve your first video", "done": any(p["status"] in ("scheduled", "posted") for p in posts),
         "hint": "A video waits for your OK. Nothing is posted until a person approves it."},
        {"id": "backup", "title": "Keep a backup somewhere other than this computer",
         "done": bool(hq.get("backup")) and hq["backup"].protection()["encrypted"],
         "hint": "Set BACKUP_DIR (another drive or a synced folder) and BACKUP_PASSWORD (10+ characters, kept somewhere else too) in .env on the "
                 "host PC, then restart. Each day an encrypted full backup goes there, so a dead disk loses nothing."},
        {"id": "alert", "title": "Get alerted if Agent HQ stops",
         "done": bool(hq.get("uptime") and hq["uptime"].status()["recent"]),
         "hint": "Make a free check at healthchecks.io (a 5-minute period), put its https ping address in .env as HEARTBEAT_URL on the host PC, "
                 "and restart. If this PC sleeps or Agent HQ stops, it e-mails you. Agent HQ cannot tell you itself."},
        {"id": "time", "title": "Check your posting times", "done": bool(store.get_setting("time_zone")) or bool(brand.get("time_zone")),
         "hint": f"Posting times follow {pipeline.zone_name()}. Change the time zone under Schedule if that is wrong."},
    ]


def summary(hq, accounts, slug):
    rows = steps(hq, accounts, slug)
    return {"steps": rows, "done": sum(1 for r in rows if r["done"]), "total": len(rows)}


def text(hq, accounts, slug, name=""):
    s = summary(hq, accounts, slug)
    lines = [f"🧭 Setup{(' of ' + name) if name else ''}: {s['done']} of {s['total']} done"]
    lines += [f"{'✅' if r['done'] else '⬜'} {r['title']}" + ("" if r["done"] else f"\n    {r['hint']}") for r in s["steps"]]
    return "\n".join(lines)
