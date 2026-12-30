
import string
import unicodedata


ALPHABET = string.ascii_uppercase

LATIN_VALUES = {
    "A": 1, "B": 2, "C": 3, "D": 4, "E": 5,
    "F": 6, "G": 7, "H": 8, "I": 9,
    "J": 600, "K": 10, "L": 20, "M": 30,
    "N": 40, "O": 50, "P": 60, "Q": 70,
    "R": 80, "S": 90, "T": 100, "U": 200,
    "V": 700, "W": 900, "X": 300, "Y": 400,
    "Z": 500,
}

DOUBLE_DOUBLE_REFERENCE = {
    "Ordinal": 118,
    "Reduction": 46,
    "Reverse Ordinal": 206,
    "Reverse Reduction": 62,
    "Sumerian": 708,
    "Satanic": 538,
    "Reverse Satanic": 626,
    "Latin": 562,
}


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


def sumerian(text: str) -> int:
    return ordinal(text) * 6


def satanic(text: str) -> int:
    return sum(
        (ord(char) - 64) + 35
        for char in normalize_text(text)
    )


def reverse_satanic(text: str) -> int:
    return sum(
        62 - (ord(char) - 64)
        for char in normalize_text(text)
    )


def latin(text: str) -> int:
    return sum(
        LATIN_VALUES[char]
        for char in normalize_text(text)
    )


def calculate_gematria(text: str) -> dict:
    return {
        "Ordinal": ordinal(text),
        "Reduction": reduction(text),
        "Reverse Ordinal": reverse_ordinal(text),
        "Reverse Reduction": reverse_reduction(text),
        "Sumerian": sumerian(text),
        "Satanic": satanic(text),
        "Reverse Satanic": reverse_satanic(text),
        "Latin": latin(text),
    }


def validate_double_double_reference() -> dict:
    calculated = calculate_gematria("DOUBLE DOUBLE")

    return {
        "valid": calculated == DOUBLE_DOUBLE_REFERENCE,
        "expected": DOUBLE_DOUBLE_REFERENCE,
        "calculated": calculated,
    }
