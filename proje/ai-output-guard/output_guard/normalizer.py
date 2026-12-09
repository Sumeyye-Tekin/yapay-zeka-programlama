import re
import unicodedata


ZERO_WIDTH_PATTERN = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
SEPARATOR_OBFUSCATION = re.compile(r"(?<=\w)[\s._\-*]+(?=\w)")

LEET_MAP = str.maketrans({
    "0": "o",
    "1": "i",
    "3": "e",
    "4": "a",
    "5": "s",
    "7": "t",
    "@": "a",
    "$": "s",
})


def normalize_for_inspection(text: str) -> str:
    """
    Gizlenmiş/karakter oyunu yapılmış ifadeleri yakalamak için
    metnin normalize edilmiş denetim kopyasını üretir.
    """
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = ZERO_WIDTH_PATTERN.sub("", cleaned)
    cleaned = cleaned.lower().translate(LEET_MAP)
    collapsed = SEPARATOR_OBFUSCATION.sub("", cleaned)
    return f"{cleaned}\n{collapsed}"