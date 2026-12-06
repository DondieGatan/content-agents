"""Where a failure that must not stop the work is written down. Telling the owner, learning from a decision, restarting a helper: these
must never break what the owner asked for, but they must not fail without a trace either. The traceback goes to data/agent_hq.log,
after scrub() has taken out anything that looks like a key or a token (keys never appear in logs)."""
import re
import sys
import traceback

_SECRET = [
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),                                           # a Google / Gemini API key
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=\-]{8,}"),
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|secret|token|password|authorization|key)"
               r"(\"?\s*[:=]\s*\"?|%3D)[A-Za-z0-9._~+/=\-]{8,}"),
    re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"),                                           # any other long token-looking string
]


def scrub(text) -> str:
    """The text with anything that looks like a key, a token or a password replaced by ***."""
    text = str(text)
    for pattern in _SECRET:
        text = pattern.sub(lambda m: (m.group(1) + (m.group(2) or "") + "***") if m.lastindex and m.lastindex >= 2 else "***", text)
    return text


def note(where: str):
    """Call inside an `except` block: writes where it happened and the traceback to the log, and returns."""
    print(f"[{where}] failed, carrying on:\n{scrub(traceback.format_exc())}", file=sys.stderr, flush=True)
