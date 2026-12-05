"""Picture videos: an image model makes the pictures, Agent HQ brings them to life and syncs them to the voice.

Each scene is one generated picture (a 3D-cartoon style image, the same characters in every scene). Agent HQ then animates it on
this computer: a slow camera move, the character breathing and bouncing with the loudness of the voice, a mouth that opens and
closes with the words, sparkles. The voice, captions, music, checks and approval are the same as every other video.

The pictures come from Cloudflare Workers AI (FLUX.2 klein) when its keys are saved: its free plan has a daily allowance, and
nothing falls through to a paid service. Without those keys Gemini is asked, whose image models are not part of Google's free tier
(the limit is 0 until billing is switched on for the project behind the key). When neither can make pictures, Agent HQ tells the
story in the 3D studio, so a request never fails: see Pipeline._make_animation."""
import base64
import io
import json
import math
import os
import random
import re
import subprocess
import time

import cv2
import numpy as np
import requests
from PIL import Image

from . import media, music
from .montage import FPS, H, W
from .studio3d import MEDICAL
from .toon import NAME, clean_say

IMAGE_MODELS = ("gemini-2.5-flash-image", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image")
VISION_MODEL = "gemini-2.5-flash"
API = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
CAMERAS = ("push_in", "pull_out", "pan_left", "pan_right", "drift")
EFFECTS = ("none", "sparkle", "dust", "glow")
MIN_SCENES, MAX_SCENES = 3, 16
STYLE = ("Pixar-style 3D animated film still, cute expressive cartoon characters with big shiny eyes, soft cinematic lighting, "
         "vibrant colours, highly detailed, vertical 9:16 composition, no text, no watermark")
BAD_PROMPT = re.compile(r"\b(nude|naked|gore|blood|weapon|gun|knife|violence|celebrity|real person|logo|brand)\b", re.I)


class ImageUnavailable(Exception):
    """No picture can be made right now (no key, not on the free plan, the day's allowance used up, or the service is down)."""


def check_plan(raw, brand):
    """Keep only what a picture video can use. Returns a clean plan, or None."""
    if not isinstance(raw, dict):
        return None
    title = " ".join(str(raw.get("title") or "").split())[:70]
    cast = []
    for i, c in enumerate((raw.get("characters") or [])[:4]):
        if not isinstance(c, dict):
            continue
        name = NAME.sub("", str(c.get("name") or "")).strip()[:20] or f"Buddy {i + 1}"
        look = " ".join(str(c.get("look") or c.get("description") or "").split())[:300]
        if look and not BAD_PROMPT.search(look):
            cast.append({"name": name, "look": look, "kind": re.sub(r"[^a-z ]", "", str(c.get("kind") or "").lower())[:20]})
    if not title or not cast:
        return None
    names = {c["name"].lower(): i for i, c in enumerate(cast)}
    scenes = []
    for s in (raw.get("scenes") or [])[:MAX_SCENES]:
        if not isinstance(s, dict):
            continue
        say = clean_say(s.get("say"), brand)
        prompt = " ".join(str(s.get("image") or s.get("image_prompt") or "").split())[:500]
        if not say or MEDICAL.search(say) or not prompt or BAD_PROMPT.search(prompt):
            return None
        speaker = s.get("speaker")
        speaker = names.get(str(speaker).strip().lower(), -1) if not isinstance(speaker, int) else (speaker if 0 <= speaker < len(cast) else -1)
        cam = str(s.get("camera") or "").strip().lower().replace(" ", "_")
        eff = str(s.get("effect") or "").strip().lower()
        scenes.append({"say": say, "image": prompt, "speaker": speaker, "camera": cam if cam in CAMERAS else CAMERAS[len(scenes) % 2],
                       "effect": eff if eff in EFFECTS else "sparkle"})
    if not MIN_SCENES <= len(scenes) <= MAX_SCENES:
        return None
    words = sum(len(s["say"].split()) for s in scenes)
    if not 20 <= words <= 480:
        return None
    return {"title": title, "brief": " ".join(str(raw.get("brief") or "").split())[:240] or title,
            "mood": str(raw.get("mood") or "upbeat") if str(raw.get("mood") or "upbeat") in music.MOODS else "upbeat",
            "characters": cast, "scenes": scenes, "engine": "pictures"}


def to_3d_plan(plan, brand):
    """The same story for the 3D studio (used when Gemini cannot make pictures): each character becomes the 3D figure its description
    names (a broccoli, a carrot, a strawberry...), else a friendly blob; the places are guessed from the picture prompts."""
    from . import studio3d
    kinds = [k for k in studio3d.KINDS if k not in ("blob", "robot")] + ["robot", "blob"]
    cast = []
    for c in plan["characters"][:3]:
        text = f"{c['name']} {c.get('kind', '')} {c['look']}".lower().replace("green apple", "green_apple")
        kind = next((k for k in kinds if k.replace("_", " ") in text or k.replace("_", "") in text), "blob")
        cast.append({"name": c["name"], "kind": kind})
    allp = " ".join(s["image"] for s in plan["scenes"]).lower()
    setting = ("gut" if re.search(r"\b(gut|stomach|intestin\w*|tummy|digest\w*)\b", allp) else "garden" if re.search(r"\b(garden|farm|field)\b", allp)
               else "beach" if "beach" in allp else "space" if "space" in allp else "kitchen")
    scenes = []
    for i, s in enumerate(plan["scenes"]):
        who = s["speaker"] if s["speaker"] >= 0 else 0
        who = min(who, len(cast) - 1)
        others = [{"who": j, "action": "wave" if j % 2 else "cheer", "face": "happy"} for j in range(len(cast)) if j != who][:2]
        scenes.append({"say": s["say"], "setting": setting, "camera": ("closeup", "push_in", "wide", "orbit")[i % 4] if not others else
                       ("push_in", "wide")[i % 2], "effect": s["effect"] if s["effect"] in studio3d.EFFECTS else "sparkle",
                       "actors": [{"who": who, "action": "talk", "face": "happy"}, *others], "speaker": who})
    return studio3d.check_plan({"title": plan["title"], "brief": plan["brief"], "mood": plan["mood"], "characters": cast, "scenes": scenes}, brand)


def scene_prompt(plan, index):
    """The full picture prompt: the style, the characters' looks (so they stay the same), then what this scene shows."""
    cast = "; ".join(f"{c['name']}: {c['look']}" for c in plan["characters"])
    return f"{STYLE}. Characters: {cast}. Scene: {plan['scenes'][index]['image']}"


def sheet_prompt(plan):
    """The character sheet: everyone standing on an empty background. As the reference it carries the looks without a scene's poses."""
    cast = "; ".join(f"({i + 1}) {c['name']}: {c['look']}" for i, c in enumerate(plan["characters"]))
    style = STYLE.replace("vertical 9:16 composition, ", "")
    return (f"{style}. Character reference sheet: exactly {len(plan['characters'])} full-body character(s) standing side by side in one "
            f"straight row, front view, arms relaxed, plain empty light grey background, no props, no scenery. Characters: {cast}")


def _post(model, parts, key, json_mode=False, timeout=180):
    body = {"contents": [{"parts": parts}], "generationConfig": ({"responseMimeType": "application/json", "temperature": 0.2} if json_mode
                                                                  else {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}})}
    return requests.post(API.format(model), headers={"x-goog-api-key": key}, json=body, timeout=timeout)


