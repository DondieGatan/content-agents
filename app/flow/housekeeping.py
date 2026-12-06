"""Finishing, retrying and removing posts, freeing the disk space of finished videos, and restarting abandoned work."""
import os
import shutil

from ..platforms import PLATFORMS
from ..scheduler import next_slot
from ..store import iso
from .common import WorkflowError, video_files


class Housekeeping:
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
