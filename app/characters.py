"""The character library: a name, a description and (if wanted) a picture, kept per brand so a character looks the same in every video.

The description goes into every picture prompt; the picture is the reference when Agent HQ draws here."""
import io
import json
import os
import secrets
import threading

from PIL import Image, UnidentifiedImageError

MAX_CHARACTERS = 30
MAX_PICTURE = 15 * 1024 * 1024


class Cast:
    def __init__(self, data_dir: str):
        self.folder = os.path.join(data_dir, "characters")
        self._lock = threading.Lock()

    def _index(self):
        try:
            with open(os.path.join(self.folder, "index.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    def _save(self, entries):
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, "index.json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)

    def list(self):
        return self._index()

    def add(self, name, look, picture: bytes = None) -> dict:
        name = " ".join(str(name or "").split())[:40]
        look = " ".join(str(look or "").split())[:300]
        if not name or not look:
            raise ValueError("A character needs a name and a description.")
        image = None
        if picture:
            if len(picture) > MAX_PICTURE:
                raise ValueError("That picture is too large (15 MB at most).")
            try:
                image = Image.open(io.BytesIO(picture)).convert("RGB")
                image.thumbnail((1024, 1024), Image.LANCZOS)
            except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
                raise ValueError("That file is not a picture I can read.") from None
        with self._lock:
            entries = self._index()
            same = next((c for c in entries if c["name"].lower() == name.lower()), None)
            if not same and len(entries) >= MAX_CHARACTERS:
                raise ValueError(f"The library holds {MAX_CHARACTERS} characters: remove one first.")
            entry = {"id": same["id"] if same else secrets.token_hex(6), "name": name, "look": look,
                     "picture": bool(image) or bool(same and same["picture"])}
            if image:
                os.makedirs(self.folder, exist_ok=True)
                image.save(os.path.join(self.folder, f"{entry['id']}.jpg"), "JPEG", quality=90)
            self._save([c for c in entries if c["id"] != entry["id"]] + [entry])
        return entry

    def picture_path(self, character_id: str):
        entry = next((c for c in self._index() if c["id"] == character_id and c["picture"]), None)
        return os.path.join(self.folder, f"{entry['id']}.jpg") if entry else None

    def remove(self, character_id: str) -> bool:
        with self._lock:
            entries = self._index()
            entry = next((c for c in entries if c["id"] == character_id), None)
            if not entry:
                return False
            self._save([c for c in entries if c is not entry])
            try:
                os.remove(os.path.join(self.folder, f"{entry['id']}.jpg"))
            except OSError:
                pass
        return True
