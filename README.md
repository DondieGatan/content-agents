# Agent HQ

Small agents that turn a photo, a set of photos or a raw video clip into scheduled social media posts, with **a person approving every post** and a
manager agent checking that the others do their work. The brand is the channel pixel (@talkingpixel01), in `brand/pixel.json`. It is a recreation of the "AI bots that edit, caption
and post for me" idea from a few Facebook reels, built the way those reels describe it: each bot is a Claude Code subagent with clear
boundaries, and a pixel-art office shows them working.

| Agent | Job | Where |
|---|---|---|
| **Reel** | Photo editor: crops the photo to 4:5 (feed) and 9:16 (story) and adds the handle | `app/editor.py` |
| **Splice** | Video editor: cuts out dead air (jump cuts), trims, keeps it under the length limit, reframes to 9:16 with a blurred background, evens out the sound (-14 LUFS), adds the handle and a hook line for the first 3 seconds | `app/video_editor.py` |
| **Montage** | Photos to video: turns 2 to 10 photos into a vertical video with slow zooms and pans, quick transitions, one line of big outlined text per slide and an optional beat made from plain tones (no music licence needed); the result goes to Splice like any clip | `app/montage.py` |
| **Echo** | Voiceover: reads the owner's narration (one paragraph per photo) and times subtitles to it; Montage then times every slide to its narration and keeps the beat quiet underneath. The owner picks the language (English US/UK, Spanish, French, Italian, Brazilian Portuguese), the voice and the tone (reading speed), and can press ▶ to hear each voice first. Uses the free local Kokoro voices in `data/models/kokoro`, or Gemini voices with `GEMINI_API_KEY` (about 10 a day on the free tier). **Translate my text** turns the narration and on-screen text into the picked language with Gemini, line by line, with an Undo | `app/voiceover.py`, `app/translator.py` |
| **Proof** | Edit checker: measures the finished video against each platform's rules (shape, length, sound, black opening, too many cuts) and sends it back to Splice with a fix, twice at most | `app/edit_review.py` |
| **Frame** | Thumbnails: scores a dozen moments of the video, picks the best, makes the YouTube thumbnail (1280x720 with the title) and the TikTok cover moment | `app/thumbnail.py` |
| **Quill** | Captions for photos: Gemini writes from the brand file, the brief and your notes (template if there is no key) | `app/captioner.py` |
| **Scout** | SEO captions for videos: YouTube title, description and tags, and the TikTok caption, with the brand's keywords where search reads them | `app/seo.py` |
| **Judge** | Reviewer: plain rules for prices, claims, links, contact details, handles and limits, on every caption and every video text field | `app/review.py` |
| **Clock** | Scheduler: next free slot (Manila time) and daily cap, separately for each platform | `app/scheduler.py` |
| **Postie** | Poster: photos to a dry-run folder or a signed webhook; videos to TikTok and YouTube (dry run, webhook, or the official APIs) | `app/poster.py`, `app/platforms.py` |
| **Lookout** | Pre-flight check: every ten minutes (and right after an approval) it looks at what is due in the next 12 hours: video file there, platform connected and not paused, YouTube and Buffer still accepting their keys (asked, nothing sent), laptop plugged in, disk space, and a video with a set time that still waits for your OK. Each problem is told once, on the dashboard, in a Windows notification and on WhatsApp | `app/lookout.py` |
| **Chief** | Manager: every half minute checks for abandoned, slow or late work, failing platforms and posts waiting for you, keeps a scorecard, restarts abandoned work once and pauses a platform that keeps failing. Also chairs the team meeting (below) | `app/chief.py`, `app/teamroom.py` |

```
photo -> Reel -> Quill -> Judge --(fails: back to Quill, twice at most, then it waits for you)
                            \-> ready for approval --(you approve)--> Clock --> scheduled --> Postie --> posted

photos -> Montage --> (a clip, as below)
video -> Splice -> Proof --(a fixable problem: back to Splice, twice at most)--> Frame -> Scout -> Judge
                                                  \-> ready for approval --(you approve)--> Clock (a slot per platform)
                                                        --> Postie: TikTok and YouTube, each at its own time --> posted

Chief watches all of it.
```

## The office

The dashboard opens on a **3D office** (`static/office3d.js`, with three.js kept in `static/vendor`): a desk for each agent, a lounge with a TV,
a café bar, a court and a game corner. Idle agents hang out together; an agent with a task walks to its own desk, sits down and its
monitor lights up, then rejoins the others. Click an agent (or its name in the list) for its card: what it does alone, what it asks
first, its last 24 hours, and a "Say hi" button. The **Workflow** tab shows the same agents as connected cards in the order work flows;
working agents glow and their links animate. If the browser cannot draw 3D, the Workflow tab is shown instead.

## The team room

