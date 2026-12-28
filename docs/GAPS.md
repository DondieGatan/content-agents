# Gaps in Agent HQ: what was found, what is closed, what still needs a person

Written from the project's own history (what actually went wrong or was missing), not a generic checklist. "Closed" has a test in
`tests/`. "Needs you" means the fix is a decision, an account or a payment that the code cannot make for you.

## Closed
| Gap (what happened) | Fix | Test |
|---|---|---|
| Only the PC owner could approve or schedule, and only on WhatsApp inside its 24-hour window | The **prompt box** in the dashboard: everything WhatsApp can do, from any signed-in browser, with guardrails (below) | `test_webprompt.py` |
| Scheduling meant "today" or "tomorrow" only, and a card holds only three buttons | **Pick date & time** lists, written dates and weekdays, **Next best slot** | `test_whatsapp_brain.py` |
| Nobody made the next video: the channel ran dry unless someone asked each time | **Auto-schedule**: keeps parts made and booked, with a review window and a stop after two bad parts | `test_autoschedule.py` |
| Other people could only join if the admin made their password; no reset; the dashboard was this PC only | **Invite and reset links**, opt-in **remote access** (https only, admin screens stay home), per-address guess limits, a **setup checklist** | `test_invites.py` |
| A dropped connection after YouTube had the whole video recorded the post as failed (Part 13); "Try again" would have made a duplicate | The upload session is asked whether it completed before anything is called a failure | `test_platforms_chief.py` |
| A video whose platforms had all posted stayed labelled "scheduled" for days (Part 8), skewing "Coming up" and caps | A sweep each tick marks it posted | `test_finish.py` |
| No licence file, so others had no right to reuse the code | MIT for the code (`LICENSE`); stories and artwork stay all rights reserved (README) | n/a |
| Platform tokens were readable in a copy of the database | Tokens are sealed (`connections.key`); a copy of `agents.db` alone holds none | `test_sealed_connections.py` |
| WhatsApp's 24-hour window was only a guess, so a refused message could be lost | When Meta refuses (or reports a failed delivery) the window is marked closed and the card is held for "hi" | `test_window_self_correct.py` |
| Auto-schedule covered story series only; Autopilot's videos waited for a person every day | `autoschedule autopilot on` books Autopilot's own timer videos too (same review window and stop rules) | `test_autoschedule.py` |
| All backups sat on the same disk as the data | Daily **encrypted** copy to `BACKUP_DIR` (needs `BACKUP_PASSWORD`); the checklist and checkup flag it when missing | `test_autobackup.py` |
| Nobody knew Agent HQ had stopped (PC off, crash) until a post was missing | `/healthz` and a dead-man's-switch ping (`HEARTBEAT_URL`, e.g. healthchecks.io) that stops when anything is wrong | `test_uptime.py` |
| Posting times were guesses | **Best times**: ranks your hours by YouTube views, shows it on the Schedule screen, applies on request or weekly (only with enough data) | `test_timing.py` |
| Only mocks tested the services; a revoked sign-in or full disk showed up as a failed post | **Checkup** (WhatsApp `checkup`, `/api/checkup`) asks YouTube, TikTok, Buffer, WhatsApp, tunnel, ffmpeg, disk, backup, timer and alert for real, read-only | `test_checkup.py` |
| Comments went unanswered unless you pasted them | **Comment replies**: reads new YouTube comments daily, drafts a reply each; you send with `reply N` | `test_comments.py` |
| Nothing told you when a channel lost viewers | **Channel watch**, daily, with alerts | `test_channelwatch.py` |

## Needs you (the code cannot decide these)
| Gap | Why | What to do |
|---|---|---|
| **Reconnect YouTube and TikTok** | Their tokens were printed once by mistake in a working session | Platforms, Disconnect then Connect, signing in yourself. |
| **Set `BACKUP_DIR`, `BACKUP_PASSWORD`, `HEARTBEAT_URL`** | The code can do off-computer backups and the "stopped" alert, but a drive, a password and a free healthchecks.io check are yours to choose | Put them in `.env` yourself, restart Agent HQ, then write `checkup`. |
| **WhatsApp stops delivering after 24 hours of silence** | Meta only lets a business message freely for 24 h after the person last wrote; outside that needs a Meta-approved template (and is paid per message) | Write to the bot once a day, or use the dashboard prompt box (no window). A template needs a Meta Business setup. |
| **TikTok posts stay private until TikTok audits the app** | TikTok's rule for new apps | Apply for the audit; until then Buffer publishes. |
| **YouTube allows about 6 uploads a day per Google project** | 1,600 units each of 10,000 | Fine at 2 a day. Request a quota extension for more brands. |
| **TikTok per-video views cannot be read** | No API for it without the audit | Timing analysis uses YouTube only. |
| **One Windows PC, SQLite** | If the PC sleeps nothing posts; SQLite suits a few brands | `autostart.py install` keeps it running; PostgreSQL and a Linux build are the way to many brands. |
| **No public sign-up or billing** | Strangers cannot make a brand; no payments | Needs abuse controls, per-user quotas and a hosting plan first. Not started on purpose. |
| **The Meta "daily review" message template** | Outside the 24-hour window only a Meta-approved template can be sent (paid per message) | Create it in Meta WhatsApp Manager; then Agent HQ can be taught to send it. |

## Known weaker spots (honest)
- Posting times (09:00 and 12:15) come from 14 videos of YouTube data: a small sample. Review after two weeks.
- Two posts a day on one long series may lower views per video; Channel watch will say so.
- Auto-schedule continues story series only (it needs Claude Code to write the parts); Montage videos still wait for a person.
- Real Meta, YouTube and TikTok calls are tested against fakes, never against the real services.
- The prompt box understands what the WhatsApp command engine understands; for anything else the admin on the host PC can pass it on to Claude, who reads the code and asks before changing anything.

## The prompt box's guardrails (`app/webprompt.py`)
1. Signed in, with the person's **own role** per brand (a viewer cannot approve however they phrase it).
2. **Nothing goes public on a typed sentence**: approve, upload, book a time, split and retry first show "Do this?" with Yes / No; Yes expires after 5 minutes and works once.
3. **Admin-only and long work stays on the host PC**: asking Claude to change Agent HQ, writing story parts and Auto-schedule are refused through the public address, even for the admin.
4. **Limits**: 30 prompts per person per 10 minutes, 1,000 characters each, 6 video/idea/meeting requests a day.
5. **No secrets**: text that looks like a key, token or password is refused and never saved or echoed.
6. **Audit**: every acting prompt is logged with the person's e-mail and the action.
7. The AI only **chooses from a fixed list** of actions; it cannot start a story, Auto-schedule or a change by guessing.
8. **Off switch**: `WEB_PROMPT=off` in `.env`.
