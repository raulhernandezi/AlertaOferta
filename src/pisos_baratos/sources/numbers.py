"""Extracción de superficies de textos registrales ("OCHENTA METROS CON QUINCE DECÍMETROS")."""

from __future__ import annotations

import re

from ..text import norm

_UNITS = {
    "cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
    "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
    "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
    "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24,
    "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28,
    "veintinueve": 29,
}  # fmt: skip
_TENS = {
    "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
    "ochenta": 80, "noventa": 90,
}  # fmt: skip
_HUNDREDS = {
    "cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300,
    "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400, "quinientos": 500,
    "quinientas": 500,
}  # fmt: skip
_WORDS = set(_UNITS) | set(_TENS) | set(_HUNDREDS) | {"y"}


def words_to_int(words: list[str]) -> int | None:
    total, seen = 0, False
    for w in words:
        if w == "y":
            continue
        for table in (_HUNDREDS, _TENS, _UNITS):
            if w in table:
                total += table[w]
                seen = True
                break
        else:
            return None
    return total if seen else None


_NUM_WORDS = r"(?:(?:" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")\s+)+"
_AREA = re.compile(
    r"(?P<num>\d{1,4}(?:[.,]\d{1,2})?|" + _NUM_WORDS + r")\s*"
    r"(?:m2|m²|mts?\.?|metros?)(?:\s*cuadrados)?\b"
)


def _value(raw: str) -> float | None:
    raw = raw.strip()
    if raw[0].isdigit():
        return float(raw.replace(".", "").replace(",", ".")) if "," in raw else float(raw)
    return words_to_int(raw.split())


def extract_m2(text: str) -> float | None:
    """Superficie en m² de una descripción. Prefiere 'construida' sobre 'útil'."""
    t = norm(text).replace("m²", "m2")
    candidates: list[tuple[bool, float]] = []
    for m in _AREA.finditer(t):
        val = _value(m.group("num"))
        if not val or not 15 <= val <= 1000:
            continue
        before = t[max(0, m.start() - 60) : m.start()]
        candidates.append(("construid" in before, val))
    if not candidates:
        return None
    built = [v for is_built, v in candidates if is_built]
    return built[0] if built else candidates[0][1]
