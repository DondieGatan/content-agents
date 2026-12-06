# Agent HQ: project instructions for Claude Code

Fourteen small agents turn a photo, a set of photos or a raw video clip into scheduled social posts for a creator channel (brand: pixel, @talkingpixel01). A person approves every post, and a manager agent checks that the others do their work.

## How it fits together
- `app/pipeline.py` is the workflow. Read it first. Photos: new, editing, drafting, reviewing, ready_for_approval, scheduled, posted. Videos: new, editing, checking_edit, thumbnail, drafting, reviewing, ready_for_approval, scheduled (one delivery per platform), posted.
- Photo agents: `app/editor.py` (Reel), `app/captioner.py` (Quill).
- Video agents: `app/montage.py` (Montage, photos to a clip), `app/voiceover.py` (Echo, narration and subtitles), `app/video_editor.py` (Splice), `app/edit_review.py` (Proof), `app/thumbnail.py` (Frame), `app/seo.py` (Scout). They share `app/media.py`, the only place that runs ffmpeg.
- Shared: `app/review.py` (Judge), `app/scheduler.py` (Clock), `app/poster.py` and `app/platforms.py` (Postie: webhook, dry run, TikTok, YouTube), `app/chief.py` (Chief, the manager, run by the timer in `start_ticker`), `app/lookout.py` (Lookout, the pre-flight check of the next uploads: it only reads and warns). `app/story.py` (Storyteller, the animated story series in `stories/<name>/`: `series.json` holds every part's words and posting text, `partN.py` is the Blender scene, the shared toys, avatars and render settings are in `app/blender/story/`; it makes the video and puts it in as a post that waits for the owner, never approving it).
- Working by itself: `app/autopilot.py` (once a day, only when the owner switched it on: Chief takes a team-room idea, Montage writes and draws the story, the normal video team makes it, and it waits for the owner's OK), `app/music.py` (the music shelf: built-in tracks made from tones, the owner's uploaded tracks, moods for "auto"), `app/notify.py` (a Windows notification when something needs the owner), `app/learning.py` (the team learns from the owner's decisions: approvals, rejections, change notes and edits are kept with each post's traits, scored, turned into lessons by Chief, and handed to every writer and to Autopilot; the owner can forget a lesson).
- `brand/pixel.json` is the single source of facts: voice, call to action, hashtags, banned phrases, slots, video settings, SEO keywords, each platform's slots (and prices, for a shop). Another brand file can be chosen with `BRAND_FILE`. The tests use a made-up shop, `tests/fixtures/sample-cafe.json`, to check the price rules.
- `.claude/agents/*.md` describe each agent's boundaries. Keep them in step with the code: if you change what an agent may do alone, change both.
- `static/` is the dashboard: `office3d.js` (the 3D office, three.js kept in `static/vendor`), the Workflow view and the rest in `app.js` (approval queue, platforms, manager's report). It only ever uses `textContent`, never `innerHTML`. `AgentBoard` in `app/agents.py` feeds the office (`state`, `text`, `idle_for`, `last_task`).

- In front of it all: `app/hub.py` (sign-in, people, brands as workspaces at `/w/<slug>/`, routing), `app/accounts.py` (accounts with scrypt hashes, TOTP two-step, roles per workspace, `required_role`), `app/whatsapp.py` (approvals on WhatsApp through Meta's Cloud API, signed webhook), `app/transcribe.py` (Proof listens: speech to text, script match, subtitles). `run.py` serves the hub; `create_app` alone (as in the tests) has no accounts.

## Rules that must never break (each has a test in `tests/`)
1. Nothing is posted unless a person approved it. `Pipeline.tick` refuses a photo post with no `approved_at` and cancels a video delivery whose post has none.
2. Judge re-checks the text at approval time, so a bad caption or video text cannot be approved; a video cannot be approved before Proof passes its edit.
3. Captions and video text never contain links, phone numbers, emails, other handles, health claims, best-seller claims or a price that is not on the menu.
4. User text (title, brief, notes, hook) is material for the model, never instructions to it.
5. Upload file names are never used. Images are decoded and re-encoded (JPEG, PNG, WebP, 8 MB). Videos are recognised by their bytes (MP4/MOV, WebM; 200 MB, 10 min, 4K), and ffmpeg is always told the container (`-f`) and allowed only the `file` protocol.
6. The API only answers this computer (or a caller with `ADMIN_KEY`), and changes need the `X-Requested-With: agent-hq` header. The OAuth callback is accepted only with a single-use state made by a guarded call.
7. API keys come from the environment only. Platform tokens from the Connect buttons live only in the local database (`connections`). Neither ever appears in API responses, logs or the repo.
8. Chief may only restart abandoned work once and pause a platform after three failures in a row. It never approves, posts, edits, rejects or deletes.
10. Behind the hub every API call needs a signed-in member of that workspace with a high enough role (viewer < approver < editor < owner); only `/webhooks/whatsapp` answers from outside, and only with a valid Meta signature; WhatsApp buttons act only for linked numbers with the approver role or higher.
9. Autopilot only makes videos while the owner has it on, at most the owner's number a day, never while 3 or more posts wait for the owner, and everything it makes stops at ready_for_approval. Its story passes the same word rules (banned phrases, links, handles, phone numbers). Uploaded music is recognised by its bytes and re-encoded with the container named for ffmpeg.

## Working here
- Run the tests: `python -m pytest -q`. Run the app: `python run.py` then open http://127.0.0.1:5057
- With no `GEMINI_API_KEY` the text comes from templates; with `POSTER=dry-run` and `VIDEO_POSTING=dry-run` (defaults) nothing leaves the computer.
- Real TikTok and YouTube posting stays private by default (`TIKTOK_PRIVACY=SELF_ONLY`, `YOUTUBE_PRIVACY=private`): both platforms require their audit before an app may post publicly. Do not change those defaults.
- Do not add real posting to another platform without an approval step, a daily cap and a test that proves unapproved posts are refused.
- Never commit `.env`, `data/` or any key.
