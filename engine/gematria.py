import string
import unicodedata


ALPHABET = string.ascii_uppercase


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )
    return "".join(
        char for char in text.upper()
        if char in ALPHABET
    )


def ordinal(text: str) -> int:
    return sum(
        ord(char) - 64
        for char in normalize_text(text)
    )


def reduction(text: str) -> int:
    return sum(
        ((ord(char) - 65) % 9) + 1
        for char in normalize_text(text)
    )


def reverse_ordinal(text: str) -> int:
    return sum(
        27 - (ord(char) - 64)
        for char in normalize_text(text)
    )


def reverse_reduction(text: str) -> int:
    return sum(
        ((25 - (ord(char) - 65)) % 9) + 1
        for char in normalize_text(text)
    )


def calculate_gematria(text: str) -> dict:
    return {
        "Ordinal": ordinal(text),
        "Reduction": reduction(text),
        "Reverse Ordinal": reverse_ordinal(text),
        "Reverse Reduction": reverse_reduction(text),
        "Satanic": None,
        "Reverse Satanic": None,
        "Latin": None,
        "Sumerian": None,
        "unverified_systems": [
            "Satanic",
            "Reverse Satanic",
            "Latin",
            "Sumerian",
        ],
    }
