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
import hashlib
from datetime import datetime, timedelta, timezone
import json
import os
from urllib.parse import urlparse
import secrets
import shutil
import threading

import requests

from . import editor, edit_review, engage, media, montage, music, pictures, prompts, studio3d, thumbnail, toon, transcribe, video_editor
from .buffer import BUFFER_REF, BufferGaveUp
from .platforms import BOOKED_REF, HELD_REF, INBOX_REF, PLATFORMS, STUDIO_REF
from .review import review
from .scheduler import next_slot
from . import timezones
from .seo import review_seo
from .store import iso, utcnow, parse_iso
from .poster import PostError
from .translator import TranslateError
from .voiceover import DEFAULT_VOICE, LANGUAGES, TONES, tone_speed

BOOK_AHEAD = timedelta(minutes=15)        # a YouTube time at least this far off is booked on YouTube; nearer ones are just waited for
BOOKED_CHECK = timedelta(minutes=2)       # after the booked time, how long before asking YouTube whether it went public
BOOKED_ASK_EVERY = timedelta(minutes=10)
BOOKED_GIVE_UP = timedelta(hours=1)       # still not public by then: tell the owner
BUFFER_ASK_EVERY = timedelta(minutes=1)
BUFFER_GIVE_UP = timedelta(hours=2)       # Buffer still has not published it: tell the owner
WRITTEN_BY = {"ai": "AI", "local": "AI on this computer", "template": "template", "mixed": "AI and template",
              "local-mixed": "AI on this computer and template"}
MAX_AUTO_FIXES = 2
MAX_EDIT_FIXES = 2
MAX_NOTE_CHARS = 300


def video_files(media_dir, post_id):
    """Where a video post's files live. Our own names only: the uploaded file's name is never used."""
    pid = int(post_id)
    source = next((os.path.join(media_dir, f"{pid}_source.{e}") for e in ("mp4", "webm")
                   if os.path.exists(os.path.join(media_dir, f"{pid}_source.{e}"))), None)
    return {"source": source, "video": os.path.join(media_dir, f"{pid}_video.mp4"), "thumbnail": os.path.join(media_dir, f"{pid}_thumb.jpg"),
            "cover": os.path.join(media_dir, f"{pid}_cover.jpg"), "work": os.path.join(media_dir, f"{pid}_work"),
            "captions": os.path.join(media_dir, f"{pid}_captions.srt")}


class WorkflowError(Exception):
    """A request that the current state of the post does not allow (the API turns it into a 409)."""


