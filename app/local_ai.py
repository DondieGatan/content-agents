"""A free backup writer on this computer: a small model run by Ollama, asked only when Gemini gives no caption.

It is slow (a minute or more for one post), so it is never first. Whenever it cannot help (Ollama not running, the model not
downloaded, a render that will not finish, an answer cut off) `ask` returns None and the usual template is used."""
import re
import subprocess
import sys
import threading
import time

import requests

URL = "http://127.0.0.1:11434"
MODEL = "qwen3.5:4b"
TIMEOUT = 420           # the first call also loads the model, which can take minutes on a busy computer
RENDER_WAIT = 600
_ONE_AT_A_TIME = threading.Lock()   # shared by every workspace: two models writing at once would crawl


def rendering() -> bool:
    """True while Blender runs: it needs the same memory and processor as the model."""
    if sys.platform != "win32":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe", "/NH"], capture_output=True, text=True, timeout=15,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "blender.exe" in (out or "").lower()


class LocalWriter:
    def __init__(self, model=MODEL, http=requests, busy=rendering, sleep=time.sleep, timeout=TIMEOUT, wait=RENDER_WAIT):
        self.model, self.http, self.busy, self.sleep, self.timeout, self.wait = model, http, busy, sleep, timeout, wait

    def available(self) -> bool:
        try:
            r = self.http.get(f"{URL}/api/tags", timeout=3)
            return r.status_code == 200 and any(m.get("name") == self.model for m in r.json().get("models", []))
        except (requests.RequestException, ValueError, AttributeError):
            return False

    def ask(self, system: str, prompt: str, schema: dict = None):
        """The model's answer as text, or None. With a JSON schema Ollama holds the answer to that shape."""
        if not self.available():
            return None
        body = {"model": self.model, "stream": False, "think": False, "keep_alive": "2m",
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "options": {"temperature": 0.7, "num_ctx": 8192, "num_predict": 900}}
        if schema:
            body["format"] = schema
        with _ONE_AT_A_TIME:
            waited = 0
            while self.busy():
                if waited >= self.wait:
                    return None
                self.sleep(15)
                waited += 15
            try:
                r = self.http.post(f"{URL}/api/chat", json=body, timeout=self.timeout)
                if r.status_code != 200:
                    return None
                reply = r.json()
                text = reply["message"]["content"]
            except (requests.RequestException, ValueError, KeyError, TypeError):
                return None
        if reply.get("done_reason") == "length":     # cut off in the middle: not something to post
            return None
        return re.sub(r"(?s)<think>.*?</think>", "", text or "").strip() or None
