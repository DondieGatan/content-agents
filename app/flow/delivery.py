"""Getting an approved post out: the posting timer, publish times, YouTube booking, Buffer, spacing, retries and what is told to the owner about each upload. Only a post a person approved is ever sent."""
import requests

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from .. import timezones, trace
from ..buffer import BUFFER_PREFIX, BufferGaveUp, SERVICES
from ..platforms import BOOKED_REF, HELD_REF, INBOX_REF, PLATFORMS, STUDIO_REF
from ..poster import PostError
from ..scheduler import next_slot
from ..store import iso, parse_iso
from .common import BOOKED_ASK_EVERY, BOOKED_CHECK, BOOKED_GIVE_UP, BOOK_AHEAD, BUFFER_ASK_EVERY, BUFFER_GIVE_UP, WorkflowError, video_files


class Delivery:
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
            self._settle_stale()
        finally:
            self._tick_lock.release()
        return sent

    def mark_posted(self, post_id, links=None):
        """The owner posted it by hand (in TikTok or YouTube's own app): stop the schedule and record where it went.
        Only a link to the right site is kept; nothing is sent anywhere."""
        post = self._need(post_id, "scheduled", "failed", "ready_for_approval", "blocked")
        links = links if isinstance(links, dict) else {}
        hosts = {"tiktok": ("tiktok.com",), "youtube": ("youtube.com", "youtu.be"), "facebook": ("facebook.com", "fb.watch", "fb.com")}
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

    def upload_now(self, post_id, platforms=None) -> dict:
        """The owner said "upload it": send this video right now to the platforms they named (all of its own when they named none).
        Saying so also approves a video that was waiting. A platform they did not name is never sent by this: on a video approved
        here it is held until they say so. A video YouTube already holds for later is made public instead.
        Returns {"sending": [names], "published": [names made public at once], "notes": [why a platform was not sent]}."""
        if not self._tick_lock.acquire(timeout=30):     # an upload in flight could book it on YouTube behind our back
            raise WorkflowError("An upload is running right now. Try again in a minute.")
        try:
            result, run = self._upload_now(post_id, platforms)
        finally:
            self._tick_lock.release()
        if run:
            self._run(lambda _pid: self.tick(), post_id)
        return result

    def _upload_now(self, post_id, platforms):
        """upload_now while holding the posting lock: returns (what to tell the owner, whether the posting timer has work)."""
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
        send, release, notes = [], [], []
        for p in wanted:
            d, name = have.get(p), PLATFORMS[p]
            if d and d["status"] == "posted":
                notes.append(f"{name}: already posted")
            elif d and self.booked(d):
                release.append(d)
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
        released = [name for d in release if (name := self._release_booked(post, d, notes))]
        if not send:
            if released:
                self._settle(post_id)
            return {"sending": [], "published": released, "notes": notes}, False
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
        return {"sending": [PLATFORMS[p] for p in send], "published": released, "notes": notes}, True

    def _release_booked(self, post, d, notes):
        """Makes the copy YouTube holds for later public now. Returns the platform's name, or None with the reason in notes."""
        name, video_id = PLATFORMS[d["platform"]], self._video_id(d)
        try:
            self.video_posters["youtube"].publish_now(video_id)
        except (PostError, OSError, ValueError, KeyError, requests.RequestException) as exc:
            at = parse_iso(d["scheduled_at"]).astimezone(self.tz()).strftime("%a %b %d, %I:%M %p")
            notes.append(f"{name}: already uploaded, but I could not publish it now ({str(exc)[:150]}). Its time on YouTube is still {at}")
            return None
        now, ref = iso(self.clock()), f"youtube:{video_id} public"
        self.store.update_delivery(d["id"], status="posted", scheduled_at=now, posted_at=now, ref=ref, error="")
        self.store.log("postie", post["id"], f"You said upload: made it public on {name} now ({ref.split(' ')[0]})")
        self._told(post, d["platform"], "posted", ref)
        return name

    def _told(self, post, platform, outcome, detail=""):
        for hook in self.delivery_hooks:
            try:
                hook(post, platform, outcome, detail)
            except Exception:      # telling someone must never stop the posting
                trace.note("delivery hook")

    def set_publish_at(self, post_id, when, now_first=()):
        """A time the owner asked for ("6 am"): approving then books the video for that moment instead of sending it at once.
        None takes the time off again. Platforms named in now_first do not wait for that time: they go up on approval."""
        post = self._need(post_id, "ready_for_approval", "blocked")
        if post["kind"] != "video":
            raise WorkflowError("Only videos can be given a publish time this way.")
        if when and when <= self.clock():
            raise WorkflowError("That time has already passed.")
        edit = dict(post["edit"] or {})
        edit.pop("publish_at", None)
        edit.pop("now_first", None)
        if when:
            edit["publish_at"] = iso(when)
            if now_first:
                edit["now_first"] = list(now_first)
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
        first_now = (post.get("edit") or {}).get("now_first") or [] if asked else []
        left_out = [p for p in post["platforms"] if not self.can_post(p)]
        if len(left_out) == len(post["platforms"]):
            raise WorkflowError("None of this post's platforms is connected yet. Connect one under Platforms, or post it by hand and "
                                "press \"I posted it myself\".")
        with self.board.working("clock", f"Slotting #{post_id}"):
            for p in post["platforms"]:
                if p in left_out:
                    continue
                cfg = self.brand.get("platforms", {}).get(p, {})
                slot = now if p in first_now else asked or (self.spaced(p, now) if post_now else next_slot(
                    now, self.store.platform_times(p), cfg.get("slots", self.brand["slots"]), cfg.get("daily_cap", self.brand["daily_cap"]),
                    tz=self.tz()))
                self.store.add_delivery(post_id, p, iso(slot))
                slots.append((p, slot))
        first = min(s for _, s in slots)
        self.store.update_post(post_id, status="scheduled", approved_at=iso(now), scheduled_at=iso(first), error="")
        tz = self.tz()
        if asked:
            right_away = [PLATFORMS[p] for p, s in slots if s <= now]
            self.store.log("clock", post_id, (f"Uploading now to {', '.join(right_away)}; the rest is s" if right_away else "S")
                           + f"cheduled for {asked.astimezone(tz).strftime('%a %b %d, %I:%M %p')} "
                           + f"({timezones.short_label(self.zone_name())} time), the time you asked for")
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
        if post_now or first_now:
            self._run(lambda _pid: self.tick(), post_id)     # Postie sends it now (the tick lock keeps it from going out twice)

    def post_on_approve(self) -> bool:
        return bool(self.store.get_setting("post_on_approve", False))

    def tiktok_by_hand(self) -> bool:
        """TikTok only lets a reviewed app post publicly, and it does not review personal tools: with this on, Agent HQ sends nothing
        to TikTok and keeps the video and its time for the owner to schedule in TikTok Studio on the web."""
        return bool(self.store.get_setting("tiktok_by_hand", False))

    def by_hand(self, platform) -> bool:
        return platform == "tiktok" and self.tiktok_by_hand()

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
        if platform == "tiktok" and self.buffer is not None and self.buffer.has("tiktok"):
            return self.buffer
        return self.video_posters.get(platform)

    @staticmethod
    def with_buffer(d) -> bool:
        return d["status"] == "inbox" and BUFFER_PREFIX in (d["ref"] or "")

    def _check_buffer(self) -> int:
        """Videos handed to Buffer that TikTok or Facebook did not have yet: posted once they do, failed if Buffer gives up."""
        sent, now = 0, self.clock()
        mine = [d for service in SERVICES for d in self.store.platform_deliveries(service)]
        for d in mine:
            if not self.with_buffer(d) or self.buffer is None or not self.buffer.connected():
                continue
            name = PLATFORMS[d["platform"]]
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
                self._told(post, d["platform"], "failed", str(exc)[:200])
                continue
            except (PostError, OSError, ValueError, KeyError, requests.RequestException):
                continue      # offline or Buffer is busy: ask again on a later run
            if ref:
                self.store.update_delivery(d["id"], status="posted", posted_at=iso(now), ref=ref[:300], error="")
                self.store.log("postie", post["id"], f"Buffer published it on {name}")
                self._settle(post["id"])
                self._told(post, d["platform"], "posted", ref)
                sent += 1
            elif d["scheduled_at"] and now - parse_iso(d["scheduled_at"]) >= BUFFER_GIVE_UP:
                why = "Buffer has not published it yet: look at it in Buffer"
                if d["error"] != why:
                    self.store.update_delivery(d["id"], error=why)
                    self.store.log("postie", post["id"], why, level="error")
                    self._told(post, d["platform"], "stuck", why)
        return sent

    def can_post(self, platform) -> bool:
        """A live platform client posts only once its account is connected; the practice and webhook posters always can."""
        poster = self.poster_for(platform)
        if self.by_hand(platform):
            return True
        if poster is not None and hasattr(poster, "auth_url"):
            return self.store.get_connection(platform) is not None
        if poster is not None and hasattr(poster, "ready"):      # a platform that goes through Buffer (Facebook)
            return bool(poster.ready())
        return True

    def move_delivery(self, post_id, platform, when) -> bool:
        """A new time for a platform that has not been sent yet. False when it is already out or already handed on."""
        d = next((d for d in self.store.deliveries_for(post_id) if d["platform"] == platform), None)
        if d is None or d["status"] != "scheduled" or when <= self.clock():
            return False
        if parse_iso(d["scheduled_at"]) != when:
            self.store.update_delivery(d["id"], scheduled_at=iso(when))
            self.store.log("clock", post_id, f"{PLATFORMS[platform]} moved to {when.astimezone(self.tz()).strftime('%a %b %d, %I:%M %p')}")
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
            if BUFFER_PREFIX in ref:  # Buffer has it; _check_buffer marks it posted once the platform does
                self.store.update_delivery(d["id"], status="inbox", ref=ref[:300], error="")
                self.store.log("postie", post["id"], f"Handed to Buffer, which is publishing it on {PLATFORMS[d['platform']]}")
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

    def _settle_stale(self):
        """A video still labelled "scheduled" although every platform has posted (an update that was missed: part 8 stayed so for days)
        is marked posted, so the Coming up list and the daily cap are right."""
        for post in self.store.posts_in(("scheduled",)):
            if post["kind"] != "video":
                continue
            ds = [d for d in self.store.deliveries_for(post["id"]) if d["status"] != "cancelled"]
            if ds and all(d["status"] == "posted" for d in ds):
                self._settle(post["id"])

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

    def paused_platforms(self):
        return self.store.get_setting("paused_platforms", {})
