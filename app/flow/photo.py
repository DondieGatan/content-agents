"""Photo posts: the photo is cropped (Reel), a caption written (Quill) and checked (Judge)."""
from .. import editor
from ..review import review
from .common import MAX_AUTO_FIXES, WRITTEN_BY


class PhotoFlow:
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