The agents meet to decide what to make next, and you can watch them talk. Press **Start a meeting** (optionally with a topic), or
switch on the **morning meeting** so Chief calls one every day after 8:00 AM in your time zone. Type **your own idea** in the box
and the meeting is about it: each agent says what works, what it would change and what could go wrong, and Chief brings your idea
back first, improved by the team.

- Each turn is its own AI call, and each agent sees only the facts of its own job plus what was said before it. Scout knows the
  search keywords and the running series, Montage what kinds of posts were made, Echo the voices and languages, Clock the free
  slots, and Judge the brand's rules.
- Chief opens the meeting. Scout, Montage and Echo pitch from their side; Frame and Clock are asked to bring a *different* option
  so it is a real discussion. Judge checks every pitch against the rules, and the agent the others named most answers them.
- Chief closes with two to four ranked ideas. Each idea says who pitched it, who backed it, why now, the first steps, and for a story
  a short outline. **Use this idea** fills in the New post form (title, brief, and the outline as the voiceover lines); **Not now**
  sets it aside.
- The agents only talk and suggest: a meeting never creates, edits or posts anything. Ideas that contain a link or a banned phrase
  are dropped, and a language version of the same video is folded into the original idea.
- With `GEMINI_API_KEY` set, the agents think with Gemini; the free tier allows a few calls a minute, so a busy turn waits and
  retries. Without a key the same meeting runs on rules over the same facts, so the room always works.
- **Backup captions on your computer:** when Gemini gives nothing (no key, busy, or the free allowance is used up), captions,
  titles and hashtags are written by `qwen3.5:4b` in [Ollama](https://ollama.com) (`ollama pull qwen3.5:4b`). It is free but
  slow (a minute or more per post), waits while Blender renders, and falls back to the plain template if Ollama is not
  running or the rules reject its text. `LOCAL_MODEL=off` in `.env` turns it off.

## Trends

At the top of the Team room, **Trends** holds what the team reads before it suggests:

- **YouTube this week:** once a day (and with *Check now*), the most viewed short videos of the last 7 days for the brand's story
  keywords, through the connected channel's official search, reading only. Set `seo.trend_searches` in the brand file to choose
  the searches.
- **What you saw on TikTok:** TikTok gives apps no trends list and does not allow collecting it by program, so you paste a link,
  hashtags or a note. A TikTok video link's title is read through TikTok's public oEmbed address. Notes older than 14 days are
  left out.

*Suggest ideas from these* starts a meeting about them; **Morning meeting** does it every day, and Autopilot takes the newest
idea. The team takes themes only: the words are treated as quotes from strangers, and an idea that just renames one of those
videos is dropped. Meetings without Gemini follow fixed rules and do not use the trends.

## Picture prompts on the Create screen

Under **Photos to video**, write one voiceover line per picture, then open **Need pictures?** and choose two tools:

- **Who writes the prompts:** your own lines as they are, Gemini (your key), the small model in Ollama (free, slow), or any chat
  app you paste into (ChatGPT, Claude, Gemini, Grok, Copilot) and whose numbered answer you paste back.
- **What draws the pictures:** Agent HQ itself on Cloudflare's free daily allowance (needs the Cloudflare keys; the pictures go
  straight into your photos, and picture 1 is the reference for the rest), or an app such as the Gemini app or ChatGPT, where you
  copy each prompt, save the picture and add it yourself.

Drawing here never falls back to a service that can charge. Check every picture before you send the video to the agents.

## Helpers for a series

- **Saved characters** (inside *Need pictures?*): save a name, a description and, if you like, a picture; up to 30. Ticking one
  adds it to your characters, and its picture guides what Agent HQ draws.
- **Three opening lines:** *Suggest 3 opening lines* offers a question, a shock and a promise for line 1. The **Learning** screen
  compares the average YouTube views and likes of each kind once the videos are out (not watch time).
- **Make part 2** (on a photos-to-video card): fills in Create with the next part number, the same voice, music, captions and
  characters, and shows how the last part ended. You write the new lines and add the pictures.
- **Make it in this language** (same card): Gemini translates the words and the video is made again with the same pictures, then
  waits for your OK. It needs `GEMINI_API_KEY`, and the photos must not have been deleted yet.
- **Reply to comments** (Review): paste up to 10 comments, or read the newest from a connected YouTube channel, and get drafts to
  check and copy. Agent HQ never posts a reply.

## Story series (Storyteller)

Animated stories with blocky avatars live in `stories/<series>/`: `series.json` (the words of every shot, the title, the posting text),
one Blender scene per part (`part1.py`, `part2.py`, ...) and the cast and places in `world.py`. The shared toys, avatars and render
settings are in `app/blender/story/`. Echo reads the words, Blender draws each shot to the length of its sentence, Montage joins them,
and the video goes into Agent HQ as a post that waits for your OK:

