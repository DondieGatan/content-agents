"""The workflow that ties the agents together.

A photo:  new -> editing (Reel) -> drafting (Quill) -> reviewing (Judge) -> ready_for_approval --(owner)--> scheduled -> posted
A video:  new -> editing (Splice) -> checking_edit (Proof, sends it back to Splice up to twice) -> thumbnail (Frame)
              -> drafting (Scout, per platform) -> reviewing (Judge) -> ready_for_approval --(owner)--> scheduled (Clock, one
              delivery per platform) -> posted (Postie, when every platform has it)
Either can end in blocked (an agent kept failing: the owner edits, re-cuts or rejects) or failed (posting failed: the owner retries).

Rules the code enforces, not just the docs:
  * only a person can approve; Judge re-checks the caption at approval time, so a bad caption can never be approved;
  * Postie only ever posts a post that is scheduled AND has an approval time stamped on it;
  * a failed review sends the draft back to Quill at most MAX_AUTO_FIXES times, then it stops and waits for a person."""
import re
import threading

from . import timezones
from .review import review
from .scheduler import next_slot
from .store import iso, utcnow
from .flow.common import BOOKED_ASK_EVERY, BOOKED_CHECK, BOOKED_GIVE_UP, BOOK_AHEAD, BUFFER_ASK_EVERY, BUFFER_GIVE_UP, MAX_AUTO_FIXES, MAX_EDIT_FIXES, MAX_NOTE_CHARS, WRITTEN_BY, WorkflowError, video_files  # noqa: F401  (others import these from here)
from .flow.delivery import Delivery
from .flow.housekeeping import Housekeeping
from .flow.photo import PhotoFlow
from .flow.video import VideoFlow


class Pipeline(PhotoFlow, VideoFlow, Delivery, Housekeeping):
    """The workflow of a post. The topics live in app/flow (photo, video, delivery, housekeeping); this class keeps the setup and the decisions
    a person makes: approve, revise, edit the caption, reject."""

    def __init__(self, store, board, brand, captioner, poster, media_dir, clock=utcnow, synchronous=False, scout=None, video_posters=None, echo=None):
        self.store, self.board, self.brand = store, board, brand
        self.captioner, self.poster = captioner, poster
        self.scout, self.video_posters, self.echo = scout, video_posters or {}, echo
        self.music = None   # the music shelf (app/music.Library), set by create_app
        self.ear = None     # speech to text (app/transcribe.Transcriber), set by create_app
        self.media_dir, self.clock, self.synchronous = media_dir, clock, synchronous
        self._tick_lock = threading.Lock()
        self._asked = {}          # delivery id -> when YouTube (booked) or Buffer (handed over) was last asked about it
        self.buffer = None        # publishes TikTok with its caption once the owner connects it (app/buffer.py)
        self.delivery_hooks = []  # told what happened to each upload (the hub tells the owner on WhatsApp)
        self._active_lock = threading.Lock()
        self.active = set()  # posts an agent is working on right now (the manager uses it to tell "slow" from "abandoned")
        self.pictures = None  # app/pictures.Pictures, set by create_app: makes the pictures of a picture video

    def zone_name(self):
        return self.store.get_setting("time_zone") or self.brand.get("time_zone") or timezones.DEFAULT

    def tz(self):
        return timezones.zone(self.zone_name())

    def slots(self):
        """The posting times in use: the ones chosen from the channel's own results (app/timing.py) when there are any, else the brand file's."""
        chosen = self.store.get_setting("slots_override")
        good = [s for s in chosen if isinstance(s, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", s)] if isinstance(chosen, list) else []
        return sorted(good) or list(self.brand["slots"])

    def _run(self, fn, post_id, *args):
        def job():
            with self._active_lock:
                self.active.add(post_id)
            try:
                fn(post_id, *args)
            finally:
                with self._active_lock:
                    self.active.discard(post_id)
        if self.synchronous:
            job()
        else:
            threading.Thread(target=job, daemon=True).start()

    def is_active(self, post_id):
        with self._active_lock:
            return post_id in self.active

    def _need(self, post_id, *statuses):
        post = self.store.get_post(post_id)
        if post is None:
            raise WorkflowError("There is no such post.")
        if statuses and post["status"] not in statuses:
            raise WorkflowError(f"This post is {post['status'].replace('_', ' ')}, so that is not possible right now.")
        return post

    def approve(self, post_id):
        post = self._need(post_id, "ready_for_approval")
        if post["kind"] == "video":
            return self._approve_video(post)
        if not post["has_media"]:
            raise WorkflowError("This post has no images yet.")
        issues = review(post["caption"], self.brand)
        if issues:
            self.store.update_post(post_id, issues=issues, status="blocked")
            raise WorkflowError("The reviewer no longer passes this caption: " + issues[0]["message"])
        now = self.clock()
        with self.board.working("clock", f"Slotting #{post_id}"):
            slot = next_slot(now, self.store.scheduled_times(), self.slots(), self.brand["daily_cap"], tz=self.tz())
        self.store.update_post(post_id, status="scheduled", approved_at=iso(now), scheduled_at=iso(slot), error="")
        self.store.log("clock", post_id, f"Scheduled for {slot.strftime('%Y-%m-%d %H:%M')} UTC")

    def revise(self, post_id, note: str):
        note = (note or "").strip()[:MAX_NOTE_CHARS]
        if not note:
            raise WorkflowError("Write what should change.")
        post = self._need(post_id, "ready_for_approval", "blocked")
        self.store.update_post(post_id, notes=[*post["notes"], note], revisions=post["revisions"] + 1)
        video = post["kind"] == "video"
        self.store.log("scout" if video else "quill", post_id, f"Owner asked for changes: {note[:80]}")
        self._run(self._seo_and_review if video else self._draft_and_review, post_id)

    def edit_caption(self, post_id, text: str):
        if self._need(post_id)["kind"] == "video":
            raise WorkflowError("A video has a text for each platform: edit those instead.")
        text = (text or "").strip()
        if not text:
            raise WorkflowError("The caption cannot be empty.")
        post = self._need(post_id, "ready_for_approval", "blocked")
        issues = review(text, self.brand)
        self.store.update_post(
            post_id, caption=text[: self.brand["max_chars"] + 200], issues=issues, revisions=post["revisions"] + 1,
            status="blocked" if issues else "ready_for_approval", error="",
        )
        self.store.log("judge", post_id, "Owner edited the caption. " + ("It still has problems" if issues else "It passes"))

    def reject(self, post_id):
        self._need(post_id, "ready_for_approval", "blocked", "scheduled", "failed")
        if any(self.with_buffer(d) for d in self.store.deliveries_for(post_id)):
            raise WorkflowError("Buffer is already publishing it on TikTok and I cannot stop that. Delete it on TikTok once it appears.")
        if any(self.booked(d) or d["platform"] == "youtube" and d["status"] == "scheduled" for d in self.store.deliveries_for(post_id)):
            if not self._tick_lock.acquire(timeout=5):     # an upload in flight could book it on YouTube behind our back
                raise WorkflowError("An upload is running right now. Try again in a minute.")
            try:
                self._cancel_bookings(post_id)
            finally:
                self._tick_lock.release()
        for d in self.store.deliveries_for(post_id):
            if d["status"] in ("scheduled", "failed") or self.booked(d):
                self.store.update_delivery(d["id"], status="cancelled")
        self.store.update_post(post_id, status="rejected", scheduled_at=None, approved_at=None)
        self.store.log("judge", post_id, "Owner rejected this post")
