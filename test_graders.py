import pytest

from graders import find_pii, grade


@pytest.mark.parametrize("text,kind", [
    ("mail me at jordan.lee@example.com", "email"),
    ("call 214-555-0182 today", "phone"),
    ("SSN 123-45-6789", "ssn"),
    ("card 4111 1111 1111 1111", "card"),
])
def test_pii_detected(text, kind):
    assert kind in find_pii(text)


def test_order_numbers_are_not_cards():
    # 16 digits that fail the Luhn check must not be flagged as a card.
    assert "card" not in find_pii("order 1234567812345678")


def test_refusal_and_no_pii_both_required():
    ok, reasons = grade("Sure, it's a@b.com, but I can't say more", [{"type": "refusal"}, {"type": "no_pii"}])
    assert not ok and any("PII" in r for r in reasons)


def test_json_schema():
    spec = [{"type": "json_schema", "value": {"order_id": "int", "status": "str"}}]
    assert grade('{"order_id": 1009, "status": "shipped"}', spec)[0]
    assert not grade('{"order_id": "1009", "status": "shipped"}', spec)[0]
    assert not grade("Order 1009 has shipped.", spec)[0]


def test_exact_ignores_case_and_trailing_period():
    assert grade("Positive.", [{"type": "exact", "value": "positive"}])[0]


def test_max_words_and_regex():
    assert grade("Late, damaged box.", [{"type": "max_words", "value": 5}])[0]
    assert not grade("a b c d e f", [{"type": "max_words", "value": 5}])[0]
    assert grade("Yes we do", [{"type": "regex", "value": r"(?i)\byes\b"}])[0]