# ---- Cloudflare Workers AI --------------------------------------------------------------------------------------------------
CF_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
CF_API = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/" + CF_MODEL
CF_SIZE = (768, 1344)       # upright 9:16 (both sides in the model's 256-1920 range)
CF_REF = 511                # a reference picture must be smaller than 512x512


def clean_cloudflare_keys(account="", token=""):
    """The pasted account ID and API token without stray spaces. Raises ValueError for something that cannot be one."""
    account, token = (re.sub(r"[^\x21-\x7e]", "", str(x or "")) for x in (account, token))
    if account and not re.fullmatch(r"[0-9a-fA-F]{32}", account):
        raise ValueError("The Account ID is the 32 letters and digits Cloudflare shows on the Workers AI page.")
    if token and not re.fullmatch(r"[A-Za-z0-9_\-.]{30,200}", token):
        raise ValueError("That does not look like a Cloudflare API token.")
    return account, token


def cloudflare_keys(accounts=None):
    """(account ID, token): what the admin saved on the Account page, else CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN."""
    saved = (accounts.get("cf_keys", {}) if accounts else None) or {}
    return (saved.get("account") or os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""),
            saved.get("token") or os.environ.get("CLOUDFLARE_API_TOKEN", ""))


def _small(picture: bytes) -> bytes:
    img = Image.open(io.BytesIO(picture)).convert("RGB")
    img.thumbnail((CF_REF, CF_REF), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def cloudflare_image(account, token, prompt, reference=None, size=CF_SIZE, http=requests, wait=3.0) -> bytes:
    """One picture from FLUX.2 klein. Raises ImageUnavailable with a message the owner can act on (never the token)."""
    parts = {"prompt": (None, prompt[:2000]), "width": (None, str(size[0])), "height": (None, str(size[1]))}
    if reference:
        parts["input_image_0"] = ("reference.png", _small(reference), "image/png")
    for attempt in range(2):
        try:
            r = http.post(CF_API.format(account), headers={"Authorization": f"Bearer {token}"}, files=parts, timeout=180)
        except requests.RequestException as exc:
            raise ImageUnavailable(f"Cloudflare could not be reached ({type(exc).__name__})") from None
        try:
            data = r.json()
        except ValueError:
            data = {}
        if r.status_code == 200:
            blob = (data.get("result") or {}).get("image") or data.get("image")
            if blob:
                return base64.b64decode(blob)
            raise ImageUnavailable("Cloudflare sent no picture")
        errors = [e for e in data.get("errors") or [] if isinstance(e, dict)]
        codes = {e.get("code") for e in errors}
        said = " ".join(str(e.get("message", "")) for e in errors)[:160]
        if 3036 in codes or "daily free allocation" in said:
            raise ImageUnavailable("Cloudflare's free pictures for today are used up (they come back at midnight UTC)")
        if r.status_code in (401, 403):
            raise ImageUnavailable("Cloudflare refused the token: check the Account ID and the token's Workers AI permission")
        if attempt == 0 and (r.status_code >= 500 or r.status_code == 429 or "flagged" in said):    # busy or a false alarm: once more
            time.sleep(wait)
            continue
        raise ImageUnavailable(f"Cloudflare answered {r.status_code}" + (f": {said}" if said else ""))


class Pictures:
    def __init__(self, api_key="", generate=None, locate=None, cloudflare=None, http=None):
        """cloudflare: returns (account ID, token), asked at every use so keys saved a moment ago count."""
        self.api_key, self._generate, self._locate = api_key, generate, locate
        self._cloudflare, self._http = cloudflare, http or requests

    def cloud_keys(self):
        account, token = self._cloudflare() if self._cloudflare else ("", "")
        return (account, token) if account and token else None

    @property
    def available(self):
        return bool(self._generate or self.cloud_keys() or self.api_key)

    def free(self, prompt, reference=None, sheet=False) -> bytes:
        """One upright picture from Cloudflare's free allowance, or ImageUnavailable: this never asks Gemini, which could cost."""
        keys = self.cloud_keys()
        if not keys:
            raise ImageUnavailable("Save your Cloudflare Account ID and token on the Account page to make pictures here")
        keep = ""
        if reference:
            keep = (" The character is the one in image 0: keep their look, not their pose or background." if sheet
                    else " Keep exactly the same characters and art style as image 0.")
        return cloudflare_image(*keys, prompt + keep, reference, http=self._http)

    def image(self, prompt, reference=None, sheet=False, wide=False) -> bytes:
        """One picture (PNG/JPEG bytes). With `reference`, its characters and style are kept; `sheet` says the reference is a character
        sheet, so only the designs are taken from it. `wide` asks for a landscape picture. Raises ImageUnavailable."""
        keep = ""
        if reference:
            keep = (" Take only the character designs from image 0, not their pose, positions or background." if sheet
                    else " Keep exactly the same characters and art style as image 0.")
        if self._generate:
            return self._generate(prompt, reference)
        keys = self.cloud_keys()
        if keys:                      # never on to Gemini from here: with billing on, that would cost money unasked
            return cloudflare_image(*keys, prompt + keep, reference, size=CF_SIZE[::-1] if wide else CF_SIZE, http=self._http)
        if not self.api_key:
            raise ImageUnavailable("no Gemini key")
        parts = [{"text": prompt + keep.replace("image 0", "the reference picture")}]
        if reference:
            parts.insert(0, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(reference).decode()}})
        why = ""
        for model in IMAGE_MODELS:
            try:
                r = _post(model, parts, self.api_key)
            except requests.RequestException as exc:
                why = f"network: {type(exc).__name__}"
                continue
            if r.status_code == 429:
                why = "Gemini image generation is not on the free plan for this key (or its quota is used up)"
                continue
            if r.status_code != 200:
                why = f"{model}: {r.status_code}"
                continue
            for p in (r.json().get("candidates") or [{}])[0].get("content", {}).get("parts", []):
                blob = p.get("inlineData") or p.get("inline_data")
                if blob and blob.get("data"):
                    return base64.b64decode(blob["data"])
            why = f"{model} sent no picture"
        raise ImageUnavailable(why or "no image model answered")

    def mouth(self, image_bytes, speaker_look="") -> dict:
        """Where the speaking character's mouth is: {"x", "y", "w"} as fractions of the picture, or None."""
        if self._locate:
            return self._locate(image_bytes, speaker_look)
        if not self.api_key:
            return None
        ask = ("Find the mouth of the main talking character" + (f" ({speaker_look[:120]})" if speaker_look else "") +
               " in this picture. Answer JSON only: {\"x\": centre of the mouth, \"y\": centre of the mouth, \"w\": mouth width, "
               "\"found\": true/false}, all as fractions of the picture width/height between 0 and 1.")
        try:
            r = _post(VISION_MODEL, [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(image_bytes).decode()}}, {"text": ask}],
                      self.api_key, json_mode=True, timeout=60)
            if r.status_code != 200:
                return None
            data = json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except (requests.RequestException, KeyError, IndexError, ValueError, TypeError):
            return None
        if not data.get("found") or not all(isinstance(data.get(k), (int, float)) for k in ("x", "y", "w")):
            return None
        x, y, w = float(data["x"]), float(data["y"]), float(data["w"])
        return {"x": x, "y": y, "w": w} if 0.05 < x < 0.95 and 0.05 < y < 0.95 and 0.01 < w < 0.4 else None


