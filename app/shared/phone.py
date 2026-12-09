"""Phone numbers: cleaned and stored in one international form (E.164, e.g. +923001234567).

Pakistani mobiles may be written locally (0300 1234567) or internationally
(+92 300 1234567). Any other number must start with + and have 8 to 15 digits.
"""

import re

_SEPARATORS = re.compile(r"[\s\-()]")
_PK_LOCAL_MOBILE = re.compile(r"03\d{9}")
_PK_INTERNATIONAL = re.compile(r"\+92\d+")
_PK_INTERNATIONAL_MOBILE = re.compile(r"\+923\d{9}")
_INTERNATIONAL = re.compile(r"\+[1-9]\d{7,14}")


class InvalidPhone(ValueError):
    pass


def normalise_phone(raw: str) -> str:
    """Return the number as +<digits>, or raise InvalidPhone with a message for the customer."""
    cleaned = _SEPARATORS.sub("", raw)
    if _PK_LOCAL_MOBILE.fullmatch(cleaned):
        return "+92" + cleaned[1:]
    if _PK_INTERNATIONAL.fullmatch(cleaned):
        if _PK_INTERNATIONAL_MOBILE.fullmatch(cleaned):
            return cleaned
    elif _INTERNATIONAL.fullmatch(cleaned):
        return cleaned
    raise InvalidPhone(
        "Enter a mobile number like 0300 1234567, or an international number starting with +."
    )