```
python -m app.story best_friend 3 check            # is the series file consistent with the scene file?
python -m app.story best_friend 3 voice            # how long each shot will be
python -m app.story best_friend 3 stills [shot]    # four pictures of a shot to look at (about a minute)
python -m app.story best_friend 3 video [shot]     # draw what is missing (about 2 minutes a shot), then join; named shots are drawn again
python -m app.story best_friend 3 submit           # add it to Agent HQ, waiting for approval
```

It never approves, schedules or posts. The work files go in `data/stories/` (not in git; the series itself is).

## Buffer key

A Buffer API key lasts at most a year. Lookout warns once the saved key is 330 days old (counted from the day it was saved here), so TikTok
uploads never stop without notice. Make a new key in Buffer (Settings, API) and save it again under Platforms.

## Backup

Every day Agent HQ also copies its databases by itself into `data/auto_backups/<date>/` (the newest 7 days are kept). That protects against
a broken file or a bad update, not a dead disk: put a folder on another drive in `.env` (`BACKUP_DIR=E:\hq-backups`) and the same copy goes there too.

On **Account**, the admin types their sign-in password and a new backup password (10 characters or more) and downloads one
encrypted file: accounts, posts, connections, keys (including `.env`), lessons, characters and your music. Videos, pictures and
voice models are not in it. Keep it off this computer; without its password it cannot be opened. To restore into a new, empty
folder:

```powershell
python -m app.backup restore agent-hq-backup.hqbackup --to restored
```

## Your time zone and posts you upload yourself

- **Time zone:** pick it under *When posts go out* (UAE, Saudi Arabia, India, Philippines, and other zones without daylight saving).
  The posting times in the brand file are wall-clock times in that zone, and every date on the dashboard is shown in it. The
  channel brand (`brand/pixel.json`) starts on UAE time.
- **I posted it myself:** for a scheduled post you uploaded by hand in TikTok or YouTube. It stops the schedule (nothing is sent later),
  marks it posted and keeps the links you paste (only https links on tiktok.com or youtube.com are accepted).
- **Scheduled and Done** are two separate lists under *Review*. A video where nothing will happen on its own (a draft sitting in your
  TikTok inbox, say) is labelled *waiting for you* instead of *scheduled*.
- **Done without TikTok / YouTube:** when one platform has the video and you will not post it on the other, this moves it to Done. The
  missing platform shows *not posted*; nothing is recorded as posted that was not.
- Rejected posts leave both lists; a small link under *Done* shows them again.

## Editing ads and long clips (Splice)

- **Best moments:** for a clip much longer than the limit, Splice splits it into equal parts and keeps the liveliest few seconds of
  each (measured from how much the picture changes), always ending on the clip's last shot, so an 8-minute process video becomes
  a one-minute story from start to finish.
- **Look:** Natural, Bright (lifts a dim room) or Warm (bright and cosy).
- **Music:** the clip's own sound, or a bed made here (Chill, Beat, Phonk) under it; no licence needed.
- **On-screen text** and a **voiceover**, one line per part. Echo reads the voiceover with the voice and tone picked in the form;
  the music and the clip's sound dip only while a line is spoken. A changed script is always recorded again.
- All of it can be changed on the card ("Change the cut") and Splice makes a new cut.

## Publish at a time you choose

On a video that waits for your OK, set **Publish at** (a time in your zone) and then approve: it goes out at that moment, not
before. On WhatsApp write `approve 14 at 6am`, `approve it tomorrow at 7:30pm` or `schedule 14 at 18:00`. All of them approve
the video and book it: naming a time is your OK, and nothing else is asked. YouTube is given the video early and publishes it
itself; TikTok is sent from this computer at that time, so it must be on. If you approve after the time has passed, the video
goes out the usual way.

**YouTube now, TikTok later.** On WhatsApp write `14 youtube now, tiktok at 10pm`: a waiting video is approved, YouTube goes
up at once and TikTok waits for its time. For a video
YouTube already holds for later, `upload 14 to youtube` makes that same copy public at once (nothing is uploaded twice).

## Uploading, spacing and clean-up

