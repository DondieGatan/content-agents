"""Video posts: cutting or making the video (Splice, Montage, Toon, Echo), listening (Proof), the thumbnail (Frame), the TikTok and YouTube text (Scout) and Judge's check."""
import hashlib
import json
import os
import secrets

from .. import edit_review, engage, media, montage, music, pictures, prompts, puppet, studio3d, thumbnail, toon, transcribe, video_editor
from ..platforms import PLATFORMS
from ..seo import review_seo
from ..translator import TranslateError
from ..voiceover import DEFAULT_VOICE, LANGUAGES, TONES, tone_speed
from .common import MAX_AUTO_FIXES, MAX_EDIT_FIXES, WRITTEN_BY, WorkflowError, video_files


class VideoFlow:
    # ==== videos ===================================================================================================
    def submit_video(self, title: str, brief: str, data: bytes, platforms, settings=None) -> int:
        title, brief = (title or "").strip()[:120], (brief or "").strip()[:600]
        if not title:
            raise ValueError("A title is required.")
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok, YouTube or Facebook.")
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

    def submit_montage(self, title: str, brief: str, images: list, texts, platforms, sound: str = "beat", narration=None,
                       captions: str = "lines", voice: str = "", tone: str = "normal", origin: dict = None, keep: dict = None) -> int:
        title, brief = (title or "").strip()[:120], (brief or "").strip()[:600]
        if not title:
            raise ValueError("A title is required.")
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok, YouTube or Facebook.")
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

    def submit_animation(self, title: str, brief: str, plan: dict, platforms, sound: str = "auto", captions: str = "words",
                         voice: str = "", tone: str = "normal", origin: dict = None) -> int:
        """A narrated cartoon from an animation plan: 2D by Toon (app/toon.py), or 3D by Blender when plan["engine"] is "3d"
        (app/studio3d.py). Everything is made on this computer: no photos, no paid service."""
        engine = plan.get("engine") if isinstance(plan, dict) and plan.get("engine") in ("3d", "pictures", "puppets") else "toon"
        if engine == "3d" and not studio3d.available():
            raise ValueError("3D needs Blender (free): install it from blender.org or with: winget install BlenderFoundation.Blender")
        plan = {"3d": studio3d.check_plan, "pictures": pictures.check_plan, "puppets": puppet.check_plan}.get(engine, toon.check_plan)(plan, self.brand)
        if plan is None:
            raise ValueError("That animation plan cannot be made: it needs a title, 1 to 3 characters and 3 to 10 scenes with lines "
                             "that follow the channel's rules.")
        title, brief = (title or plan["title"]).strip()[:120], (brief or plan["brief"]).strip()[:600]
        platforms = [p for p in PLATFORMS if p in set(platforms or [])]
        if not platforms:
            raise ValueError("Choose at least one platform: TikTok, YouTube or Facebook.")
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
        self.store.log("toon", post_id, f'New {"3D " if engine == "3d" else "picture " if engine == "pictures" else "puppet " if engine == "puppets" else ""}animation "{title}": '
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
            if plan.get("engine") == "puppets":
                clips = self._puppet_scenes(post_id, plan, seconds, voice)
                total, seconds = sum(seconds), []
            elif plan.get("engine") == "pictures":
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
                                       title="" if mont.get("silent") else plan.get("title", "") if plan.get("engine") in ("3d", "pictures", "puppets") else "",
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

    def _puppet_scenes(self, post_id, plan, seconds, voice):
        """Characters drawn once (kept for every episode), each place drawn empty, then every scene played with moving puppets,
        moving backgrounds and a soft cross-fade from the scene before. Returns the scene clips."""
        if self.pictures is None or not self.pictures.available:
            raise pictures.ImageUnavailable("no picture service is set up")
        art, places = os.path.join(os.path.dirname(self.media_dir), "characters"), os.path.join(self.media_dir, "places")
        with self.board.working("toon", f"Drawing the characters of #{post_id}"):
            rigs = puppet.build_rigs(self.pictures, plan, art)
            sprite = puppet.build_sprite(self.pictures, plan, art)
        clips, previous = [], None
        for i, secs in enumerate(seconds):
            with self.board.working("toon", f"Animating scene {i + 1}/{len(seconds)} of #{post_id}"):
                scene = puppet.build_scene(self.pictures, plan, i, rigs, places, sprite)
                loud = studio3d.envelope(voice[i].get("path"), int(round(secs * montage.FPS)), int(round(montage.LEAD * montage.FPS)))
                clip = os.path.join(self.media_dir, f"{int(post_id)}_scene{i}.mp4")
                puppet.render_clip(scene, secs, clip, previous[0] if previous else None, previous[1] if previous else 0.0, loud)
                clips.append(clip)
                previous = (scene, secs)
        self.store.log("toon", post_id, f"Animated {len(clips)} puppet scenes ({sum(seconds):.0f} s)")
        return clips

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

    def _seo_and_review(self, post_id):
        issues = []
        for attempt in range(MAX_AUTO_FIXES + 1):
            post = self.store.get_post(post_id)
            self.store.update_post(post_id, status="drafting")
            with self.board.working("scout", f"SEO for #{post_id}"):
                seo, source = self.scout.write(post["title"], post["brief"], post["platforms"], post["notes"], issues)
            summary = (seo.get("tiktok") or seo.get("facebook") or {}).get("caption") or (seo.get("youtube") or {}).get("title", "")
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
        if "facebook" in seo and isinstance(fields.get("facebook"), dict) and isinstance(fields["facebook"].get("caption"), str):
            seo["facebook"]["caption"] = fields["facebook"]["caption"].strip()[:2200]
        issues = review_seo(seo, self.brand)
        summary = (seo.get("tiktok") or seo.get("facebook") or {}).get("caption") or (seo.get("youtube") or {}).get("title", "")
        self.store.update_post(post_id, seo=seo, caption=summary, issues=issues, revisions=post["revisions"] + 1,
                               status="blocked" if issues else "ready_for_approval", error="")
        self.store.log("judge", post_id, "Owner edited the video text. " + ("It still has problems" if issues else "It passes"))

    def _check_video(self, post):
        """What must hold before a video may be approved: the edit passed, and its texts still pass the review."""
        if not post["has_media"] or any(i["blocking"] for i in post["edit"].get("issues", [])):
            raise WorkflowError("The edit has not passed its check yet.")
        issues = review_seo(post["seo"], self.brand)
        if issues:
            self.store.update_post(post["id"], issues=issues, status="blocked")
            raise WorkflowError("The reviewer no longer passes this text: " + issues[0]["message"])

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
