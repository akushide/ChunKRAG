"""Persian text normalization.

Design decisions (each one is deliberate and tested):
* ZWNJ (U+200C, nim-fasele) is KEPT. Removing it glues words together
  ("فوق‌العاده" -> "فوقالعاده") which hurts both embeddings and the final answer.
* No "typo dictionaries": blind string replacement corrupts correct words.
  OCR problems are reported by the audit and fixed in the source markdown instead.
* Digits become ASCII so that "ماده ۲۱", "ماده ٢١" and "ماده 21" are the same string.
"""
import re
import unicodedata

ZWNJ = "‌"

_MAP = {
    ord("ي"): "ی", ord("ى"): "ی", ord("ك"): "ک",
    0x06C0: "ه",        # ۀ  -> ه   (مادۀ -> ماده)
    0x0654: None,       # hamza above (مادهٔ -> ماده)
    0x0640: None,       # tatweel
    0x00A0: " ", 0x2007: " ", 0x202F: " ", 0x2009: " ", 0x200A: " ", 0x2002: " ", 0x2003: " ",
    0x200B: None, 0x200D: None, 0x200E: None, 0x200F: None, 0xFEFF: None, 0x00AD: None,
}
for _cp in range(0x064B, 0x0653):          # fathatan .. sukun
    _MAP[_cp] = None
for _cp in (*range(0x202A, 0x202F), *range(0x2066, 0x206A)):   # bidi controls
    _MAP[_cp] = None
for _i in range(10):
    _MAP[0x0660 + _i] = str(_i)            # Arabic-Indic digits
    _MAP[0x06F0 + _i] = str(_i)            # Persian digits

_ZWNJ_RUN = re.compile(ZWNJ + "{2,}")
_ZWNJ_EDGE = re.compile(rf"{ZWNJ}+(?=\s|$)|(?<=\s){ZWNJ}+|^{ZWNJ}+", re.M)
_SPACES = re.compile(r"[ \t]+")


def normalize(text: str) -> str:
    """Canonical form used for everything that is stored, embedded or shown."""
    text = unicodedata.normalize("NFC", text).translate(_MAP)
    text = _ZWNJ_RUN.sub(ZWNJ, text)
    text = _ZWNJ_EDGE.sub("", text)
    text = _SPACES.sub(" ", text)
    return "\n".join(line.strip() for line in text.split("\n"))


def match_key(text: str) -> str:
    """Looser form for lexical matching only (BM25 tokens, keyword tests):
    users often type a space or nothing where the document has a ZWNJ."""
    return normalize(text).replace(ZWNJ, "").lower()


def n_words(text: str) -> int:
    return len(text.split())
