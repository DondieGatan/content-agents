"""Judge: the reviewer agent. Plain rules, no AI, so the same caption always gets the same verdict. It checks a caption against
the brand file: prices that do not exist, health or best-seller claims, links, contact details, hashtag and emoji limits."""
import re

LINK = re.compile(r"(https?://|www\.|\b[a-z0-9-]+\.(com|ph|net|org|io|app|me)\b)", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<!\d)(\+?\d[\d\s().-]{8,}\d)(?!\d)")
# "P190" and "PHP 190" are prices; the p at the end of a word ("clip 2", "Top 3", "step 1") is not
PESO = re.compile(r"(?:₱|(?<![a-z])php\s?|(?<![a-z])p\s?(?=\d))\s?(\d{1,3}(?:,\d{3})*|\d+)", re.I)
HASHTAG = re.compile(r"#\w+")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⬆️]")
HANDLE = re.compile(r"(?<![\w.])@[\w.]+")


def allowed_amounts(brand: dict) -> set:
    amounts = set(brand.get("other_prices", []))
    for d in brand.get("drinks", []):
        amounts.update({d["price12"], d["price16"]})
    return amounts


def review(caption: str, brand: dict) -> list:
    """Return a list of issues, each {"code", "message"}. An empty list means the caption passes."""
    issues = []

    def add(code, message):
        issues.append({"code": code, "message": message})

    text = (caption or "").strip()
    if len(text) < 20:
        add("too_short", "The caption is too short to post.")
    if len(text) > brand.get("max_chars", 900):
        add("too_long", f"The caption is longer than {brand.get('max_chars', 900)} characters.")

    lowered = text.lower()
    for phrase in brand.get("banned_phrases", []):
        if re.search(r"(?<!\w)" + re.escape(phrase.lower()) + r"(?!\w)", lowered):
            add("banned_phrase", f'The phrase "{phrase}" is not allowed (health claim or unproven best-seller claim).')

    if LINK.search(text):
        add("link", "Captions must not contain links. Send people to the Instagram DM instead.")
    def looks_like_phone(raw: str) -> bool:
        digits = sum(ch.isdigit() for ch in raw)
        groups = re.findall(r"\d+", raw)
        if raw.startswith("+"):
            return digits >= 9
        # a run of short groups ("190 220 230 250") is a price list, not a phone number
        return digits >= 10 and not all(len(g) <= 3 for g in groups)

    has_phone = any(looks_like_phone(m.group(0).strip()) for m in PHONE.finditer(text))
    if EMAIL.search(text) or has_phone:
        add("contact_details", "Captions must not contain phone numbers or email addresses.")

    allowed = allowed_amounts(brand)
    for m in PESO.finditer(text):
        amount = int(m.group(1).replace(",", ""))
        if amount not in allowed:
            add("unknown_price", f"{brand.get('currency', '₱')}{amount} is not a price on the menu.")

    if len(HASHTAG.findall(text)) > brand.get("max_hashtags", 6):
        add("too_many_hashtags", f"Use at most {brand.get('max_hashtags', 6)} hashtags.")
    if len(EMOJI.findall(text)) > brand.get("max_emojis", 3):
        add("too_many_emojis", f"Use at most {brand.get('max_emojis', 3)} emojis.")

    handle = brand.get("handle", "").lower()
    for h in HANDLE.findall(text):
        if h.lower() != handle:
            add("wrong_handle", f"{h} is not the café's handle ({brand.get('handle')}).")

    return issues