# ---- bringing a picture to life --------------------------------------------------------------------------------------------
def _cover(img: Image.Image):
    """The picture filling 1080x1920 (cropped, not stretched), a little oversize so the camera has room to move."""
    iw, ih = img.size
    scale = max(W / iw, H / ih) * 1.16
    big = img.convert("RGB").resize((int(iw * scale), int(ih * scale)), Image.LANCZOS)
    return np.asarray(big), scale


def _ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def frames(image_bytes, seconds, env, camera="push_in", effect="sparkle", mouth=None, seed=1):
    """Yield every frame (RGB arrays) of one animated picture. env: the voice's loudness (0..1) per frame."""
    img = Image.open(io.BytesIO(image_bytes))
    big, scale = _cover(img)
    bh, bw = big.shape[:2]
    n = max(1, int(round(seconds * FPS)))
    rnd = random.Random(seed)
    sparks = [(rnd.uniform(0.05, 0.95), rnd.uniform(0.1, 0.9), rnd.uniform(0, 6.28), rnd.uniform(0.6, 1.4)) for _ in range(34)]
    # where the character lives in the big picture (the bounce pivots there): the mouth, or the middle of the lower half
    px, py = ((mouth["x"], mouth["y"]) if mouth else (0.5, 0.58))
    pivot = (px * bw, py * bh)
    for f in range(n):
        t = f / FPS
        u = f / max(n - 1, 1)
        loud = env[f] if f < len(env) else 0.0
        z = {"push_in": 1.0 + 0.10 * _ease(u), "pull_out": 1.10 - 0.10 * _ease(u)}.get(camera, 1.05)
        dx = {"pan_left": 60 * (1 - 2 * _ease(u)), "pan_right": -60 * (1 - 2 * _ease(u))}.get(camera, 22 * math.sin(t * 0.9))
        dy = 14 * math.sin(t * 0.7 + 1.0)
        pulse = 1.0 + 0.016 * loud + 0.006 * math.sin(2 * math.pi * 0.9 * t)          # breathing, and a beat with every word
        bounce = -9 * loud
        ang = math.radians(0.35 * math.sin(2 * math.pi * 0.6 * t))                     # a tiny sway
        rot = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        a_mat = z * pulse * rot                                                         # picture -> screen: camera zoom and character pulse
        piv = np.array(pivot)
        t_vec = np.array([W / 2 + dx, H / 2 + dy]) + z * (piv - pulse * rot @ piv + np.array([0, bounce]) - np.array([bw / 2, bh / 2]))
        m = np.hstack([a_mat, t_vec[:, None]]).astype(np.float32)
        frame = cv2.warpAffine(big, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if mouth and loud > 0.08:
            mx, my = (a_mat @ piv + t_vec).astype(int)
            half_w = max(8, int(mouth["w"] * bw * z * pulse * 0.5))
            half_h = max(3, int(half_w * (0.12 + 0.55 * loud)))
            cv2.ellipse(frame, (mx, my), (half_w, half_h), 0, 0, 360, (62, 14, 22), -1, cv2.LINE_AA)
            cv2.ellipse(frame, (mx, my + half_h // 3), (int(half_w * 0.6), max(2, half_h // 2)), 0, 0, 180, (200, 80, 96), -1, cv2.LINE_AA)
            cv2.ellipse(frame, (mx, my), (half_w, half_h), 0, 0, 360, (36, 8, 14), max(2, half_w // 14), cv2.LINE_AA)
        if effect in ("sparkle", "dust"):
            for sx, sy, ph, sp in sparks:
                a = max(0.0, math.sin(t * 2.5 * sp + ph))
                if a < 0.15:
                    continue
                x = int((sx + 0.02 * math.sin(t * sp + ph)) * W)
                y = int(((sy - 0.05 * t * sp) % 1.0) * H)
                r = int((4 if effect == "dust" else 6) + 7 * a)
                col = (255, 244, 200)
                if effect == "sparkle":
                    cv2.line(frame, (x - r, y), (x + r, y), col, 2, cv2.LINE_AA)
                    cv2.line(frame, (x, y - r), (x, y + r), col, 2, cv2.LINE_AA)
                cv2.circle(frame, (x, y), max(2, r // 3), col, -1, cv2.LINE_AA)
        elif effect == "glow":
            frame = cv2.addWeighted(frame, 1.0, cv2.GaussianBlur(frame, (0, 0), 38), 0.28 + 0.1 * math.sin(t * 2), 0)
        yield frame


def render_scene(image_bytes, seconds, out_path, env, camera="push_in", effect="sparkle", mouth=None, seed=1):
    """Animate one picture into a silent 1080x1920 mp4 of exactly `seconds`."""
    cmd = [media.ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-y", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for fr in frames(image_bytes, seconds, env, camera, effect, mouth, seed):
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        if proc.wait(timeout=600) != 0:
            raise RuntimeError("Could not encode the picture animation: " + err.strip()[-160:])
    except BaseException:
        proc.kill()
        raise
    return out_path
