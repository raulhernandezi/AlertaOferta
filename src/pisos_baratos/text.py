"""Utilidades de texto: normalización y parseo de números en formato español."""

from __future__ import annotations

import re

from unidecode import unidecode

_ARTICLE_SUFFIX = re.compile(r"^(.*?)\s*(?:,\s*|\()\s*(el|la|los|las|l')\s*\)?$")


def norm(text: str | None) -> str:
    """Minúsculas, sin tildes y con espacios colapsados. Para buscar palabras clave."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", unidecode(text).lower()).strip()


def canonical_place(name: str | None) -> str:
    """Clave canónica de un municipio.

    "Rozas de Madrid (Las)", "Rozas de Madrid, Las" y "LAS ROZAS DE MADRID" → "las rozas de madrid".
    """
    s = norm(name)
    if not s:
        return ""
    m = _ARTICLE_SUFFIX.match(s)
    if m:
        s = f"{m.group(2)} {m.group(1)}"
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def pretty_place(name: str) -> str:
    """Nombre INE → nombre de uso: "Rozas de Madrid, Las" → "Las Rozas de Madrid"."""
    m = re.match(r"^(.*?),\s*(El|La|Los|Las|L')$", name.strip())
    return f"{m.group(2)} {m.group(1)}" if m else name.strip()


_NUM = re.compile(r"-?\d[\d.]*(?:,\d+)?")


def parse_es_number(text: str | None) -> float | None:
    """'71.613,12 €' → 71613.12 ; '113 m²' → 113.0 ; 'No consta' → None."""
    if not text:
        return None
    m = _NUM.search(text.replace("\xa0", " "))
    if not m:
        return None
    raw = m.group(0).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def fmt_eur(value: float | None) -> str:
    if value is None:
        return "?"
    return f"{value:,.0f} €".replace(",", ".")
