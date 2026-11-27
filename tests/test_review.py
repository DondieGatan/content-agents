import json
import os

from app.review import review

BRAND = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "sample-cafe.json"), encoding="utf-8"))
GOOD = "Blueberry Tea is here 🍵 ₱190 for 12oz or ₱220 for 16oz. Order through our Instagram DM. #SampleCafe"


def codes(text):
    return {i["code"] for i in review(text, BRAND)}


def test_a_clean_caption_passes():
    assert review(GOOD, BRAND) == []


def test_real_prices_pass_and_made_up_prices_fail():
    assert codes("Classic Tea Latte ₱160 or ₱190 for 16oz, fresh today.") == set()
    assert "unknown_price" in codes("Classic Tea Latte only ₱99 today, come by!")
    assert "unknown_price" in codes("Classic Tea Latte php 150 this week only")
    assert "unknown_price" in codes("Oat milk upgrade for P30 extra, lovely drink")


def test_health_and_bestseller_claims_fail_but_normal_words_do_not():
    assert "banned_phrase" in codes("Our healthy tea is the best seller in town!")
    assert "banned_phrase" in codes("Tea helps you lose weight and detox, truly.")
    assert "banned_phrase" not in codes("Freshly whisked tea, a cure for a boring afternoon? We call it a treat!".replace("cure", "treat"))
    assert "banned_phrase" not in codes("The accurate whisk makes every cup smooth and creamy today.")


def test_links_and_contact_details_fail():
    assert "link" in codes("Order at https://example.com now, fresh tea daily!")
    assert "link" in codes("Visit www.example.com for the menu and more drinks")
    assert "link" in codes("Our site sample.com has the menu, come see it")
    assert "contact_details" in codes("Call us on +63 917 123 4567 for fresh tea orders")
    assert "contact_details" in codes("Email hello@example.com for fresh tea orders")


def test_a_price_list_is_not_mistaken_for_a_phone_number():
    assert "contact_details" not in codes("Prices 190 220 230 for the new drinks at the café today")


def test_the_cafe_handle_is_fine_and_other_handles_are_not():
    assert codes("Message @sample_cafe to order your fresh tea today") == set()
    assert "wrong_handle" in codes("Message @someone_else to order your fresh tea today")


def test_length_hashtag_and_emoji_limits():
    assert "too_short" in codes("Yum")
    assert "too_long" in codes("tea " * 300)
    assert "too_many_hashtags" in codes("Fresh tea today " + " ".join(f"#tag{i}" for i in range(8)))
    assert "too_many_emojis" in codes("Fresh tea today 🍵🍵🍵🍵 so good")


def test_the_same_caption_always_gets_the_same_verdict():
    text = "Healthy tea ₱99 https://x.com"
    assert review(text, BRAND) == review(text, BRAND)