- **Upload as soon as I approve** sends a video right away to each connected platform; **Space uploads at least N hours apart**
  queues one that is closer than N hours to another upload on that platform (a video booked for tomorrow does not delay today's).
- **Let YouTube publish later videos itself** (on by default, needs `VIDEO_POSTING=live` and `YOUTUBE_PRIVACY=public`): a video
  due in 15 minutes or more is uploaded right away as private with its publish time, and YouTube makes it public then, so the
  computer may be off. Agent HQ checks afterwards before it marks it posted. Rejecting it takes the publish time off (the video
  stays on the channel as private). To publish a booked video early write `upload 14 to youtube`; to move it, use YouTube Studio. Pausing YouTube or turning the switch
  off does not touch videos already booked. TikTok has no such booking: it still goes to the TikTok inbox when the computer is on.
- Until TikTok reviews the app it only lets it post straight to private accounts, so for a public account Agent HQ sends the video
  to the owner's **TikTok inbox** instead ("Upload to TikTok"): open TikTok, tap the notification, paste the caption, Post.
  The inbox cannot carry a caption; for TikTok to publish with the caption and hashtags, connect **Buffer** (below).
  Until Google reviews the app, YouTube keeps its uploads private.
- When a video is posted everywhere it is marked **done** and its big files are deleted (the thumbnail and the links stay); done
  and rejected posts move under small links, and **Remove** deletes one from Agent HQ (nothing on TikTok or YouTube changes).

## Run it

```bash
pip install -r requirements.txt   # includes imageio-ffmpeg, which brings its own ffmpeg (or set FFMPEG_PATH)
python run.py                     # http://127.0.0.1:5057
python -m pytest -q                  # all 457 tests, about 27 minutes; the video ones run the real ffmpeg on small generated clips
python -m pytest -q -m "not slow"   # the quick loop: 417 tests, about 6 minutes (the 40 slow ones are listed in tests/slow_tests.py)
python autostart.py install       # Windows: start Agent HQ in the background at log-in (remove / status too)
```

Scheduled posts only go out while Agent HQ is running, so `autostart.py` adds it to your own Windows start-up apps (no admin
rights; output in `data/agent_hq.log`) and to Task Scheduler, which starts it again within a minute if it ever stops. Only one
copy can run at a time. To stop it for good, run `python autostart.py remove` first. Nothing runs while the computer is off or
asleep.

**Autopilot** (top of the dashboard) lets the team work by itself: once a day it takes an idea from the Team room (or holds a
meeting to get one), Toon plans it and animates cartoon characters acting it out (or, with the *Drawn cards* style, Montage draws
one card per scene), Echo reads it with word-by-word captions, the music shelf picks a track for the mood, and the video team
checks it. It stops at your approval queue, makes at most the number a day you set, and pauses while 3 posts already wait for
you. A Windows notification (and WhatsApp) tells you when something needs you.

**Toon, the animator** (`app/toon.py`) makes the characters and the video in one go, on this computer, for free: no photo to
make first, no image or video service. Write a topic under *Animate anything* (or on WhatsApp: "make a video about …") and:

1. Gemini writes an animation plan: 1 to 3 invented characters (colour, skin, accessory such as a cap, bow, headband, crown,
   glasses, cape, hair, top hat or helmet), and 3 to 10 scenes, each with a place (park, city, room, space, forest, beach, night,
   arena, sky, studio, school, snow), what every character does (idle, walk, run, jump, wave, talk, point, cheer, punch, kick,
   fall, dance, think, sad, fly), their faces, an effect (impact, speed lines, sparkle, hearts, rain, snow, confetti), a camera
   move and the narrator's line. Without Gemini, a simple one-character story is planned from the topic, so a request never fails.
2. `toon.check_plan()` keeps only what Toon can draw and refuses lines with links, handles, e-mails, prices or banned phrases.
3. Echo records each line; Toon draws every frame (1080x1920, 30 fps, smooth OpenCV lines) for exactly as long as its line,
   with the speaker's mouth moving while the voice plays, impact bursts and camera shake where a punch or kick lands.
4. Montage joins the scenes with transitions, captions and music; Proof, Frame, Scout and Judge check it like any video, and it
   waits for your OK. A 20 to 40 second cartoon takes about a minute and a half on this laptop.

**3D characters (Blender, free).** Pick *3D* next to *Animate it*, choose *3D characters* as Autopilot's style, or write "make a 3D
video about …" on WhatsApp. Toon plans a talking-character video (a strawberry, apple, orange, lemon, banana, avocado, watermelon,
blueberry, peach, tomato, pineapple, a robot or a blob that talks to the camera), and `app/studio3d.py` has Blender build and render
every scene (`app/blender/scene3d.py`): glossy rounded characters with big shiny eyes that blink, eyebrows, cheeks, little arms
with round hands that wave, point and gesture, a mouth that opens with the loudness of the real recorded voice frame by frame, a
bright kitchen (or studio, garden, beach, space, bedroom) with soft lights and depth of field, sparkles or confetti, and push-in,
close-up, wide or orbit camera moves. Rendered at 720p and scaled to 1080x1920: about a second a frame on this laptop (a 25 second
video in roughly 10 minutes), so requests wait in line. Needs Blender (`winget install BlenderFoundation.Blender`); without it the
3D choice says so. Health videos may say simple nutrition facts ("rich in vitamin C"), never medical claims: a plan that says a
food cures, treats or prevents a disease, or helps you lose weight, is refused.

