from tests.test_review import codes


def test_real_phone_formats_are_still_caught():
    for text in ("Call +63 917 123 4567 for orders today", "Text 0917 123 4567 for fresh matcha orders", "Call 09171234567 for fresh matcha orders now"):
        assert "contact_details" in codes(text), text


def test_longer_price_lists_are_not_phone_numbers_either():
    assert "contact_details" not in codes("Prices 160 190 200 220 for the whole menu at the café today")


def test_a_p_at_the_end_of_a_word_is_not_a_peso_sign():
    for text in ("Matcha clip 2 of our new drink, order through our DM", "Top 3 drinks this week at the cafe, come by", "Step 1: whisk the matcha well"):
        assert "unknown_price" not in codes(text), text
    for text in ("Only P99 today at the cafe, come by", "Only PHP 99 today at the cafe, come by", "Only ₱99 today at the cafe, come by"):
        assert "unknown_price" in codes(text), text
