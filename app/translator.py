"""Translating the owner's narration and on-screen text into the language of the voice they picked, with Gemini.

The owner presses the button and sees the result in the form before anything is made, so they can still change any line.
Each box keeps its number of lines (one line per photo), and nothing is added or left out."""
import json

import requests

MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite")
MAX_LINES = 30
MAX_CHARS = 700


class TranslateError(ValueError):
    pass


def _lines(value) -> list:
    if isinstance(value, str):
        value = value.splitlines()
    return [" ".join(str(v or "").split())[:MAX_CHARS] for v in (value or [])][:MAX_LINES]


class Translator:
    def __init__(self, api_key: str = "", generate=None, http=requests, timeout: int = 40):
        self.api_key, self._generate, self.http, self.timeout = api_key, generate, http, timeout  # generate: (prompt) -> text, for tests

    @property
    def available(self) -> bool:
        return bool(self._generate or self.api_key)

    def translate(self, language: str, boxes: dict) -> dict:
        """boxes: {"narration": [...lines], "texts": [...lines]} -> the same shape, in `language`. Blank lines stay blank."""
        if not self.available:
            raise TranslateError("Translating needs a Gemini key (GEMINI_API_KEY in the .env file). The voices themselves stay free.")
        language = " ".join(str(language or "").split())[:40]
        if not language:
            raise TranslateError("Pick a language first.")
        boxes = {k: _lines(v) for k, v in boxes.items() if k in ("narration", "texts")}
        todo = {k: v for k, v in boxes.items() if any(v)}
        if not todo:
            raise TranslateError("Write the voiceover or the on-screen text first, then translate it.")
        prompt = (
            f"Translate every line below into natural, spoken {language}, as a short-video storyteller would say it.\n"
            "Rules: keep exactly the same number of lines in each list and the same order; an empty line stays empty; "
            "keep names, usernames, game names, numbers and emojis as they are; keep words written in ALL CAPS in capitals; "
            "do not add, explain or leave out anything.\n"
            'Answer with JSON only, in the same shape: {"narration": [...], "texts": [...]}.\n\n'
            + json.dumps(todo, ensure_ascii=False))
        raw = self._generate(prompt) if self._generate else self._gemini(prompt)
        try:
            data = json.loads(str(raw or "").strip().removeprefix("```json").removeprefix("```").removesuffix("```"))
        except ValueError:
            raise TranslateError("The translation did not come back. Try again in a moment.") from None
        out = {}
        for key, lines in boxes.items():
            if key not in todo:
                out[key] = lines
                continue
            got = data.get(key) if isinstance(data, dict) else None
            if not isinstance(got, list) or len(got) != len(lines):
                raise TranslateError("The translation came back with a different number of lines. Try again.")
            out[key] = ["" if not src else " ".join(str(t or "").split())[:MAX_CHARS] for src, t in zip(lines, got)]
        return out

    def _gemini(self, prompt: str):
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}}}
        for model in MODELS:
            try:
                r = self.http.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                   json=body, headers={"x-goog-api-key": self.api_key}, timeout=self.timeout)
            except requests.RequestException:
                continue
            if r.status_code == 429:
                raise TranslateError("The translation service is busy or its free daily limit is used up. Try again later.")
            if r.status_code != 200:
                continue
            try:
                parts = r.json()["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts)
            except (KeyError, IndexError, ValueError):
                continue
        return None