**3D dance memes (cats, music only).** Pick *3D dance meme* next to *Animate it*, as Autopilot's style, or write "make a cat dance meme
about …" on WhatsApp. Like the "POV: Dance activity in school" Shorts: no voice, cute 3D cats (different colours, with sunglasses,
bows, glasses or caps) dancing to a beat in a school dance hall, in groups that each dance in their own style (cool, neat, wild), a
"POV: …" header on every scene, a caption per group ("Cool kids:", "Me and the boys at the back:"), confetti for the wildest group, and a
teacher cat on a platform at the back reacting with a funny face. Gemini writes the groups and captions (the classic dance-class meme
is used without it); the cats and the music are your own originals, not anyone else's footage or sounds (add your own tracks to the
Music shelf for a funk beat).

**AI pictures.** Pick *AI pictures* next to *Animate it*, or as Autopilot's style: the story is planned (characters with a
detailed look, and a picture prompt per scene) and `app/pictures.py` has an image model draw a character sheet (everyone standing on an
empty background) and then one picture per scene with the sheet as the reference, so the characters stay the same while their
poses change. Agent HQ then animates each picture on this computer (a slow camera move, the
character breathing and bouncing with the loudness of the voice, a mouth that opens and closes with the words, sparkles or glow),
adds a title card, captions, voice and music, and the video waits for your OK like any other.