class Pipeline:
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

    # ---- helpers -------------------------------------------------------------------------------------------------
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

    # ---- 1. submit: Reel -----------------------------------------------------------------------------------------
    def submit(self, title: str, brief: str, image: bytes) -> int:
        title, brief = (title or "").strip()[:120], (brief or "").strip()[:600]
        if not title:
            raise ValueError("A title is required.")
        editor.load(image)  # reject a bad file before anything is stored
        post_id = self.store.create_post(title, brief)
        self.store.log("reel", post_id, f'New post "{title}" received')
        self._run(self._produce, post_id, image)
        return post_id

    def _produce(self, post_id, image):
        try:
            self.store.update_post(post_id, status="editing")
            with self.board.working("reel", f"Cropping #{post_id}"):
                editor.edit(image, self.media_dir, post_id, self.brand["handle"])
            self.store.update_post(post_id, has_media=True)
            self.store.log("reel", post_id, "Made the feed (4:5) and story (9:16) images")
            self._draft_and_review(post_id)
        except Exception as exc:  # a crash must leave a visible state, not a post stuck in "editing"
            self.store.update_post(post_id, status="blocked", error=f"{type(exc).__name__}: {exc}"[:300])
            self.store.log("reel", post_id, "Something went wrong while preparing this post")

    # ---- 2. caption + review: Quill and Judge --------------------------------------------------------------------
    def _draft_and_review(self, post_id):
        issues = []
        for attempt in range(MAX_AUTO_FIXES + 1):
            post = self.store.get_post(post_id)
            self.store.update_post(post_id, status="drafting")
            with self.board.working("quill", f"Writing #{post_id}"):
                caption, source = self.captioner.write(
                    post["title"], post["brief"], post["notes"], issues, post["caption"] if attempt else "",
                )
            self.store.update_post(post_id, caption=caption)
            self.store.log("quill", post_id, f"Wrote a caption ({WRITTEN_BY.get(source, source)})")
            self.store.update_post(post_id, status="reviewing")
            with self.board.working("judge", f"Checking #{post_id}"):
                issues = review(caption, self.brand)
            self.store.update_post(post_id, issues=issues)
            if not issues:
                self.store.update_post(post_id, status="ready_for_approval", error="")
                self.store.log("judge", post_id, "Caption passed. Waiting for your OK")
                return
            self.store.log("judge", post_id, f"Sent it back to Quill: {issues[0]['message']}")
        self.store.update_post(post_id, status="blocked")
        self.store.log("judge", post_id, "Still failing after the fixes. It needs you")

    # ---- 3. the owner decides ------------------------------------------------------------------------------------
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
            slot = next_slot(now, self.store.scheduled_times(), self.brand["slots"], self.brand["daily_cap"], tz=self.tz())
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

    # ---- 4. the post office: Postie -----------------------------------------------------------------------------
    def tick(self):
        """Post everything that is due. Safe to call often (a timer, or an n8n/cron webhook): it only touches approved posts."""
        if not self._tick_lock.acquire(blocking=False):
            return 0
        sent = 0
        try:
            for post in self.store.due_posts(self.clock()):
                if not post["approved_at"]:  # never post something nobody approved
                    self.store.update_post(post["id"], status="blocked", error="Not approved")
                    continue
                with self.board.working("postie", f"Posting #{post['id']}"):
                    self.store.update_post(post["id"], attempts=post["attempts"] + 1)
                    try:
                        ref = self.poster.post(post, self.brand)
                    except (PostError, OSError, ValueError) as exc:
                        self.store.update_post(post["id"], status="failed", error=str(exc)[:300])
                        self.store.log("postie", post["id"], f"Could not post: {str(exc)[:120]}")
                        continue
                self.store.update_post(post["id"], status="posted", posted_at=iso(self.clock()), error=ref)
                self.store.log("postie", post["id"], f"Posted via {self.poster.name}")
                sent += 1
            sent += self._deliver_videos()
            sent += self._check_booked()
            sent += self._check_buffer()
        finally:
            self._tick_lock.release()
        return sent

    def mark_posted(self, post_id, links=None):
        """The owner posted it by hand (in TikTok or YouTube's own app): stop the schedule and record where it went.
        Only a link to the right site is kept; nothing is sent anywhere."""
        post = self._need(post_id, "scheduled", "failed", "ready_for_approval", "blocked")
        links = links if isinstance(links, dict) else {}
        hosts = {"tiktok": ("tiktok.com",), "youtube": ("youtube.com", "youtu.be")}
        now = iso(self.clock())

        def clean(platform):
            url = " ".join(str(links.get(platform) or "").split())[:300]
            if not url:
                return ""
            parsed = urlparse(url)
            host = (parsed.hostname or "").lower()
            if parsed.scheme != "https" or not any(host == h or host.endswith("." + h) for h in hosts.get(platform, ())):
                raise ValueError(f"That {PLATFORMS.get(platform, platform)} link does not look right: it should start with https:// and be on "
                                 f"{' or '.join(hosts.get(platform, ()))}.")
            return url

        refs = {p: clean(p) for p in (post["platforms"] or [])}
        if post["kind"] == "video":
            have = {d["platform"]: d for d in self.store.deliveries_for(post_id)}
            for platform in post["platforms"] or []:
                d = have.get(platform)
                if d is None:
                    self.store.add_delivery(post_id, platform, now)
                    d = {d2["platform"]: d2 for d2 in self.store.deliveries_for(post_id)}[platform]
                if d["status"] != "posted" and not (self.booked(d) and not refs.get(platform)):
                    self.store.update_delivery(d["id"], status="posted", posted_at=now, ref=refs.get(platform) or "posted by hand", error="")
            if any(self.booked(d) for d in self.store.deliveries_for(post_id)):
                self.store.update_post(post_id, status="scheduled", approved_at=post["approved_at"] or now, error="")
                self.store.log("postie", post_id, f"Owner posted #{post_id} by hand. YouTube still publishes its booked copy by itself")
                return
        self.store.update_post(post_id, status="posted", posted_at=now, approved_at=post["approved_at"] or now, error="")
        self.free_space(post_id)
        self.store.log("postie", post_id, f"Owner posted #{post_id} by hand" + (": " + ", ".join(PLATFORMS[p] for p, u in refs.items() if u) if any(refs.values()) else ""))

    def finish(self, post_id):
        """Done with what already went out: the platforms still missing are dropped, not recorded as posted."""
        self._need(post_id, "scheduled", "failed")
        if not self._tick_lock.acquire(timeout=5):     # an upload in flight could post it behind our back
            raise WorkflowError("An upload is running right now. Try again in a minute.")
        try:
            ds = self.store.deliveries_for(post_id)
            if not any(d["status"] == "posted" for d in ds):
                raise WorkflowError("Nothing of this video is posted yet. Use Cancel if you do not want it posted.")
            if any(self.booked(d) or self.with_buffer(d) for d in ds):
                raise WorkflowError("YouTube or Buffer still has a copy it publishes by itself. Wait for that first.")
            missing = [d for d in ds if d["status"] not in ("posted", "cancelled")]
            for d in missing:
                self.store.update_delivery(d["id"], status="cancelled", error="")
            self._settle(post_id)
            self.store.log("postie", post_id, f"Owner finished #{post_id} without "
                           + (" and ".join(PLATFORMS[d["platform"]] for d in missing) or "anything else"))
        finally:
            self._tick_lock.release()

    def retry(self, post_id):
        post = self._need(post_id, "failed")
        if not post["approved_at"]:
            raise WorkflowError("Only an approved post can be retried.")
        if post["kind"] == "video":
            return self._retry_video(post)
        slot = next_slot(self.clock(), self.store.scheduled_times(), self.brand["slots"], self.brand["daily_cap"], tz=self.tz())
        self.store.update_post(post_id, status="scheduled", scheduled_at=iso(slot), error="")
        self.store.log("clock", post_id, "Rescheduled after a failed post")

    # ==== videos ===================================================================================================
    # ---- 1. submit: the clip is checked before anything is stored, then Splice takes it -----------------------------
    def submit_video(self, title: str, brief: str, data: bytes, platforms, settings=None) -> int:
        title, brief = (title or "").strip()[:120], (brief or "").strip()[:600]
        if not title:
            raise ValueError("A title is required.")
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok or YouTube.")
        if not data or len(data) > media.MAX_VIDEO_BYTES:
            raise media.BadVideo("The video is empty or larger than 200 MB.")
        ext = media.sniff(data)
        settings = dict(settings or {})
        if settings.get("music"):
            settings["music"] = self.pick_music(settings["music"], f"{title} {brief}", default="none")
        cut = video_editor.clean_settings(settings, self.brand)
        os.makedirs(self.media_dir, exist_ok=True)
        tmp = os.path.join(self.media_dir, f"upload_{secrets.token_hex(8)}.{ext}")
        with open(tmp, "wb") as f:
            f.write(data)
        try:
            info = media.check_upload(tmp)
        except Exception:
            os.remove(tmp)
            raise
        post_id = self.store.create_post(title, brief, kind="video", platforms=platforms)
        os.replace(tmp, os.path.join(self.media_dir, f"{post_id}_source.{ext}"))
        self.store.update_post(post_id, edit={"settings": cut, "source": info})
        self.store.log("splice", post_id, f'New video "{title}" received ({info["duration"]:.0f} s, {info["width"]}x{info["height"]})')
        self._run(self._produce_video, post_id, True)
        return post_id

    # ---- 1b. photos to video: Montage makes the clip, then the video team takes over ------------------------------
    def submit_montage(self, title: str, brief: str, images: list, texts, platforms, sound: str = "beat", narration=None,
                       captions: str = "lines", voice: str = "", tone: str = "normal", origin: dict = None, keep: dict = None) -> int:
        title, brief = (title or "").strip()[:120], (brief or "").strip()[:600]
        if not title:
            raise ValueError("A title is required.")
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok or YouTube.")
        decoded = montage.check_photos(images)            # every photo is checked before anything is kept
        texts = [montage.clean_text(t) for t in (texts or [])][: len(decoded)]
        sound = self.pick_music(sound, f"{title} {brief}", default="beat")
        captions = captions if captions in ("lines", "words", "boxed") else "lines"
        narration = [" ".join(str(n or "").split())[:700] for n in (narration or [])]
        if any(narration):
            if not (self.echo and self.echo.available):
                raise ValueError("A voiceover needs the free Kokoro voice files (data/models/kokoro) or a Gemini key (GEMINI_API_KEY).")
            if len(narration) != len(decoded) or not all(narration):
                raise ValueError(f"Write one piece of narration for each photo ({len(decoded)} photos, {len([n for n in narration if n])} pieces).")
            voice_pick = {"id": self.echo.check_voice(voice) if voice else "", "tone": tone if tone in TONES else "normal"}
        else:
            narration, voice_pick = [], None
        post_id = self.store.create_post(title, brief, kind="video", platforms=platforms)
        montage.keep_photos(decoded, self.media_dir, post_id)
        hard_max = self.brand.get("video", {}).get("hard_max_seconds", 180)
        cut = video_editor.clean_settings({"jump_cuts": False, "hook": "", **({"max_seconds": hard_max} if narration else {})}, self.brand)
        self.store.update_post(post_id, edit={"settings": cut, "montage": {"texts": texts, "sound": sound, "photos": len(decoded),
                                                                           "narration": narration, "captions": captions,
                                                                           **({"voice": voice_pick} if voice_pick else {}),
                                                                           **self._remembered(keep, narration)},
                                       **({"origin": origin} if origin else {})})
        self.store.log("montage", post_id, f'New photos-to-video "{title}" received ({len(decoded)} photos)')
        self._run(self._make_montage, post_id)
        return post_id

    @staticmethod
    def _remembered(keep, narration):
        """What "Make part 2" and the opening-line results need later: the characters, the picture style and the kind of opening."""
        keep = keep or {}
        out = {}
        characters = str(keep.get("characters") or "").strip()[:600]
        if characters:
            out["characters"] = characters
        if keep.get("style") in prompts.STYLES:
            out["style"] = keep["style"]
        if keep.get("hook_kind") in engage.HOOKS and narration:
            out["hook_kind"] = keep["hook_kind"]
        return out

    def submit_translation(self, post_id, code: str, translator) -> int:
        """The same photos, voiced and captioned in another language, as a new post that waits for approval like any other."""
        post = self._need(post_id)
        plan = (post["edit"] or {}).get("montage") or {}
        if post["kind"] != "video" or not plan or plan.get("animated"):
            raise WorkflowError("Only a Photos to video can be made in another language.")
        photos = [os.path.join(self.media_dir, f"{int(post_id)}_photo{i}.jpg") for i in range(plan["photos"])]
        if not all(os.path.exists(p) for p in photos):
            raise WorkflowError("Its photos were deleted when it finished: translate a video before it is posted everywhere.")
        key = next((k for k, v in LANGUAGES.items() if v["code"] == code), None)
        if key is None:
            raise ValueError("Pick one of the listed languages.")
        language = LANGUAGES[key]["english"]
        narration, texts = list(plan.get("narration") or []), list(plan.get("texts") or [])
        try:
            out = translator.translate(language, {"narration": narration, "texts": [*texts, post["title"]]})
        except TranslateError as exc:
            raise WorkflowError(str(exc)) from None
        voice = DEFAULT_VOICE[key] if narration and self.echo and self.echo.engine == "kokoro" else ""
        brief = f"{post['brief'][:520]} Write the title, description and caption in {language}.".strip()
        images = []
        for path in photos:
            with open(path, "rb") as f:
                images.append(f.read())
        keep = {k: plan.get(k) for k in ("characters", "style", "hook_kind")}
        return self.submit_montage(out["texts"][-1] or post["title"], brief, images, out["texts"][:-1], post["platforms"], plan["sound"],
                                   out.get("narration") or [], plan.get("captions", "lines"), voice,
                                   (plan.get("voice") or {}).get("tone", "normal"), origin={"translated_from": int(post_id), "language": code},
                                   keep=keep)

    def _make_montage(self, post_id):
        try:
            post = self.store.get_post(post_id)
            plan = post["edit"]["montage"]
            photos = [os.path.join(self.media_dir, f"{int(post_id)}_photo{i}.jpg") for i in range(plan["photos"])]
            if not all(os.path.exists(p) for p in photos):
                raise RuntimeError("the photos are missing")
            self.store.update_post(post_id, status="editing", has_media=False)
            source = os.path.join(self.media_dir, f"{int(post_id)}_source.mp4")
            voice = None
            if plan.get("narration"):
                with self.board.working("echo", f"Voicing #{post_id}"):
                    pick = plan.get("voice") or {}
                    voice = self.echo.speak(plan["narration"], os.path.join(self.media_dir, f"{int(post_id)}_voice"),
                                            voice=pick.get("id", ""), speed=tone_speed(pick["tone"]) if pick else 0.0)
                said = sum(v["seconds"] for v in voice)
                self.store.log("echo", post_id, f"Recorded {said:.0f} s of narration in {len(voice)} parts, with subtitles")
            with self.board.working("montage", f"Slides for #{post_id}"):
                report = montage.build(photos, plan["texts"], source, os.path.join(self.media_dir, f"{int(post_id)}_slides"),
                                       sound=plan["sound"], voice=voice, captions=plan.get("captions", "lines"),
                                       impacts=montage.beat_drops(plan.get("narration") or []), library=self.music)
            edit = dict(post["edit"], source=media.probe(source))
            edit["montage"] = dict(plan, report=report)
            self.store.update_post(post_id, edit=edit)
            self.store.log("montage", post_id, f"Made a {report['seconds']:.1f} s video from {report['photos']} photos"
                                               + (" with a beat" if report["sound"] == "beat" else ""))
        except Exception as exc:
            self.store.update_post(post_id, status="blocked", error=f"{type(exc).__name__}: {exc}"[:300])
            self.store.log("montage", post_id, "Something went wrong: " + str(exc)[:120], level="error")
            return
        self._produce_video(post_id, True)

    # ---- 1c. submit: an animation (Toon draws the characters and acts out the plan) --------------------------------
    def submit_animation(self, title: str, brief: str, plan: dict, platforms, sound: str = "auto", captions: str = "words",
                         voice: str = "", tone: str = "normal", origin: dict = None) -> int:
        """A narrated cartoon from an animation plan: 2D by Toon (app/toon.py), or 3D by Blender when plan["engine"] is "3d"
        (app/studio3d.py). Everything is made on this computer: no photos, no paid service."""
        engine = plan.get("engine") if isinstance(plan, dict) and plan.get("engine") in ("3d", "pictures") else "toon"
        if engine == "3d" and not studio3d.available():
            raise ValueError("3D needs Blender (free): install it from blender.org or with: winget install BlenderFoundation.Blender")
        plan = {"3d": studio3d.check_plan, "pictures": pictures.check_plan}.get(engine, toon.check_plan)(plan, self.brand)
        if plan is None:
            raise ValueError("That animation plan cannot be made: it needs a title, 1 to 3 characters and 3 to 10 scenes with lines "
                             "that follow the channel's rules.")
        title, brief = (title or plan["title"]).strip()[:120], (brief or plan["brief"]).strip()[:600]
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok or YouTube.")
        silent = bool(plan.get("silent"))     # a music-only meme: dancing to a beat, with the header and labels on screen
        if not silent and not (self.echo and self.echo.available):
            raise ValueError("An animation is narrated: it needs the free Kokoro voice files (data/models/kokoro) or a Gemini key.")
        if sound in ("auto", "", None):     # music that fits the story's mood (the owner's own tracks first)
            sound = self.music.choose(plan["mood"]) if self.music else music.MOOD_FALLBACK.get(plan["mood"], "beat")
        else:
            sound = self.pick_music(sound, f"{title} {brief}", default="beat")
        captions = captions if captions in ("lines", "words", "boxed") else "words"
        post_id = self.store.create_post(title, brief, kind="video", platforms=platforms)
        hard_max = self.brand.get("video", {}).get("hard_max_seconds", 180)
        cut = video_editor.clean_settings({"jump_cuts": False, "hook": "", "max_seconds": hard_max}, self.brand)
        narration = [] if silent else [s["say"] for s in plan["scenes"]]
        n_scenes = len(plan["scenes"])
        self.store.update_post(post_id, edit={"settings": cut, "animation": plan,
                                              "montage": {"texts": [s.get("label", "") for s in plan["scenes"]] if silent else [], "sound": sound,
                                                          "photos": n_scenes, "narration": narration, "captions": captions, "animated": True,
                                                          **({"silent": True, "header": plan.get("header", ""),
                                                              "lengths": [s["seconds"] for s in plan["scenes"]]} if silent else
                                                             {"voice": {"id": self.echo.check_voice(voice) if voice else "",
                                                                        "tone": tone if tone in TONES else "normal"}})},
                                              **({"origin": origin} if origin else {})})
        cast = ", ".join(c["name"] for c in plan["characters"])
        self.store.log("toon", post_id, f'New {"3D " if engine == "3d" else "picture " if engine == "pictures" else ""}animation "{title}": '
                                        f'{n_scenes} scenes starring {cast}' + (" (music only)" if silent else ""))
        self._run(self._make_animation, post_id)
        return post_id

    def _make_animation(self, post_id):
        try:
            post = self.store.get_post(post_id)
            plan, mont = post["edit"]["animation"], post["edit"]["montage"]
            os.makedirs(self.media_dir, exist_ok=True)       # a music-only video has no voice step to make the folder
            self.store.update_post(post_id, status="editing", has_media=False)
            pick = mont.get("voice") or {}
            if mont.get("silent"):      # a music-only meme: no voice, each scene lasts what the plan says
                voice, timed, seconds = None, None, [float(x) for x in mont["lengths"]]
            else:
                with self.board.working("echo", f"Voicing #{post_id}"):
                    voice = self.echo.speak(mont["narration"], os.path.join(self.media_dir, f"{int(post_id)}_voice"),
                                            voice=pick.get("id", ""), speed=tone_speed(pick.get("tone", "normal")))
                self.store.log("echo", post_id, f"Recorded {sum(v['seconds'] for v in voice):.0f} s of narration in {len(voice)} parts")
                _, timed, seconds = montage.scene_seconds(voice)
            clips = []
            if plan.get("engine") == "pictures":
                plan, made = self._picture_scenes(post_id, plan, post["edit"], seconds, voice)
                if made is not None:                          # the pictures are already animated
                    clips, total, seconds = made, sum(seconds), []
            three_d = plan.get("engine") == "3d"
            for i, secs in enumerate(seconds):
                with self.board.working("toon", f"{'Rendering 3D' if three_d else 'Animating'} scene {i + 1}/{len(seconds)} of #{post_id}"):
                    clip = os.path.join(self.media_dir, f"{int(post_id)}_scene{i}.mp4")
                    if three_d:   # Blender renders it; the mouth follows the loudness of this scene's recorded line
                        studio3d.render_scene(plan, i, secs, clip, voice_path=voice[i].get("path") if voice else None,
                                              lead=montage.LEAD if voice else 0.0)
                    else:
                        toon.render_scene(plan, i, secs, clip, talk_from=montage.LEAD, talk_to=montage.LEAD + timed[i]["seconds"])
                clips.append(clip)
            if not clips or seconds:
                total = sum(seconds)
            self.store.log("toon", post_id, f"{'Rendered in 3D' if three_d else 'Animated'} {len(clips)} scenes ({total:.0f} s)")
            source = os.path.join(self.media_dir, f"{int(post_id)}_source.mp4")
            with self.board.working("montage", f"Putting #{post_id} together"):
                report = montage.build([], mont.get("texts", []) if mont.get("silent") else [], source,
                                       os.path.join(self.media_dir, f"{int(post_id)}_slides"), sound=mont["sound"],
                                       voice=voice, captions=mont.get("captions", "words"), library=self.music, clips=clips,
                                       title="" if mont.get("silent") else plan.get("title", "") if plan.get("engine") in ("3d", "pictures") else "",
                                       header=mont.get("header", ""), scene_lengths=seconds if mont.get("silent") else None)
            for c in clips:
                try:
                    os.remove(c)
                except OSError:
                    pass
            edit = dict(post["edit"], source=media.probe(source))
            edit["montage"] = dict(mont, report=report)
            self.store.update_post(post_id, edit=edit)
            self.store.log("montage", post_id, f"Joined the animation: {report['seconds']:.1f} s with voice, captions and music")
        except Exception as exc:
            self.store.update_post(post_id, status="blocked", error=f"{type(exc).__name__}: {exc}"[:300])
            self.store.log("toon", post_id, "Something went wrong: " + str(exc)[:120], level="error")
            return
        self._produce_video(post_id, True)

    def _picture_scenes(self, post_id, plan, edit, seconds, voice):
        """One picture per scene, with a character sheet (made first) as the reference so the characters stay the same while their poses
        change, then each picture is animated to its voice. When no pictures can be made, the story is made in 3D: returns (plan, None)."""
        made, first, last, sheet = [], None, None, None
        env = studio3d.envelope
        if self.pictures is not None and self.pictures.available:
            with self.board.working("toon", f"Drawing the characters of #{post_id}"):
                try:
                    sheet = self.pictures.image(pictures.sheet_prompt(plan), wide=True)
                except pictures.ImageUnavailable as exc:   # without a sheet the first scene is the reference
                    self.store.log("toon", post_id, f"No character sheet ({str(exc)[:120]})", level="warn")
        for i, secs in enumerate(seconds):
            scene = plan["scenes"][i]
            with self.board.working("toon", f"Picture {i + 1}/{len(seconds)} of #{post_id}"):
                try:
                    if self.pictures is None or not self.pictures.available:
                        raise pictures.ImageUnavailable("no picture service is set up")
                    img = self.pictures.image(pictures.scene_prompt(plan, i), reference=sheet or first, sheet=bool(sheet))
                    last = img
                    first = first or img
                except pictures.ImageUnavailable as exc:
                    if last is None:   # not a single picture: tell the story in 3D instead, so the request does not fail
                        three = pictures.to_3d_plan(plan, self.brand)
                        for c in made:
                            try:
                                os.remove(c)
                            except OSError:
                                pass
                        if three is None or not studio3d.available():
                            raise
                        self.store.log("toon", post_id, f"No pictures ({str(exc)[:120]}): making it in 3D instead", level="warn")
                        edit["animation"] = three
                        self.store.update_post(post_id, edit=dict(edit))
                        return three, None
                    img = last        # a later picture failed: animate the previous one again rather than stop
                speaker = scene["speaker"] if scene["speaker"] >= 0 else (0 if len(plan["characters"]) == 1 else -1)
                look = plan["characters"][speaker]["look"] if speaker >= 0 else ""
                mouth = self.pictures.mouth(img, look) if speaker >= 0 or len(plan["characters"]) == 1 else None
                loud = env(voice[i].get("path"), int(round(secs * montage.FPS)), int(round(montage.LEAD * montage.FPS)))
                clip = os.path.join(self.media_dir, f"{int(post_id)}_scene{i}.mp4")
                pictures.render_scene(img, secs, clip, loud, scene["camera"], scene["effect"], mouth, seed=i + 3)
                made.append(clip)
        self.store.log("toon", post_id, f"Animated {len(made)} pictures ({sum(seconds):.0f} s)")
        return plan, made

    def _produce_video(self, post_id, write_text=True):
        stage = "splice"
        try:
            if not self._edit_loop(post_id):
                return
            stage = "proof"
            self._listen(post_id)
            stage = "frame"
            self._make_thumbnail(post_id)
            stage = "scout"
            post = self.store.get_post(post_id)
            if write_text or not post["seo"]:
                self._seo_and_review(post_id)
            else:  # a new cut keeps the approved-looking text, but Judge looks again
                issues = review_seo(post["seo"], self.brand)
                self.store.update_post(post_id, issues=issues, status="blocked" if issues else "ready_for_approval", error="")
                self.store.log("judge", post_id, "New cut ready, the text still passes. Waiting for your OK" if not issues
                               else "New cut ready, but the text has problems")
        except Exception as exc:  # a crash must leave a visible state, not a post stuck half way
            self.store.update_post(post_id, status="blocked", error=f"{type(exc).__name__}: {exc}"[:300])
            self.store.log(stage, post_id, "Something went wrong: " + str(exc)[:120], level="error")

    def _video_voiceover(self, post_id, settings):
        """Echo reads the video's voiceover lines (one per part). A new folder for every new script, voice or tone, so a changed
        line is never played from an old recording."""
        lines = settings.get("voiceover") or []
        if not any(lines):
            return None
        if self.echo is None or not self.echo.available:
            raise ValueError("A voiceover needs the free Kokoro voice files (data/models/kokoro) or a Gemini key (GEMINI_API_KEY).")
        key = hashlib.sha1(json.dumps([lines, settings.get("voice"), settings.get("tone")]).encode()).hexdigest()[:12]
        out = os.path.join(self.media_dir, f"{int(post_id)}_vo_{key}")
        with self.board.working("echo", f"Voicing #{post_id}"):
            voice = self.echo.speak(lines, out, voice=settings.get("voice", ""), speed=tone_speed(settings.get("tone", "normal")))
        said = sum(v["seconds"] for v in voice)
        self.store.log("echo", post_id, f"Recorded {said:.0f} s of voiceover in {sum(1 for v in voice if v.get('path'))} lines")
        return voice

    # ---- 2. Splice cuts, Proof checks, and sends it back when it knows the fix ---------------------------------------
    def _edit_loop(self, post_id) -> bool:
        post = self.store.get_post(post_id)
        files = video_files(self.media_dir, post_id)
        if not files["source"]:
            raise RuntimeError("the original clip is missing")
        edit = dict(post["edit"])
        settings = edit["settings"]
        for attempt in range(MAX_EDIT_FIXES + 1):
            self.store.update_post(post_id, status="editing", has_media=False)
            voice = self._video_voiceover(post_id, settings)
            with self.board.working("splice", f"Cutting #{post_id}"):
                report = video_editor.edit(files["source"], files["video"], settings, self.brand["handle"], files["work"],
                                           info=edit.get("source"), brand_video=self.brand.get("video", {}), voice=voice,
                                           library=self.music)
            gone = f", removed {report['removed_quiet_seconds']:.1f} s of quiet" if report["removed_quiet_seconds"] else ""
            self.store.log("splice", post_id, f"Cut it to {report['output_seconds']:.1f} s in 9:16{gone}")
            self.store.update_post(post_id, status="checking_edit")
            with self.board.working("proof", f"Checking #{post_id}"):
                issues, measured = edit_review.check(files["video"], report, settings, post["platforms"], self.brand)
            edit.update(settings=settings, report=report, measured=measured, issues=issues, cut=secrets.token_hex(4))
            self.store.update_post(post_id, edit=edit)
            if not any(i["blocking"] for i in issues):
                self.store.update_post(post_id, has_media=True)
                lufs = measured.get("lufs")
                self.store.log("proof", post_id, f"The edit passes: {measured['seconds']:.1f} s, {measured['size']}"
                               + (f", {lufs:.0f} LUFS" if lufs is not None else ", no sound"))
                return True
            nxt = edit_review.next_settings(settings, issues)
            first = next(i for i in issues if i["blocking"])
            if nxt is None or attempt == MAX_EDIT_FIXES:
                break
            self.store.log("proof", post_id, f"Sent it back to Splice: {first['message']}")
            settings = nxt
        self.store.update_post(post_id, status="blocked", error="The edit still has problems: " + first["message"])
        self.store.log("proof", post_id, "The edit still has problems. It needs you", level="warn")
        return False

    def _listen(self, post_id):
        """Proof listens to the finished video (speech to text): does the voice say the script, and timed subtitles for YouTube."""
        if not (self.ear and self.ear.available):
            return
        post = self.store.get_post(post_id)
        files = video_files(self.media_dir, post_id)
        try:
            with self.board.working("proof", f"Listening to #{post_id}"):
                heard = self.ear.transcribe(files["video"])
        except Exception as exc:   # listening is a check, never a reason to stop the video
            self.store.log("proof", post_id, f"Could not listen to the video: {type(exc).__name__}", level="warn")
            return
        edit = dict(post["edit"])
        script = " ".join((edit.get("montage") or {}).get("narration") or (edit.get("settings") or {}).get("voiceover") or [])
        found = {"language": heard.get("language", ""), "text": str(heard.get("text", ""))[:4000], "segments": len(heard.get("segments") or [])}
        issues = [i for i in edit.get("issues", []) if i.get("code") != "voice_mismatch"]
        if script.strip():
            found["match"] = transcribe.match(script, heard.get("text", ""))
            if found["match"] < transcribe.MIN_MATCH:
                issues.append({"code": "voice_mismatch", "blocking": False,
                               "message": f"Proof listened to it: the voice matches the script only {round(found['match'] * 100)}%. "
                                          "Watch it before you approve."})
        if heard.get("segments"):
            with open(files["captions"], "w", encoding="utf-8") as f:
                f.write(transcribe.srt(heard["segments"]))
            found["captions"] = True
        edit.update(transcript=found, issues=issues)
        self.store.update_post(post_id, edit=edit)
        if "match" in found:
            self.store.log("proof", post_id, f"Listened to it: the voice says {round(found['match'] * 100)}% of the script"
                           + (", subtitles made" if found.get("captions") else ""))
        elif found.get("captions"):
            self.store.log("proof", post_id, "Listened to it and made subtitles")

    # ---- 3. Frame picks the thumbnail ------------------------------------------------------------------------------
    def _make_thumbnail(self, post_id, at=None):
        post = self.store.get_post(post_id)
        files = video_files(self.media_dir, post_id)
        if at is None:
            self.store.update_post(post_id, status="thumbnail")
        with self.board.working("frame", f"Thumbnail #{post_id}"):
            thumb = thumbnail.make(files["video"], self.media_dir, post_id, post["title"], self.brand["handle"],
                                   post["edit"]["measured"]["seconds"], at=at)
        self.store.update_post(post_id, thumb=thumb)
        self.store.log("frame", post_id, f"Made the YouTube thumbnail and TikTok cover from {thumb['at']:.1f} s"
                       + ("" if at is not None else f" (best of {thumb['looked_at']} moments)"))

    # ---- 4. Scout writes the text for each platform, Judge checks it -------------------------------------------------
    def _seo_and_review(self, post_id):
        issues = []
        for attempt in range(MAX_AUTO_FIXES + 1):
            post = self.store.get_post(post_id)
            self.store.update_post(post_id, status="drafting")
            with self.board.working("scout", f"SEO for #{post_id}"):
                seo, source = self.scout.write(post["title"], post["brief"], post["platforms"], post["notes"], issues)
            summary = (seo.get("tiktok") or {}).get("caption") or (seo.get("youtube") or {}).get("title", "")
            self.store.update_post(post_id, seo=seo, caption=summary)
            self.store.log("scout", post_id, f"Wrote the {' and '.join(PLATFORMS[p] for p in post['platforms'])} text "
                                             f"({WRITTEN_BY.get(source, source)})")
            self.store.update_post(post_id, status="reviewing")
            with self.board.working("judge", f"Checking #{post_id}"):
                issues = review_seo(seo, self.brand)
            self.store.update_post(post_id, issues=issues)
            if not issues:
                self.store.update_post(post_id, status="ready_for_approval", error="")
                self.store.log("judge", post_id, "Video text passed. Waiting for your OK")
                return
            self.store.log("judge", post_id, f"Sent it back to Scout: {issues[0]['message']}")
        self.store.update_post(post_id, status="blocked")
        self.store.log("judge", post_id, "Still failing after the fixes. It needs you", level="warn")

    # ---- the owner's changes ---------------------------------------------------------------------------------------
    def recut(self, post_id, changes: dict):
        """The owner asks Splice for a different cut (trim, jump cuts on or off, the hook line, the length limit)."""
        post = self._need(post_id, "ready_for_approval", "blocked")
        if post["kind"] != "video":
            raise WorkflowError("Only a video can be re-cut.")
        edit = dict(post["edit"])
        edit["settings"] = video_editor.clean_settings({**edit.get("settings", {}), **(changes or {})}, self.brand)
        self.store.update_post(post_id, edit=edit, revisions=post["revisions"] + 1, error="")
        self.store.log("splice", post_id, "Owner asked for a new cut")
        self._run(self._produce_video, post_id, False)

    def pick_thumbnail(self, post_id, at):
        post = self._need(post_id, "ready_for_approval", "blocked")
        if post["kind"] != "video" or not post["has_media"]:
            raise WorkflowError("This post has no finished video yet.")
        try:
            at = float(at)
        except (TypeError, ValueError):
            raise WorkflowError("Give the moment in seconds.") from None
        self._make_thumbnail(post_id, at=at)

    def edit_seo(self, post_id, fields: dict):
        post = self._need(post_id, "ready_for_approval", "blocked")
        if post["kind"] != "video":
            raise WorkflowError("Only a video has platform texts.")
        seo = {p: dict(v) for p, v in post["seo"].items()}
        fields = fields or {}
        if "youtube" in seo and isinstance(fields.get("youtube"), dict):
            yt = fields["youtube"]
            for key in ("title", "description"):
                if isinstance(yt.get(key), str):
                    seo["youtube"][key] = yt[key].strip()[:5000]
            if isinstance(yt.get("tags"), list):
                seo["youtube"]["tags"] = [" ".join(str(t).split())[:60] for t in yt["tags"] if str(t).strip()][:20]
        if "tiktok" in seo and isinstance(fields.get("tiktok"), dict) and isinstance(fields["tiktok"].get("caption"), str):
            seo["tiktok"]["caption"] = fields["tiktok"]["caption"].strip()[:2200]
        issues = review_seo(seo, self.brand)
        summary = (seo.get("tiktok") or {}).get("caption") or (seo.get("youtube") or {}).get("title", "")
        self.store.update_post(post_id, seo=seo, caption=summary, issues=issues, revisions=post["revisions"] + 1,
                               status="blocked" if issues else "ready_for_approval", error="")
        self.store.log("judge", post_id, "Owner edited the video text. " + ("It still has problems" if issues else "It passes"))

    # ---- 5. approval: Clock gives each platform its own slot ---------------------------------------------------------
    def _check_video(self, post):
        """What must hold before a video may be approved: the edit passed, and its texts still pass the review."""
        if not post["has_media"] or any(i["blocking"] for i in post["edit"].get("issues", [])):
            raise WorkflowError("The edit has not passed its check yet.")
        issues = review_seo(post["seo"], self.brand)
        if issues:
            self.store.update_post(post["id"], issues=issues, status="blocked")
            raise WorkflowError("The reviewer no longer passes this text: " + issues[0]["message"])

    def upload_now(self, post_id, platforms=None) -> dict:
        """The owner said "upload it": send this video right now to the platforms they named (all of its own when they named none).
        Saying so also approves a video that was waiting. A platform they did not name is never sent by this: on a video approved
        here it is held until they say so. Returns {"sending": [names], "notes": [why a platform was not sent]}."""
        post = self._need(post_id, "ready_for_approval", "scheduled", "failed")
        if post["kind"] != "video":
            raise WorkflowError("Only videos can be uploaded this way.")
        wanted = [p for p in post["platforms"] if not platforms or p in platforms]
        if not wanted:
            raise WorkflowError("This video is not set to go to " + " or ".join(PLATFORMS.get(p, p) for p in platforms) + ".")
        fresh = post["status"] == "ready_for_approval"
        if fresh:
            self._check_video(post)
        have = {d["platform"]: d for d in self.store.deliveries_for(post_id)}
        send, notes = [], []
        for p in wanted:
            d, name = have.get(p), PLATFORMS[p]
            if d and d["status"] == "posted":
                notes.append(f"{name}: already posted")
            elif d and self.booked(d):
                at = parse_iso(d["scheduled_at"]).astimezone(self.tz()).strftime("%a %b %d, %I:%M %p")
                notes.append(f"{name}: already uploaded, it publishes by itself on {at}. To publish sooner, use YouTube Studio")
            elif d and d["status"] == "inbox" and INBOX_REF in (d["ref"] or ""):
                notes.append(f"{name}: already in your TikTok inbox. Open the TikTok app, tap the notification and press Post")
            elif d and self.with_buffer(d):
                notes.append(f"{name}: Buffer already has it and is publishing it")
            elif not self.can_post(p):
                notes.append(f"{name}: not connected (connect it under Platforms)")
            elif p in self.paused_platforms():
                notes.append(f"{name}: paused (resume it in Agent HQ)")
            elif self.by_hand(p):
                notes.append(f"{name}: you set it to post from TikTok Studio. Switch that off under Schedule to upload from here")
            else:
                send.append(p)
        if not send:
            return {"sending": [], "notes": notes}
        now = iso(self.clock())
        for p in (post["platforms"] if fresh else send):
            if p not in have:
                self.store.add_delivery(post_id, p, now)
        have = {d["platform"]: d for d in self.store.deliveries_for(post_id)}
        for p, d in have.items():
            if p in send:
                self.store.update_delivery(d["id"], status="scheduled", scheduled_at=now, ref="", error="")
            elif fresh:
                self.store.update_delivery(d["id"], status="inbox", ref=HELD_REF, error="")
        self.store.update_post(post_id, status="scheduled", scheduled_at=now, approved_at=post["approved_at"] or now, error="")
        self.store.log("postie", post_id, "You said upload: sending now to " + ", ".join(PLATFORMS[p] for p in send))
        self._run(lambda _pid: self.tick(), post_id)
        return {"sending": [PLATFORMS[p] for p in send], "notes": notes}

    def _told(self, post, platform, outcome, detail=""):
        for hook in self.delivery_hooks:
            try:
                hook(post, platform, outcome, detail)
            except Exception:      # telling someone must never stop the posting
                pass

    def set_publish_at(self, post_id, when):
        """A time the owner asked for ("6 am"): approving then books the video for that moment instead of sending it at once.
        None takes the time off again."""
        post = self._need(post_id, "ready_for_approval", "blocked")
        if post["kind"] != "video":
            raise WorkflowError("Only videos can be given a publish time this way.")
        if when and when <= self.clock():
            raise WorkflowError("That time has already passed.")
        edit = dict(post["edit"] or {})
        edit.pop("publish_at", None)
        if when:
            edit["publish_at"] = iso(when)
        self.store.update_post(post_id, edit=edit)

    def publish_at_local(self, post_id, text):
        """"2026-12-06T06:00" as the owner reads a clock in their own time zone; empty takes the time off."""
        text = str(text or "").strip()
        if not text:
            return self.set_publish_at(post_id, None)
        try:
            wall = datetime.strptime(text[:16], "%Y-%m-%dT%H:%M")
        except ValueError:
            raise WorkflowError("Pick a day and a time.") from None
        when = wall.replace(tzinfo=self.tz()).astimezone(timezone.utc)
        if when - self.clock() > timedelta(days=30):
            raise WorkflowError("Pick a time within the next 30 days.")
        self.set_publish_at(post_id, when)

    def asked_time(self, post):
        """The publish time asked for this video while it is still ahead, else None."""
        at = (post.get("edit") or {}).get("publish_at")
        at = parse_iso(at) if at else None
        return at if at and at > self.clock() else None

    def _approve_video(self, post):
        post_id = post["id"]
        self._check_video(post)
        now, slots = self.clock(), []
        post_now, asked = self.post_on_approve(), self.asked_time(post)
        left_out = [p for p in post["platforms"] if not self.can_post(p)]
        if len(left_out) == len(post["platforms"]):
            raise WorkflowError("None of this post's platforms is connected yet. Connect one under Platforms, or post it by hand and "
                                "press \"I posted it myself\".")
        with self.board.working("clock", f"Slotting #{post_id}"):
            for p in post["platforms"]:
                if p in left_out:
                    continue
                cfg = self.brand.get("platforms", {}).get(p, {})
                slot = asked or (self.spaced(p, now) if post_now else next_slot(
                    now, self.store.platform_times(p), cfg.get("slots", self.brand["slots"]), cfg.get("daily_cap", self.brand["daily_cap"]),
                    tz=self.tz()))
                self.store.add_delivery(post_id, p, iso(slot))
                slots.append((p, slot))
        first = min(s for _, s in slots)
        self.store.update_post(post_id, status="scheduled", approved_at=iso(now), scheduled_at=iso(first), error="")
        tz = self.tz()
        if asked:
            self.store.log("clock", post_id, f"Scheduled for {asked.astimezone(tz).strftime('%a %b %d, %I:%M %p')} "
                                             f"({timezones.short_label(self.zone_name())} time), the time you asked for")
        elif post_now:
            right_away = [PLATFORMS[p] for p, s in slots if s <= now]
            later = [f"{PLATFORMS[p]} at {s.astimezone(tz).strftime('%a %I:%M %p')}" for p, s in slots if s > now]
            self.store.log("clock", post_id, ("Uploading now to " + ", ".join(right_away) if right_away else "")
                           + ("; " if right_away and later else "")
                           + (f"queued {', '.join(later)} ({self.upload_gap():g} h after the last upload there)" if later else ""))
        else:
            self.store.log("clock", post_id, "Scheduled " + ", ".join(f"{PLATFORMS[p]} {s.astimezone(tz).strftime('%a %b %d, %I:%M %p')}" for p, s in slots)
                           + f" ({timezones.short_label(self.zone_name())} time)")
        for p in left_out:
            self.store.log("clock", post_id, f"{PLATFORMS[p]} is not connected yet, so it was left out: post it there by hand", level="warn")
        self._hand_off(post_id)
        if post_now:
            self._run(lambda _pid: self.tick(), post_id)     # Postie sends it now (the tick lock keeps it from going out twice)

    def pick_music(self, key, text="", default="none") -> str:
        """The owner's pick if it is on the shelf; "auto": the track whose mood fits the title and brief (the owner's own first)."""
        key = str(key or "")
        if key == "none":
            return "none"
        if key == "auto":
            mood = music.guess_mood(text)
            return self.music.choose(mood) if self.music else music.MOOD_FALLBACK[mood]
        if key in music.BUILTIN or (self.music is not None and self.music.valid(key)):
            return key
        return default

    def post_on_approve(self) -> bool:
        return bool(self.store.get_setting("post_on_approve", False))

    def tiktok_by_hand(self) -> bool:
        """TikTok only lets a reviewed app post publicly, and it does not review personal tools: with this on, Agent HQ sends nothing
        to TikTok and keeps the video and its time for the owner to schedule in TikTok Studio on the web."""
        return bool(self.store.get_setting("tiktok_by_hand", False))

    def by_hand(self, platform) -> bool:
        return platform == "tiktok" and self.tiktok_by_hand()

    # ---- booking on YouTube: it goes up early and YouTube publishes it, so this computer may be off at that time -----------
    def youtube_books(self) -> bool:
        return bool(self.store.get_setting("youtube_books", True))

    def can_book(self, platform) -> bool:
        return platform == "youtube" and self.youtube_books() and bool(getattr(self.video_posters.get(platform), "can_book", False))

    def _bookable(self, platform, at, now) -> bool:
        return self.can_book(platform) and at - now >= BOOK_AHEAD

    @staticmethod
    def booked(d) -> bool:
        return d["status"] == "inbox" and BOOKED_REF in (d["ref"] or "")

    @staticmethod
    def _video_id(d) -> str:
        return (d["ref"] or "").split(" ")[0].partition(":")[2]

    def _cancel_bookings(self, post_id):
        """Before a post is dropped: take the publish time off anything YouTube was going to publish by itself."""
        for d in self.store.deliveries_for(post_id):
            if not self.booked(d):
                continue
            try:
                self.video_posters["youtube"].unbook(self._video_id(d))
            except (PostError, OSError, ValueError, KeyError, requests.RequestException) as exc:
                raise WorkflowError(f"This video is booked on YouTube and I could not cancel that ({str(exc)[:150]}). "
                                    "Delete it or change its visibility in YouTube Studio, then reject it again.") from exc
            self.store.log("postie", post_id, "Cancelled the publish time on YouTube. The video stays there as private: "
                                              "delete it in YouTube Studio if you do not want it", level="warn")

    def _check_booked(self) -> int:
        """Once a booked time has passed, ask YouTube whether it really went public before calling it posted."""
        sent, now = 0, self.clock()
        for d in self.store.platform_deliveries("youtube"):
            if not self.booked(d) or not d["scheduled_at"] or now - parse_iso(d["scheduled_at"]) < BOOKED_CHECK:
                continue
            post, poster = self.store.get_post(d["post_id"]), self.video_posters.get("youtube")
            if post is None or not hasattr(poster, "video_status"):
                continue
            if d["id"] in self._asked and now - self._asked[d["id"]] < BOOKED_ASK_EVERY:
                continue
            self._asked[d["id"]] = now
            try:
                state = poster.video_status(self._video_id(d))
            except (PostError, OSError, ValueError, KeyError, requests.RequestException):
                continue      # offline, or the permission lapsed: ask again on the next run
            if state and state["privacy"] == "public":
                ref = f"youtube:{self._video_id(d)} public"
                self.store.update_delivery(d["id"], status="posted", posted_at=d["scheduled_at"], ref=ref, error="")
                self.store.log("postie", post["id"], f"YouTube published it at the booked time ({ref.split(' ')[0]})")
                self._settle(post["id"])
                self._told(post, "youtube", "posted", ref)
                sent += 1
                continue
            later = parse_iso(state["publish_at"]) if state and state["publish_at"] else None
            if later and later > now:       # moved in YouTube Studio: follow it
                self.store.update_delivery(d["id"], scheduled_at=iso(later), error="")
                continue
            why = ("YouTube no longer has this video" if state is None
                   else "YouTube has not made it public: publish it in YouTube Studio")
            if now - parse_iso(d["scheduled_at"]) >= BOOKED_GIVE_UP and d["error"] != why:
                self.store.update_delivery(d["id"], error=why)
                self.store.log("postie", post["id"], why, level="error")
                self._told(post, "youtube", "stuck", why)
        return sent

    def _hand_off(self, post_id):
        tz = self.tz()
        for d in self.store.deliveries_for(post_id):
            if d["status"] == "scheduled" and self.by_hand(d["platform"]):
                self.store.update_delivery(d["id"], status="inbox", ref=STUDIO_REF, error="")
                at = parse_iso(d["scheduled_at"]).astimezone(tz).strftime("%a %b %d, %I:%M %p")
                self.store.log("postie", post_id, f"{PLATFORMS[d['platform']]}: schedule it in TikTok Studio for {at} (public), "
                                                  "then press \"I posted it myself\". The video stays here until then.")

    def upload_gap(self) -> float:
        """The least time between two uploads to the same platform (the owner's setting, in hours; 0 = no spacing)."""
        try:
            return min(max(float(self.store.get_setting("upload_gap_hours", 0) or 0), 0.0), 24.0)
        except (TypeError, ValueError):
            return 0.0

    def spaced(self, platform, now, skip=None):
        """The first moment from now that is at least the gap away from every upload to this platform, sent or waiting. A video booked
        for tomorrow morning does not hold back one approved today."""
        gap = self.upload_gap()
        if not gap:
            return now
        times = [parse_iso(d["scheduled_at"]) for d in self.store.platform_deliveries(platform)
                 if d["id"] != skip and d["status"] in ("scheduled", "posted", "inbox") and d["scheduled_at"]]
        gap, at = timedelta(hours=gap), now
        for t in sorted(times):
            if t - gap < at < t + gap:
                at = t + gap
        return at

    def poster_for(self, platform):
        """TikTok goes through Buffer once the owner has connected it (it publishes with the caption); otherwise the usual desk."""
        if platform == "tiktok" and self.buffer is not None and self.buffer.connected():
            return self.buffer
        return self.video_posters.get(platform)

    @staticmethod
    def with_buffer(d) -> bool:
        return d["status"] == "inbox" and BUFFER_REF in (d["ref"] or "")

    def _check_buffer(self) -> int:
        """Videos handed to Buffer that TikTok did not have yet: posted once it does, failed if Buffer gives up."""
        sent, now = 0, self.clock()
        for d in self.store.platform_deliveries("tiktok"):
            if not self.with_buffer(d) or self.buffer is None or not self.buffer.connected():
                continue
            if d["id"] in self._asked and now - self._asked[d["id"]] < BUFFER_ASK_EVERY:
                continue
            post = self.store.get_post(d["post_id"])
            if post is None:
                continue
            self._asked[d["id"]] = now
            try:
                ref = self.buffer.check(d["ref"])
            except BufferGaveUp as exc:
                self.store.update_delivery(d["id"], status="failed", error=str(exc)[:300])
                self.store.log("postie", post["id"], str(exc)[:160], level="error")
                self._settle(post["id"])
                self._told(post, "tiktok", "failed", str(exc)[:200])
                continue
            except (PostError, OSError, ValueError, KeyError, requests.RequestException):
                continue      # offline or Buffer is busy: ask again on a later run
            if ref:
                self.store.update_delivery(d["id"], status="posted", posted_at=iso(now), ref=ref[:300], error="")
                self.store.log("postie", post["id"], "Buffer published it on TikTok")
                self._settle(post["id"])
                self._told(post, "tiktok", "posted", ref)
                sent += 1
            elif d["scheduled_at"] and now - parse_iso(d["scheduled_at"]) >= BUFFER_GIVE_UP:
                why = "Buffer has not published it yet: look at it in Buffer"
                if d["error"] != why:
                    self.store.update_delivery(d["id"], error=why)
                    self.store.log("postie", post["id"], why, level="error")
                    self._told(post, "tiktok", "stuck", why)
        return sent

    def can_post(self, platform) -> bool:
        """A live platform client posts only once its account is connected; the practice and webhook posters always can."""
        poster = self.poster_for(platform)
        if self.by_hand(platform):
            return True
        if poster is not None and hasattr(poster, "auth_url"):
            return self.store.get_connection(platform) is not None
        return True

    def _retry_video(self, post):
        now, post_now = self.clock(), self.post_on_approve()
        for d in self.store.deliveries_for(post["id"]):
            if d["status"] == "failed":
                cfg = self.brand.get("platforms", {}).get(d["platform"], {})
                slot = self.spaced(d["platform"], now, skip=d["id"]) if post_now else next_slot(now, self.store.platform_times(d["platform"]), cfg.get("slots", self.brand["slots"]),
                                                      cfg.get("daily_cap", self.brand["daily_cap"]), tz=self.tz())
                self.store.update_delivery(d["id"], status="scheduled", scheduled_at=iso(slot), error="")
        self.store.update_post(post["id"], status="scheduled", error="")
        self.store.log("clock", post["id"], "Trying the platforms that failed again now" if post_now else "Rescheduled the platforms that failed")
        self._hand_off(post["id"])
        if post_now:
            self._run(lambda _pid: self.tick(), post["id"])

    # ---- done: free the space a posted video takes, or remove a finished post altogether --------------------------------
    def _post_files(self, post_id):
        prefix = f"{int(post_id)}_"
        names = os.listdir(self.media_dir) if os.path.isdir(self.media_dir) else []
        return [os.path.join(self.media_dir, n) for n in names if n.startswith(prefix)]

    @staticmethod
    def _size(path):
        if os.path.isdir(path):
            return sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(path) for f in fs)
        return os.path.getsize(path) if os.path.exists(path) else 0

    def free_space(self, post_id) -> int:
        """A video that is posted everywhere keeps only its thumbnail and cover (and its links); the clip, the edit, the photos and
        the voice recordings are deleted. Returns the bytes freed."""
        post = self.store.get_post(post_id)
        if post is None or post["kind"] != "video" or post["status"] != "posted":
            return 0
        keep = {f"{int(post_id)}_thumb.jpg", f"{int(post_id)}_cover.jpg"}
        freed = 0
        for path in self._post_files(post_id):
            if os.path.basename(path) in keep:
                continue
            freed += self._size(path)
            shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)
        edit = dict(post["edit"] or {})
        edit["freed"] = True
        self.store.update_post(post_id, edit=edit)
        if freed:
            self.store.log("chief", post_id, f"Done: freed {freed / 1e6:.0f} MB (kept the thumbnail and the links)")
        return freed

    def remove_post(self, post_id) -> int:
        """Delete a finished post (done or rejected) and all of its files. Nothing on TikTok or YouTube is touched."""
        post = self._need(post_id, "posted", "rejected")
        freed = sum(self._size(p) for p in self._post_files(post_id))
        for path in self._post_files(post_id):
            shutil.rmtree(path, ignore_errors=True) if os.path.isdir(path) else os.remove(path)
        self.store.delete_post(post_id)
        self.store.log("chief", None, f'Removed "{post["title"][:50]}" from Agent HQ ({freed / 1e6:.0f} MB freed)')
        return freed

    # ---- 6. Postie delivers each platform when its time comes -------------------------------------------------------
    def paused_platforms(self):
        return self.store.get_setting("paused_platforms", {})

    def _deliver_videos(self) -> int:
        sent = 0
        paused = self.paused_platforms()
        now = self.clock()
        ahead = [d for d in self.store.platform_deliveries("youtube") if d["status"] == "scheduled" and d["scheduled_at"]
                 and self._bookable("youtube", parse_iso(d["scheduled_at"]), now)]
        for d in self.store.due_deliveries(now) + sorted(ahead, key=lambda d: d["scheduled_at"]):
            publish_at = d["scheduled_at"] if parse_iso(d["scheduled_at"]) > now else None
            post = self.store.get_post(d["post_id"])
            if post is None or post["status"] not in ("scheduled", "failed"):
                continue
            if not post["approved_at"]:  # never post something nobody approved
                self.store.update_delivery(d["id"], status="cancelled", error="Not approved")
                self.store.update_post(post["id"], status="blocked", error="Not approved")
                continue
            if d["platform"] in paused:
                continue  # the manager paused this platform: it waits, the owner resumes it
            if self.by_hand(d["platform"]):   # queued before "by hand" was switched on
                self._hand_off(post["id"])
                self._settle(post["id"])
                continue
            poster = self.poster_for(d["platform"])
            files = video_files(self.media_dir, post["id"])
            with self.board.working("postie", f"#{post['id']} to {PLATFORMS[d['platform']]}"):
                self.store.update_delivery(d["id"], attempts=d["attempts"] + 1)
                try:
                    if poster is None:
                        raise PostError("No poster is set up for this platform.")
                    ref = (poster.post(post, d["platform"], self.brand, files, publish_at=publish_at) if publish_at
                           else poster.post(post, d["platform"], self.brand, files))
                except (PostError, OSError, ValueError, KeyError, requests.RequestException) as exc:
                    self.store.update_delivery(d["id"], status="failed", error=str(exc)[:300])
                    self.store.log("postie", post["id"], f"Could not post to {PLATFORMS[d['platform']]}: {str(exc)[:120]}", level="error")
                    self._settle(post["id"])
                    self._told(post, d["platform"], "failed", str(exc)[:200])
                    continue
            if publish_at:     # on YouTube already, private until its time; _check_booked marks it posted afterwards
                self.store.update_delivery(d["id"], status="inbox", ref=ref[:300], error="")
                at = parse_iso(publish_at).astimezone(self.tz()).strftime("%a %b %d, %I:%M %p")
                self.store.log("postie", post["id"], f"Uploaded to YouTube, which publishes it on {at} by itself")
                self._settle(post["id"])
                self._told(post, d["platform"], "booked", at)
                sent += 1
                continue
            if BUFFER_REF in ref:  # Buffer has it; _check_buffer marks it posted once TikTok does
                self.store.update_delivery(d["id"], status="inbox", ref=ref[:300], error="")
                self.store.log("postie", post["id"], "Handed to Buffer, which is publishing it on TikTok")
                self._settle(post["id"])
                continue
            if INBOX_REF in ref:   # a TikTok draft: it is not on the profile until the owner posts it in the app
                self.store.update_delivery(d["id"], status="inbox", ref=ref[:300], error="")
                self.store.log("postie", post["id"], f"Sent to your {PLATFORMS[d['platform']]} inbox: open TikTok and post it, "
                                                     "then press \"I posted it myself\"")
                self._settle(post["id"])
                self._told(post, d["platform"], "inbox")
                continue
            self.store.update_delivery(d["id"], status="posted", posted_at=iso(self.clock()), ref=ref[:300], error="")
            self.store.log("postie", post["id"], f"Posted to {PLATFORMS[d['platform']]} ({ref.split(' ')[0][:60]})")
            self._settle(post["id"])
            self._told(post, d["platform"], "posted", ref)
            sent += 1
        return sent

    def _settle(self, post_id):
        """The post's status from its platforms: posted when all are, failed when any failed, else still scheduled."""
        ds = [d for d in self.store.deliveries_for(post_id) if d["status"] != "cancelled"]
        if ds and all(d["status"] == "posted" for d in ds):
            self.store.update_post(post_id, status="posted", posted_at=iso(self.clock()), error="")
            self.free_space(post_id)
        elif any(d["status"] == "inbox" for d in ds) and not any(d["status"] == "failed" for d in ds):
            if post_status := self.store.get_post(post_id):
                if post_status["status"] != "scheduled":
                    self.store.update_post(post_id, status="scheduled", error="")
        elif any(d["status"] == "failed" for d in ds):
            failed = [f"{PLATFORMS[d['platform']]}: {d['error']}" for d in ds if d["status"] == "failed"]
            self.store.update_post(post_id, status="failed", error="; ".join(failed)[:300])

    # ---- for the manager ---------------------------------------------------------------------------------------------
    def requeue(self, post_id) -> str:
        """Start an abandoned post again from where it can be started. Returns what was done, for the log."""
        post = self.store.get_post(post_id)
        self.store.update_post(post_id, requeues=post["requeues"] + 1, error="")
        if post["kind"] == "video":
            if not video_files(self.media_dir, post_id)["source"] and post["edit"].get("montage"):
                self._run(self._make_montage, post_id)
                return "restarted it from the photos"
            if not video_files(self.media_dir, post_id)["source"]:
                self.store.update_post(post_id, status="blocked", error="The original clip is missing: upload it again.")
                return "the clip is missing, so it waits for you"
            self._run(self._produce_video, post_id, not post["seo"])
            return "restarted it from the edit"
        if post["has_media"]:
            self._run(self._draft_and_review, post_id)
            return "restarted it from the caption"
        self.store.update_post(post_id, status="blocked", error="The photo was not kept when the app stopped: upload it again.")
        return "the photo is gone, so it waits for you"
