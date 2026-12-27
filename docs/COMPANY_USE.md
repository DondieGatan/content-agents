# Using Agent HQ for a company or several clients

Short answer: **yes for a small team or an agency with a handful of brands, with the limits below. Not yet as a self-service product for strangers.**

## What a company already gets
- One workspace per brand (`/w/<slug>/`), each with its own database, posts, music, lessons, schedule and platform sign-ins.
- People with roles per workspace: viewer, approver, editor, owner. Passwords are salted hashes, two-step sign-in (TOTP), five wrong tries lock the account.
- Approval on WhatsApp for linked approvers. Nothing is posted without a person's OK (enforced and tested).
- **Audit trail**: every approve, reject, edit and removal is kept with the person's e-mail. Owners export it: `GET /api/audit?format=csv`.
- Platform sign-ins are **sealed in the database** (`connections.key` next to `agents.db`; the sealed backup carries the key). A copy of `agents.db` alone holds no usable token.
- A daily backup of every database, an encrypted full backup on request, a manager agent (Chief) and a pre-flight check (Lookout).
- **Channel watch**: daily subscriber/follower/view numbers per channel, with an alert when a channel loses ground.

## Limits to know before selling or sharing it
| Limit | Why it matters | What to do |
|---|---|---|
| Runs on one Windows PC | If it is off or asleep, nothing posts. One GPU renders stories slowly. | Keep a spare always-on PC; `autostart.py install` restarts it. A cloud host needs a Linux build of the Blender/Kokoro parts, which is not done. |
| One Google project for every workspace | YouTube's default quota is about 10,000 units a day and an upload costs about 1,600: roughly 6 uploads a day across **all** brands. | Request a quota extension in Google Cloud (free), or one Google project per client. |
| TikTok posts stay private until TikTok audits the app | A client cannot post publicly from their own app until it passes review. | Go through TikTok's app review; until then Buffer (free tier) publishes. |
| SQLite, one process | Comfortable for a few brands and a few people; not for hundreds of tenants. | Move to PostgreSQL before offering it to many companies. |
| No billing or public sign-up | Strangers cannot create their own brand; the admin makes each workspace. | People join by an **invite link** the admin makes (Account, People), choose their own password, and can use a **reset link** if they forget it. A **setup checklist** (Account, or *setup* on WhatsApp) shows a new brand what is left. |
| Remote access is opt-in | Other people can open the dashboard from their own devices only after `REMOTE_ACCESS=1` and an https `APP_URL` (the same ngrok address). The admin's screens stay on the host PC. | Keep your PC and the tunnel up; consider Tailscale or a proper host for a real team. |
| Licence | The code is MIT-licensed (`LICENSE`); the stories, characters and artwork are not. | Chosen 2026-12-27. Changing it later applies only to new versions. |

## Privacy and legal (templates: have a lawyer check them for your country)
- Say in your terms what you store: posts, videos, captions, platform sign-ins (sealed), people's e-mails and audit entries.
- Each client's data is in its own workspace folder (`data/workspaces/<slug>/`); deleting that folder and its row removes it. Export = the sealed backup.
- AI content: TikTok and YouTube ask creators to label realistic AI-generated or altered content. Stories made here are animated, but a company with realistic AI voices or footage must switch the platform's label on when it posts.
- Music: only built-in tones or tracks the owner uploads and has the right to use.
- Third-party parts keep their own licences (Blender, ffmpeg, Kokoro voices, faster-whisper, three.js); check them if you redistribute.

## Before each new client
1. Create their workspace and brand (voice, hashtags, banned phrases, time zone, slots, daily cap).
2. Create their people and roles (at least one approver and one owner); turn on two-step for owners.
3. Connect their YouTube and TikTok/Buffer inside their workspace (the client signs in themselves).
4. Run a dry-run post (`POSTER=dry-run`, `VIDEO_POSTING=dry-run`) and read the preview before going live.
