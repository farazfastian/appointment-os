"""US-02: phone numbers are cleaned and stored in one international form."""

import pytest

from app.shared.phone import InvalidPhone, normalise_phone


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("03001234567", "+923001234567"),
        ("0300 1234567", "+923001234567"),
        ("0300-123-4567", "+923001234567"),
        ("+92 300 1234567", "+923001234567"),
        ("+92 (300) 123-4567", "+923001234567"),
        ("+44 20 7946 0958", "+442079460958"),
        ("+1 (555) 010-0199", "+15550100199"),
    ],
)
def test_normalises_valid_numbers(raw: str, expected: str) -> None:
    assert normalise_phone(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "12345",
        "0300 12345",  # Pakistani mobile, too short
        "0300 12345678",  # Pakistani mobile, too long
        "0423 1234567",  # landline, not a mobile
        "+92 423 1234567",  # landline in international form
        "+1234567",  # 7 digits after +
        "+1234567890123456",  # 16 digits after +
        "0300 abc 4567",
        "++923001234567",
    ],
)
def test_rejects_invalid_numbers(raw: str) -> None:
    with pytest.raises(InvalidPhone):
        normalise_phone(raw)
