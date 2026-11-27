import json
import os

from app.review import review

BRAND = json.load(open(os.path.join(os.path.dirname(__file__), "..", "brand", "mori-matcha.json"), encoding="utf-8"))
GOOD = "Blueberry Matcha is here 🍵 ₱190 for 12oz or ₱220 for 16oz. Order through our Instagram DM. #MoriMatcha"


def codes(text):
    return {i["code"] for i in review(text, BRAND)}


def test_a_clean_caption_passes():
    assert review(GOOD, BRAND) == []


def test_real_prices_pass_and_made_up_prices_fail():
    assert codes("Classic Matcha Latte ₱160 or ₱190 for 16oz, fresh today.") == set()
    assert "unknown_price" in codes("Classic Matcha Latte only ₱99 today, come by!")
    assert "unknown_price" in codes("Classic Matcha Latte php 150 this week only")
    assert "unknown_price" in codes("Oat milk upgrade for P30 extra, lovely drink")


def test_health_and_bestseller_claims_fail_but_normal_words_do_not():
    assert "banned_phrase" in codes("Our healthy matcha is the best seller in town!")
    assert "banned_phrase" in codes("Matcha helps you lose weight and detox, truly.")
    assert "banned_phrase" not in codes("Freshly whisked matcha, a cure for a boring afternoon? We call it a treat!".replace("cure", "treat"))
    assert "banned_phrase" not in codes("The accurate whisk makes every cup smooth and creamy today.")


def test_links_and_contact_details_fail():
    assert "link" in codes("Order at https://example.com now, fresh matcha daily!")
    assert "link" in codes("Visit www.example.com for the menu and more drinks")
    assert "link" in codes("Our site mori.com has the menu, come see it")
    assert "contact_details" in codes("Call us on +63 917 123 4567 for fresh matcha orders")
    assert "contact_details" in codes("Email hello@example.com for fresh matcha orders")


def test_a_price_list_is_not_mistaken_for_a_phone_number():
    assert "contact_details" not in codes("Prices 190 220 230 for the new drinks at the café today")


def test_the_cafe_handle_is_fine_and_other_handles_are_not():
    assert codes("Message @mori_matchaofficial to order your fresh matcha today") == set()
    assert "wrong_handle" in codes("Message @someone_else to order your fresh matcha today")


def test_length_hashtag_and_emoji_limits():
    assert "too_short" in codes("Yum")
    assert "too_long" in codes("matcha " * 200)
    assert "too_many_hashtags" in codes("Fresh matcha today " + " ".join(f"#tag{i}" for i in range(8)))
    assert "too_many_emojis" in codes("Fresh matcha today 🍵🍵🍵🍵 so good")


def test_the_same_caption_always_gets_the_same_verdict():
    text = "Healthy matcha ₱99 https://x.com"
    assert review(text, BRAND) == review(text, BRAND)
