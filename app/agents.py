"""The agents, what each may do alone, what it must ask a person about first, and the live board the dashboard draws.
The same boundaries are written for Claude Code in .claude/agents/*.md."""
import threading
import time
from contextlib import contextmanager

AGENTS = [
    {
        "key": "reel", "name": "Reel", "role": "Photo editor", "room": "Photo desk",
        "alone": ["Crop the photo to 4:5 and 9:16", "Add the brand handle"],
        "ask": ["Change the photo itself (colours, objects)", "Use any photo that was not uploaded"],
    },
    {
        "key": "splice", "name": "Splice", "role": "Video editor", "room": "Cutting room",
        "alone": ["Cut out dead air (jump cuts) and trim to the length limit", "Reframe to 9:16, even out the sound, add the handle and the hook line"],
        "ask": ["Add music, footage or effects that were not uploaded", "Make a video longer than the brand's limit"],
    },
    {
        "key": "montage", "name": "Montage", "role": "Photos to video", "room": "Montage studio",
        "alone": ["Turn photos into a vertical video with camera moves, transitions and a track from the music shelf",
                  "With Autopilot on: write and draw a story from a team-room idea (it still waits for the owner's OK)"],
        "ask": ["Use photos or words the owner did not give, when Autopilot is off", "Add music that needs a licence"],
    },
    {
        "key": "toon", "name": "Toon", "role": "Animator", "room": "Animation studio",
        "alone": ["Draw cartoon characters and act out a story with them (walk, run, jump, wave, punch, kick, fall, dance, fly)",
                  "Draw the places, effects and camera moves, with mouths that move while the voice talks, all on this computer"],
        "ask": ["Draw a real person, a brand's mascot or another creator's character", "Use a paid image or video service"],
    },
    {
        "key": "echo", "name": "Echo", "role": "Voiceover", "room": "Recording booth",
        "alone": ["Read the owner's narration aloud with a Gemini voice, one scene at a time", "Time the subtitles to the voice"],
        "ask": ["Change the owner's words before reading them", "Use a cloned or real person's voice"],
    },
    {
        "key": "proof", "name": "Proof", "role": "Edit checker", "room": "Screening room",
        "alone": ["Measure the finished video against each platform's rules", "Send the edit back to Splice with a fix, at most twice"],
        "ask": ["Pass an edit that breaks a platform rule", "Approve anything: only the owner approves"],
    },
    {
        "key": "frame", "name": "Frame", "role": "Thumbnails", "room": "Thumbnail wall",
        "alone": ["Pick the sharpest, best-lit moment of the video", "Make the YouTube thumbnail and the TikTok cover with the post's title"],
        "ask": ["Write any words on a thumbnail other than the post's title"],
    },
    {
        "key": "quill", "name": "Quill", "role": "Captions", "room": "Writers' desk",
        "alone": ["Draft a caption from the brief and the brand file", "Redo it with the owner's notes"],
        "ask": ["Mention a price, promo or product that is not in the brand file"],
    },
    {
        "key": "scout", "name": "Scout", "role": "SEO captions", "room": "Search desk",
        "alone": ["Write the YouTube title, description and tags and the TikTok caption", "Put the brand's keywords where search reads them"],
        "ask": ["Use a keyword, claim or price that is not in the brand file"],
    },
    {
        "key": "judge", "name": "Judge", "role": "Reviewer", "room": "Review booth",
        "alone": ["Check prices, claims, links, handles and limits", "Send a bad draft back to Quill or Scout"],
        "ask": ["Approve anything: only the owner approves"],
    },
    {
        "key": "clock", "name": "Clock", "role": "Scheduler", "room": "Schedule wall",
        "alone": ["Pick the next free slot for an approved post, on each platform"],
        "ask": ["Add or change posting slots", "Raise the daily limit"],
    },
    {
        "key": "postie", "name": "Postie", "role": "Poster", "room": "Post office",
        "alone": ["Send an approved, scheduled post to each platform when its time comes"],
        "ask": ["Post anything that is not approved", "Post outside the schedule", "Make a post public on TikTok or YouTube"],
    },
    {
        "key": "chief", "name": "Chief", "role": "Manager", "room": "Manager's office",
        "alone": ["Check every agent every half minute and report, including a recurring job that keeps failing or a timer that stopped", "Restart abandoned work once, pause a platform that keeps failing",
                  "Run the team meeting and sum up the project ideas",
                  "With Autopilot on: hand an idea to Montage once a day, and tell the owner when something needs them"],
        "ask": ["Approve, post, edit, reject or delete anything", "Resume a paused platform", "Start making an idea while Autopilot is off"],
    },
    {
        "key": "lookout", "name": "Lookout", "role": "Pre-flight check", "room": "Watch tower",
        "alone": ["Check that what is due in the next twelve hours can really go out, asking each platform without sending anything",
                  "Warn the owner once when something is in the way",
                  "Keep the computer awake while an upload is due within two hours or a video is being made"],
        "ask": ["Approve, post, edit, reject or delete anything", "Connect, disconnect or change any account or key", "Resume a paused platform"],
    },
]


class AgentBoard:
    """Who is doing what right now, for the dashboard. Held in memory: it only describes the present."""

    def __init__(self, clock=time.monotonic):
        self._lock = threading.Lock()
        self._clock = clock
        self._state = {a["key"]: {"state": "idle", "text": "Waiting for work"} for a in AGENTS}
        self._ended = {}   # key -> (when the last task ended, what it was): so a task shorter than the dashboard's refresh is not missed

    @contextmanager
    def working(self, key: str, text: str):
        self._set(key, "working", text)
        try:
            yield
        finally:
            with self._lock:
                self._ended[key] = (self._clock(), text)
            self._set(key, "idle", "Waiting for work")

    def _set(self, key, state, text):
        with self._lock:
            self._state[key] = {"state": state, "text": text}

    def snapshot(self):
        """Each agent's state and text, plus how many seconds ago it last finished a task (and what it was), if it ever did."""
        with self._lock:
            now = self._clock()
            out = {k: dict(v) for k, v in self._state.items()}
            for k, (when, text) in self._ended.items():
                out[k]["idle_for"] = round(now - when, 1)
                out[k]["last_task"] = text
            return out
