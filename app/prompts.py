"""Create > picture prompts: an AI turns each voiceover line into what the picture should show.

The writer only describes the scene. The browser adds the style, the characters and the "no text, no logos" rules to every prompt,
so those stay the same whichever AI wrote the scenes (and whichever tool then draws them). Two writers run here: Gemini with the
saved key, and the small model on this computer. The others are chat apps the owner pastes into, which never touch the server."""
import json

from . import montage

# how many lines one request writes: the model on this computer is slow, so the browser asks for a few at a time and shows progress
BATCH = {"gemini": montage.MAX_PHOTOS, "local": 4}
STYLES = {
    "blocky": "original blocky video-game characters and a blocky world, bright 3D render",
    "cartoon": "colourful 3D cartoon, soft light",
    "stick": "simple hand-drawn stick figures on a plain background",
    "own": "",
}
SYSTEM = ("You plan the pictures for a short vertical story video. For each voiceover line you describe the one picture on screen "
          "while it is read: who is there, what they do, their faces, where they are and how close the camera is. One or two plain "
          "sentences each. Keep the same characters and places from picture to picture. Original characters only: no real people, "
          "no brands, no characters from games or films. Never put words, signs with writing or captions in a picture. "
          'Answer with JSON only: {"scenes": ["...", "..."]}')
SCHEMA = {"type": "object", "properties": {"scenes": {"type": "array", "items": {"type": "string"}}}, "required": ["scenes"]}


def check(body):
    """(writer, lines, start, count, characters, style) from the request. Raises ValueError."""
    writer = body.get("writer")
    if writer not in BATCH:
        raise ValueError("Pick who writes the prompts.")
    raw = body.get("lines")
    lines = [" ".join(str(x).split())[:400] for x in raw] if isinstance(raw, list) else []
    if not lines or not all(lines):
        raise ValueError("Write your voiceover lines first, one line per picture.")
    if len(lines) > montage.MAX_PHOTOS:
        raise ValueError(f"A video takes at most {montage.MAX_PHOTOS} pictures: shorten the voiceover to {montage.MAX_PHOTOS} lines.")
    start = body.get("start", 0)
    if not isinstance(start, int) or not 0 <= start < len(lines):
        raise ValueError("There is no such line.")
    characters = " ".join(str(body.get("characters") or "").split())[:600]
    return writer, lines, start, min(BATCH[writer], len(lines) - start), characters, STYLES.get(body.get("style"), "")


def request(lines, start, count, characters, style):
    story = "\n".join(f"{i + 1}. {line}" for i, line in enumerate(lines))
    which = f"line {start + 1}" if count == 1 else f"lines {start + 1} to {start + count}"
    return "\n".join(x for x in (
        f"Style: {style}." if style else "",
        f"Characters: {characters}" if characters else "",
        f"The whole voiceover:\n{story}",
        f"Describe the pictures for {which} only: exactly {count} item(s) in \"scenes\", in order.",
    ) if x)


def scenes(reply, count):
    """The scene descriptions in a reply, exactly `count` long ("" where one is missing). None when it cannot be read."""
    text = str(reply or "").strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        data = json.loads(text)
    except ValueError:
        return None
    items = data.get("scenes") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return None
    out = [" ".join(x.split())[:500] if isinstance(x, str) else "" for x in items[:count]]
    return out + [""] * (count - len(out)) if any(out) else None
