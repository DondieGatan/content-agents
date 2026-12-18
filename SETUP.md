# Setting up Agent HQ for yourself

Agent HQ makes short videos, asks you to approve each one, and posts it to TikTok, YouTube Shorts and Facebook for you. This guide is for
someone starting from nothing. The goal is the shortest path: one Buffer key covers TikTok and Facebook, and YouTube is one click.

**Nothing is ever posted until you approve it.** You can look around in the dashboard first; until step 3 it only writes what it *would*
post into `data/outbox/`.

## What you need

- A Windows computer that stays on (and awake) when posts are due. Agent HQ posts from your computer.
- Python 3 (it is developed and tested on 3.14).
- About 15 minutes.

## 1. Install and open it

```powershell
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5057. The first visit makes your admin account. To have it start by itself when you log in to Windows, run
`python autostart.py install`.

## 2. Turn on real posting

Copy `.env.example` to `.env` and set one line:

```
VIDEO_POSTING=live
```

Restart Agent HQ. The **Get started** card at the top of **Platforms** shows what is done and what is left, with a green "Done" on each step.

## 3. Connect where you want to post (pick any, you can add more later)

You choose the platforms per video, on the Create screen (the "Post it to" boxes), so connect only the ones you want.

### TikTok and Facebook: one Buffer key (the easy way, free)

TikTok and Meta only let apps they have reviewed post publicly. Buffer is reviewed, and its free plan is enough for this.

1. Make a free account at https://buffer.com and verify your email.
2. In Buffer, connect your **TikTok** account and/or your **Facebook Page** as channels. (Facebook posts go to a Page, not a personal profile.)
3. Open https://publish.buffer.com/settings/api and create a key with all permissions switched on.
4. In Agent HQ open **Platforms**, open the Buffer guide on the TikTok or Facebook card, and paste the key. One key serves both cards.

If you connect your Facebook Page in Buffer later, press **Check again** on the Facebook card.

Facebook videos up to 90 seconds are posted as Reels, longer ones as a normal video post. Facebook uses the same caption as TikTok unless you
edit it on the post.

### YouTube Shorts

1. In Google Cloud (https://console.cloud.google.com) make a project and enable **YouTube Data API v3**.
2. Under Google Auth Platform, fill in the app name, your email, a home page link and a privacy page link, then press **Publish app**.
   Leave it in "Testing" and the sign-in stops working every 7 days.
3. Create an OAuth client of type **Web application** with the redirect address `http://127.0.0.1:5057/connect/youtube/callback`.
4. Paste its Client ID and secret on the YouTube card (they stay on your computer), then press **Connect YouTube Shorts**. Google warns the
   app is unverified: press Advanced, then continue. That is normal for a personal tool.

### TikTok without Buffer (advanced)

TikTok's own developer connection needs your own TikTok developer app and an https address, and posts stay private until TikTok audits it.
Most people should use Buffer above. The steps are in the README, under "Posting videos to TikTok and YouTube".

## 4. Make something

Create screen: choose a video, a title, and the platforms to post to. Agent HQ writes the captions, checks them, and sends the video to the
**Review** screen. Press **Approve** to schedule it into the next free slot, or approve it for a time you choose. Each platform has its own
daily limit and posting times (Schedule screen).

## Optional extras

| Extra | What it gives you | How |
|---|---|---|
| Gemini key | Better captions, titles and voices | `GEMINI_API_KEY` in `.env` (free keys exist). Without it Agent HQ uses simple templates. |
| WhatsApp approvals | Approve or reject from your phone | Needs a Meta WhatsApp Business app. Account screen and the README section "Approve on WhatsApp". Skip it at first: the dashboard does everything. |
| Story desk | Writes and draws story parts from a WhatsApp message | Needs Claude Code signed in with your Claude plan. Settings `STORY_MODEL` and `STORY_EFFORT` control the cost. |
| Auto-start | Starts with Windows | `python autostart.py install` |
| Other people | More brands or teammates, each with their own connections | Account screen (admin): add people and brands. Each brand connects its own accounts. |

## If something goes wrong

| What you see | What to do |
|---|---|
| "Posting is in test mode" on the Get started card | Set `VIDEO_POSTING=live` in `.env` and restart. |
| "Buffer key refused" | Make a new key in Buffer (Settings, API) and paste it again. Keys last at most a year; Agent HQ warns you ahead. |
| "The key works, but there is no TikTok or Facebook channel" | Connect the channel inside Buffer first, then paste the key (or press Check again). |
| "Sign-in expired" on YouTube | Press Disconnect, then Connect. If it happens every 7 days, the Google app is still in Testing: press Publish app. |
| A video did not go out at its time | The computer was off or asleep. Open Activity for the reason, then press Try again on the post. |
| Facebook says it has no channel | The Buffer key has no Facebook Page. Connect your Page in Buffer and press Check again. |
