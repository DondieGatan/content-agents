"""The tools for making things: the music shelf, voices, characters, picture prompts, opening lines and replies."""
from .. import engage
from .. import music
from .. import prompts
from ..learning import YT_ID
from ..pictures import ImageUnavailable
from ..pipeline import WorkflowError
from ..voiceover import LANGUAGES
from ..voiceover import TONES
from ..voiceover import VoiceError
from ..voiceover import voice_catalog
from flask import abort
from flask import jsonify
from flask import request
from flask import send_file
import base64
import os


def register(app, c):
    cast, echo, guarded, library, local, pipeline, samples_dir, store, team, translator, youtube, youtube_stats = c.cast, c.echo, c.guarded, c.library, c.local, c.pipeline, c.samples_dir, c.store, c.team, c.translator, c.youtube, c.youtube_stats

    # ---- the music shelf: built-in tracks and the owner's own ------------------------------------------------------------
    @app.get("/api/music")
    @guarded
    def music_list():
        return jsonify(tracks=library.catalog(), moods=list(music.MOODS))

    @app.post("/api/music")
    @guarded
    def music_add():
        upload = request.files.get("music")
        if upload is None:
            raise ValueError("Choose a music file to upload.")
        track = library.add(upload.read(), request.form.get("name", ""), request.form.get("mood", ""))
        store.log("splice", None, f'Owner added the track "{track["name"]}" ({track["mood"]}) to the music shelf')
        return jsonify(track=track, tracks=library.catalog()), 201

    @app.post("/api/music/<track_id>/remove")
    @guarded
    def music_remove(track_id):
        if not library.remove(track_id):
            abort(404)
        return jsonify(tracks=library.catalog())

    @app.get("/api/music/<key>/sample")
    @guarded
    def music_sample(key):
        try:
            path = music.sample(key, samples_dir, library)
        except music.BadTrack:
            abort(404)
        return send_file(path, mimetype="audio/mp4", max_age=3600, conditional=True)

    # ---- voices: the picker, "how does it sound" previews, and translating the text into the voice's language -------------
    @app.get("/api/voices")
    @guarded
    def voices():
        return jsonify(engine=echo.engine, available=echo.available, languages=voice_catalog(echo.engine),
                       tones=[{"key": k, "label": t["label"], "speed": t["speed"]} for k, t in TONES.items()],
                       translate=translator.available)

    @app.get("/api/voices/<voice>/sample")
    @guarded
    def voice_sample(voice):
        try:
            path = echo.sample(voice, request.args.get("tone", "normal"), samples_dir)
        except VoiceError as exc:
            return jsonify(error=str(exc)), 503
        return send_file(path, mimetype="audio/wav", max_age=3600, conditional=True)

    @app.post("/api/translate")
    @guarded
    def translate():
        body = request.get_json(silent=True) or {}
        names = {lang["code"]: lang["english"] for lang in LANGUAGES.values()}
        language = names.get(str(body.get("language", "")))
        if not language:
            raise ValueError("Pick one of the listed languages.")
        out = translator.translate(language, {"narration": body.get("narration") or [], "texts": body.get("texts") or []})
        store.log("echo", None, f"Translated the text into {language}")
        return jsonify(out)

    @app.get("/api/characters")
    @guarded
    def characters_list():
        return jsonify(characters=cast.list())

    @app.post("/api/characters")
    @guarded
    def characters_add():
        given = request.files.get("picture")
        entry = cast.add(request.form.get("name"), request.form.get("look"), given.read() if given else None)
        return jsonify(character=entry, characters=cast.list()), 201

    @app.get("/api/characters/<character_id>/picture")
    @guarded
    def characters_picture(character_id):
        path = cast.picture_path(character_id)
        if not path or not os.path.exists(path):
            abort(404)
        return send_file(os.path.abspath(path), mimetype="image/jpeg", max_age=0)

    @app.post("/api/characters/<character_id>/remove")
    @guarded
    def characters_remove(character_id):
        if not cast.remove(character_id):
            abort(404)
        return jsonify(characters=cast.list())

    # ---- suggestions: opening lines and replies to comments (the owner sends them) -----------------------------------
    def ask_ai(system, prompt, schema, read):
        """Gemini first, then the model on this computer; the first answer that can be read."""
        if team.engine == "gemini":
            out = read(team._ask(system, prompt, True))
            if out:
                return out
        if local and local.available() and not local.busy():
            out = read(local.ask(system, prompt, schema))
            if out:
                return out
        raise WorkflowError("No AI could answer just now: Gemini is busy or has no key, and the one on this computer is not free.")

    @app.post("/api/hooks")
    @guarded
    def opening_lines():
        body = request.get_json(silent=True) or {}
        prompt = engage.hook_prompt(body.get("title"), body.get("brief"), body.get("lines"))
        return jsonify(hooks=ask_ai(engage.HOOK_SYSTEM, prompt, engage.HOOK_SCHEMA, engage.hooks))

    @app.post("/api/replies")
    @guarded
    def draft_replies():
        items = engage.comments((request.get_json(silent=True) or {}).get("comments"))
        out = ask_ai(engage.REPLY_SYSTEM, engage.reply_prompt(items), engage.REPLY_SCHEMA, lambda r: engage.replies(r, len(items)))
        return jsonify(replies=out)

    @app.get("/api/comments")
    @guarded
    def new_comments():
        if not youtube_stats():
            raise WorkflowError("Connect YouTube first, or paste the comments yourself.")
        titles = {}
        for post in store.posts_in(("posted", "scheduled")):
            for d in store.deliveries_for(post["id"]):
                found = YT_ID.search(d["ref"] or "") if d["platform"] == "youtube" and d["status"] == "posted" else None
                if found:
                    titles[found.group(1)] = (d["posted_at"] or "", post["title"])
        newest = sorted(titles, key=lambda v: titles[v][0], reverse=True)[:5]
        got = youtube.comments(newest)
        return jsonify(comments=[{"title": titles[c["video"]][1], "author": c["author"], "text": c["text"]} for c in got], videos=len(newest))

    # ---- Create: who writes the picture prompts, and making a picture here ------------------------------------------------
    @app.get("/api/create-tools")
    @guarded
    def create_tools():
        return jsonify(gemini=team.engine == "gemini", local=bool(local and local.available()),
                       pictures=bool(pipeline.pictures.cloud_keys()))

    @app.post("/api/prompts")
    @guarded
    def write_prompts():
        writer, lines, start, count, characters, style = prompts.check(request.get_json(silent=True) or {})
        ask = prompts.request(lines, start, count, characters, style)
        if writer == "gemini":
            if team.engine != "gemini":
                raise WorkflowError("There is no Gemini key: pick another writer.")
            reply = team._ask(prompts.SYSTEM, ask, True)
        else:
            if not local or not local.available():
                raise WorkflowError("The AI on this computer is not running: start Ollama, or pick another writer.")
            if local.busy():
                raise WorkflowError("A video is rendering on this computer: try again when it is done, or pick another writer.")
            reply = local.ask(prompts.SYSTEM, ask, prompts.SCHEMA)
        scenes = prompts.scenes(reply, count)
        if not scenes:
            who = "Gemini" if writer == "gemini" else "The AI on this computer"
            raise WorkflowError(f"{who} gave no usable answer (busy, or the free allowance is used up). Try again or pick another writer.")
        return jsonify(start=start, scenes=scenes)

    @app.post("/api/picture")
    @guarded
    def make_picture():
        prompt = " ".join(request.form.get("prompt", "").split())[:1900]
        if not prompt:
            raise ValueError("There is no prompt to draw.")
        given = request.files.get("reference")
        try:
            picture = pipeline.pictures.free(prompt, given.read() if given else None, sheet=request.form.get("sheet") == "1")
        except ImageUnavailable as exc:
            raise WorkflowError(f"{exc}.") from None
        except OSError:
            raise ValueError("The first picture could not be read.") from None
        kind = "image/png" if picture[1:4] == b"PNG" else "image/jpeg"
        return jsonify(image=base64.b64encode(picture).decode(), type=kind)