The pictures come from **Cloudflare Workers AI** (FLUX.2 klein 4B), which has a free daily allowance: on the *Account* page, under
*AI pictures*, the admin pastes the Account ID and a Workers AI API token, saves and presses *Test* (or sets
`CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in `.env`). When the allowance is used up, or the keys are wrong, Agent HQ
tells the story in 3D instead and never moves on to a paid service. Without Cloudflare keys it asks Gemini, whose image models are
not on Google's free tier (billing must be switched on for the project behind `GEMINI_API_KEY`).

Nothing you ask for is refused: while a video is being made, the next requests (from the Animate box, "Make one now" or WhatsApp)
wait in line and start one after another. Autopilot's own daily run has your limits: up to 20 a day, and *Pause at N waiting*
(0: never pause).

The **Music shelf** has nine built-in tracks made from plain tones (no licence needed) and takes your own MP3, WAV, OGG, FLAC or
M4A files with a mood; "Auto" picks a track whose mood fits the video, yours first.

TikTok only lets a reviewed app post publicly, and it does not review tools for posting to your own accounts. With
**Post TikTok from TikTok Studio** switched on (Scheduled tab), Agent HQ sends nothing to TikTok: each approved video keeps its
spaced time and waits until you schedule it in TikTok Studio on the web and press "I posted it myself". YouTube still posts by
itself.

No keys are needed: without `GEMINI_API_KEY` the text comes from templates, and both posters default to a dry run that writes to
`data/outbox/` and sends nothing. Copy `.env.example` to `.env` for the options; `run.py` reads it at start-up (a variable set in
the shell wins).

## Companies and agencies

See [docs/COMPANY_USE.md](docs/COMPANY_USE.md): what is ready for several brands and people, the limits, and what to do before each client.

## Sign-in, people and brands

`python run.py` starts the hub in front of the dashboard. The first visit asks you to make the **admin** account (owner of every
brand). On the **Account** screen you can:

* turn on **two-step sign-in** (a 6-digit code from an authenticator app; scan the QR code);
* change your password; five wrong tries lock an account for ten minutes;
* (admin) add **people** with a role per brand: *owner* (everything, including settings and platform keys), *editor* (make posts,
  run the team, Autopilot, music), *approver* (approve, reject, ask for changes) or *viewer*;
* (admin) create another **brand**: it gets its own Agent HQ at `/w/<name>/` with its own posts, voice, music, lessons, schedule and
  connections. The workspace menu in the sidebar switches between them.

TikTok and Google send every sign-in back to the first brand; the hub forwards it to the brand that started it, so one redirect
address in each developer portal is enough.

## Approve on WhatsApp

Meta's official WhatsApp Business Cloud API (no unofficial WhatsApp Web bots, which can get a number banned). Set it up once:

1. developers.facebook.com: create a Business app, add WhatsApp. Under API Setup add your own number as a recipient (Meta's free
   test number may message up to 5 numbers) and copy the *Phone number ID*.
2. Make a permanent access token (a system user with `whatsapp_business_messaging`) and copy the *App secret*.
3. Give the laptop a public address with a free tunnel (for example ngrok's free static domain) to port 5057.
4. In WhatsApp > Configuration set the webhook to `https://<tunnel>/webhooks/whatsapp`, the verify token shown on the Account
   screen, and subscribe to `messages`. Paste the token, phone number ID and app secret on the Account screen.
5. Publish the app (App settings > Basic needs a privacy policy and terms link), and subscribe your WhatsApp Business Account to
   it (`POST /<WABA id>/subscribed_apps`): without both, Meta delivers nothing. A test number must also be registered once with a
   6-digit PIN (`POST /<phone id>/register`).
6. Everyone presses *Link my WhatsApp* and sends `LINK 123456` to the business number.

Every finished video then arrives with **Approve / Reject / Change** buttons ("Change" asks what to change; your next message is the
note). A video bigger than WhatsApp's 16 MB gets a smaller 720p copy made just for the phone, so it always arrives as a video.
**Approve** only counts for the version you were sent: if the video or its text changed since, nothing is approved and the new
version is sent to you (a changed or re-cut video is sent again by itself).

Write anything else in your own words and Agent HQ does it (app/wa_brain.py reads clear commands by rules and asks Gemini about
the rest; every message gets an answer):

| You write | Agent HQ |
|---|---|
| `what's waiting` / `hi` | sends every video that needs your OK |
| `approve 14`, `approve it`, `reject` | decides (a vague "ok" or anything the AI guessed is confirmed with buttons first) |
| `approve 14 at 6am`, `schedule 14 at 18:00` | books it for that time (see *Publish at a time you choose*) |
| `14 youtube now, tiktok at 10pm` | YouTube at once, TikTok at that time |
| `upload 14`, `upload 14 to youtube` | sends it now; a video YouTube holds for later is made public |
| `change the title to …` | sends the note to the team, like the Change button |
| `make a video about …` | Montage writes it, Echo voices it, the editors cut it; it arrives here when ready (requests wait in line) |
| `ideas`, `make idea 2`, `hold a meeting about …` | lists ideas, makes one, or runs a team meeting and sends you the ideas |
| `schedule` / `results` | what goes out next / your best videos and their views |
| `autopilot off`, `autopilot 2 a day at 9am` | changes Autopilot (owners only) |
| `retry 14` / `health` / `help` | tries a failed post again / checks the tunnel, AI and errors / lists all of this |

Each person can only do what their role allows (viewer < approver < editor < owner). WhatsApp lets a business reply for 24 hours
after you last wrote, so write "hi" once a day: anything waiting is sent at once, and a card that failed to arrive is kept and sent
then too. Agent HQ checks ngrok every 5 minutes and starts it again if it stopped. Only the webhook is reachable from outside, and
every call is checked against the app secret.

## Suggestions on WhatsApp

Write `claude make the captions bigger` or `fix: the captions cover the faces` (the admin's linked number only), and Claude Code on
your computer looks at it:

1. It reads the code and answers on WhatsApp with what it found and what it would change. Nothing changes at this step.
2. Reply **yes** (or tap *Yes, do it*). It edits the files, Agent HQ runs the tests, and you get the result. If the tests fail, every
   file is put back. If Python files changed, Agent HQ restarts itself when no video is being made or posted.

What it cannot do: run commands (so no commit, push, posting or deleting), open `data/` or `.env`, or edit its own safety code
(`app/dev_desk.py`). Backups of each change are in `data/dev_backups/`. A message nobody understands gets a *Send to Claude* button.

It needs your computer on, and Claude Code signed in with your Claude subscription (it refuses to run on a pay-per-use API key).
Sign in once, in PowerShell:

```powershell
& (Get-ChildItem "$env:LOCALAPPDATA\Claude-Data\*\claude-code\*\*\claude.exe" | Sort-Object LastWriteTime | Select-Object -Last 1).FullName auth login --claudeai
```

(If you installed Claude Code yourself, `claude auth login --claudeai` does the same.)

## Stories from WhatsApp

Write `make the next part of the story` (or `story: Jay finds a second phone`, or `new story: a haunted school`; the admin's linked number
only) and Claude Code on your computer does the work of a story part, so you do not have to sit at the computer:

1. **Claude writes it.** It reads the story so far and writes the next part's words and its scene file. It may only edit files inside
   `stories/` (earlier parts and `world.py` are locked), and it cannot run commands.
2. **Agent HQ checks it** with the same steps you would run by hand (`python -m app.story ...`). If the check lists problems, Claude gets
   two tries to fix them; if it is still not ready, every file in `stories/` is put back and you are told why.
3. **Claude looks at a preview** of every shot and fixes what overlaps or is cut off.
4. **Agent HQ draws the video and submits it** (about 25 minutes of Blender). It then reaches you on WhatsApp like any video, with
   Approve / Reject / Change. Nothing is approved, scheduled or posted by this.

`story` shows where it is, `story retry` draws it again if the drawing failed (the script is kept), `story cancel` drops a request that has not
started. The new files are left uncommitted. It needs your computer on and Claude Code signed in with your Claude subscription (the same
one-time sign-in as *Suggestions on WhatsApp*, above). `STORY_MODEL` in `.env` picks the model (default: the same as `DEV_MODEL`, `sonnet`). `STORY_EFFORT` sets how hard it thinks (`low`, `medium`, `high`, `xhigh`, `max`; default `medium`; `off` leaves Claude Code's own default). Lower effort and a shorter reading list keep a part cheap on your Claude plan: Claude reads a short `story_so_far.md` that Agent HQ writes (one line per earlier part and the last part in full) instead of the whole `series.json`, and writes the new part's entry to `new_part.json`, which Agent HQ then adds to `series.json` itself.

## Security

What Agent HQ does by itself:

- Listens only on this computer. Through the tunnel, only WhatsApp's webhook is answered, and every call must carry Meta's signature.
- Answers only to its own names (`127.0.0.1`, `localhost`, the one in `APP_URL`, and `ALLOWED_HOSTS`).
- Pages cannot be framed and run only scripts served by Agent HQ (the libraries are kept in `static/vendor`).
- Passwords are stored as salted hashes; five wrong tries lock the account for ten minutes. Changing the password or the second
  step signs every other browser out.
- Wrong WhatsApp linking codes are limited, and each WhatsApp message is acted on once.
- A change asked for on WhatsApp cannot edit sign-in, the front door or the start-up files. It can still edit other code, which the
  test run then executes, so treat your WhatsApp as a key to this computer.

On Windows you can also keep other accounts on the computer out of `data/`:

```powershell
icacls data /inheritance:r /grant:r "$(whoami):(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F"
```

(`icacls data /reset /T` puts the normal permissions back.)

What only you can do:

- Turn on two-step sign-in (**Account**), and also on GitHub, Google, TikTok, Meta, Cloudflare, ngrok and Buffer.
- Lock the computer and turn on device encryption: `data/` holds the platform tokens and keys as they are.
- Keep the repository private, and never paste keys into chats or screenshots. If one gets out, make a new one.

## Proof listens, and the team learns from real results

* After every edit Proof turns the video's sound back into words (the open Whisper model on this computer, `faster-whisper`, free):
  it scores how much of the script the voice really says (a note under 70%) and makes timed subtitles that go up to YouTube with
  the video. Subtitles need YouTube's `force-ssl` permission: press Disconnect, then Connect YouTube once.
* Once a day the team reads each YouTube video's views, likes and comments. Two days after a video goes out it is judged against
  your usual views: a **hit** (1.5x or more) or a **flop** (half or less) teaches the Learning screen twice as much as an approval.

## Posting videos to TikTok, YouTube and Facebook

New here? [SETUP.md](SETUP.md) is the short step-by-step guide, and the **Get started** card on the Platforms screen shows what is left to connect.

`VIDEO_POSTING` chooses how: `dry-run` (default), `webhook` (your n8n/Make/Zapier flow, signed with `X-Signature`), or `live` (the official
APIs). For `live`, each account is connected once with the **Connect** button on the dashboard (OAuth); the tokens stay in the local
database and never appear in responses or logs.

- **YouTube** (Data API v3, resumable upload, then the custom thumbnail). In Google Cloud: enable *YouTube Data API v3*, create an OAuth
  client of type *Web application* with the redirect URI `APP_URL/connect/youtube/callback` (for example
  `http://127.0.0.1:5057/connect/youtube/callback`), add yourself as a test user, then set `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`.
  **Google keeps videos uploaded by an API project it has not audited private**, so `YOUTUBE_PRIVACY=private` is the default; publish them
  in YouTube Studio, or apply for the audit. Custom thumbnails need a verified channel; without one the video still posts.
- **TikTok** (Content Posting API, Direct Post, chunked file upload, the cover moment from Frame). In the TikTok developer portal: create
  an app, add *Login Kit* and *Content Posting API* (Direct Post), request the `user.info.basic` and `video.publish` scopes, register the
  redirect URI (TikTok requires https for web apps, so set `TIKTOK_REDIRECT_URI` to the https address the app is reachable at), then set
  `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET`. **TikTok lets an app it has not audited post only as `SELF_ONLY`** (visible to the
  account owner), which is the default here (`TIKTOK_PRIVACY`). Public posting needs TikTok's audit, whose rules also cover how the
  posting screen must look.

### TikTok and Facebook, through Buffer (free)

TikTok's own connection can only leave a draft without a caption (or post privately) until TikTok reviews the app. Buffer's TikTok
connection is reviewed, so with `VIDEO_POSTING=live` an approved video can go out public, with its caption and hashtags, by itself:

1. Make a free account at buffer.com, verify the email, and connect your TikTok as a channel.
2. In Buffer open Settings, API (publish.buffer.com/settings/api) and create a key with all its permissions.
3. In Agent HQ, under Platforms, TikTok, open the Buffer guide and paste the key. It stays in the local database.

**Facebook** goes the same way: connect your Facebook *Page* in Buffer and the same key carries it (Agent HQ has no Facebook app connection of its own, because Meta only lets a reviewed app post to a Page). Press *Check again* on the Facebook card if you connect the Page after saving the key. A video up to 90 seconds is posted as a Reel, a longer one as a normal video post. It uses the TikTok caption (written once, editable on its own) and has its own slots and daily cap (`platforms.facebook` in the brand file). Tick Facebook in *Post it to* when you make a video; it is off by default. On WhatsApp, *upload 14 to facebook* sends it now.

Agent HQ uploads the video file to Buffer and asks it to publish at once (or at the post's own time), then follows it until TikTok has
it, and says so on WhatsApp. Once Buffer has a video, rejecting it here cannot stop it. Buffer disconnected: TikTok goes back to the
TikTok app connection. "Post TikTok from TikTok Studio" takes priority over both. Your Buffer plan's own limits apply.

## How the code is organised

| Where | What it does |
|---|---|
| `run.py`, `app/hub.py`, `app/web/hub_*.py` | starts everything: sign-in, one Agent HQ per brand (workspace), WhatsApp, the tunnel |
| `app/__init__.py` (`create_app`) | reads the settings and joins the three parts below |
| `app/wiring.py` | builds one Agent HQ: the database, the agents, the platform clients |
| `app/web/*.py` | the routes by topic (`access` decides who may call; `pages`, `posts`, `team`, `settings`, `studio`, `platforms`) |
| `app/pipeline.py`, `app/flow/*.py` | the workflow of a post: the owner's decisions in `pipeline.py`; photos, videos, delivery (posting, booking, retries) and housekeeping in `flow/` |
| `app/heartbeat.py` | the timer behind everything that happens by itself; each job is timed and scored, failures are logged, `/api/health` shows it |
| `app/*.py` (one per agent) | Reel, Splice, Montage, Toon, Echo, Proof, Frame, Quill, Scout, Judge, Clock, Postie, Chief, Lookout, Storyteller |
| `app/store.py`, `app/accounts.py` | the two SQLite databases (write-ahead logging, so many writers never block each other) |
| `stories/`, `app/blender/` | the animated stories and the shared Blender code |

If something that happens by itself stops working, open `/api/health` (or ask Chief): a job that fails, hangs or a timer that stopped is named
there, and the traceback is in `data/agent_hq.log` (keys and tokens are blanked out of it).

## What is enforced (and tested)

- Nothing posts without a person's approval; Judge re-checks the text at approval time, and a video only reaches approval after Proof passes the edit.
- Captions and video text never carry links, phone numbers, emails, other handles, health or best-seller claims, or a price that is not on the menu.
- The title, brief and notes are given to the model as material, never as instructions, and whatever the model returns is reviewed anyway.
- Photos are decoded and re-encoded (JPEG, PNG, WebP, 8 MB). Videos are recognised by their bytes (MP4/MOV, WebM; 200 MB, 10 minutes,
  4K at most) and ffmpeg is told the container and allowed only local files, so a crafted file cannot make it open anything else. Uploaded
  file names are never used.
- The API answers only this computer (or a caller with `ADMIN_KEY`), and changes need an `X-Requested-With` header so another website cannot
  post to it. The OAuth callback is protected by a single-use state made by a guarded call (and PKCE for Google).
- Webhook URLs must be https; redirects are not followed; secrets and tokens never appear in responses.
- Chief only ever restarts abandoned work once and pauses a failing platform; it cannot approve, post, edit or delete.

## Use it with Claude Code

`CLAUDE.md` holds the project rules, `.claude/agents/*.md` describe each agent (what it does alone, what it must ask first, what it must never
do), and `.claude/skills/caption-style/SKILL.md` is the caption style guide. Open the folder in Claude Code and ask it to, for example, add a
new agent or change the brand file; a test checks that the agent files and the dashboard stay in step.

## What is not done

- **Real TikTok and YouTube posting has not been run.** The upload code follows the platforms' published APIs and is tested against fakes
  that record every call; it needs your own developer apps and accounts to run for real, and both platforms keep posts private until they
  audit the app.
- AI-generated footage (for example Google Veo): Montage animates the photos it is given, it does not invent scenes.
- Burned-in subtitles (speech to text) and licensed music (add a trending sound in the TikTok app when posting). Splice cuts, reframes, levels the sound and adds text, but does not transcribe or add audio.
- Instagram and Facebook posting straight to the Meta API (needs a Meta developer app and app review); use the webhook until then.
- The Gemini calls have been tested with a fake model but not run against a live key in this repo.
- Chief runs inside the app: if the whole app is stopped, nothing (Chief included) runs until it starts again.

## Upload on command

On WhatsApp write `upload`, `upload 14`, `upload it to tiktok` or `upload 14 to youtube`. The video is sent right away to the
platforms you name (all of its own when you name none), and a message says where it ended up. Naming one platform never sends
the others. With Buffer connected TikTok publishes it with the caption. Otherwise, until TikTok has reviewed your app, a TikTok
upload lands in your TikTok inbox: open the app and press Post.
(The "Post TikTok from TikTok Studio" switch under Schedule must be off.)

## Licence

The code is released under the [MIT licence](LICENSE): use, change and share it freely, keeping the copyright line. The story scripts, characters
and artwork under `stories/` and `brand/` are the author's own creative work and are **not** covered by it: all rights reserved. Third-party
tools it uses (Blender, ffmpeg, Kokoro voices, faster-whisper, three.js) keep their own licences.
