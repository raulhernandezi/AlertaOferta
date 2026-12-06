"""Detección de subastas en el texto de anuncios de portales que no son de subastas.

Hay anuncios de pisos.com, Solvia, etc. cuya descripción dice que el inmueble "está en proceso
de subasta" o se vende por "cesión de remate" (último paso de una subasta judicial). Se tratan
como subasta: etiqueta `#subasta`, tope `subastas.valor_max` y origen. Las frases negadas
("sin subasta", "no es una subasta", "fuera de subasta"...) no cuentan.

El precio publicado en esos portales NO es el valor de subasta ni incluye cargas: el aviso lo
indica con un warning.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..models import Listing
from ..text import norm

_ART = r"(?:(?:la|las|una|un|el|otra|ninguna|ningun|esta|de)\s+)*"
_OBJ = r"(?:subast\w*|cesion de remate)"
# Negaciones pegadas a la frase de subasta, sin saltar palabras arbitrarias: "sin subasta",
# "no es (una) subasta", "fuera de subasta", "evita la subasta", "olvidate de subastas"...
# ("No se puede visitar en subasta" o "no ocupada en subasta judicial" NO son negaciones.)
_NEGATIONS = re.compile(
    rf"\b(?:sin|ni|nunca|libre de|libres de|fuera de|exento de|nada de|olvidate de|olvida)"
    rf"\s+(?:pasar por\s+)?{_ART}{_OBJ}"
    rf"|\bevit\w+\s+{_ART}{_OBJ}"
    rf"|\bno\s+(?:es|son|esta|estan|sera|se trata de|se vende|se encuentra|procede de|viene de"
    rf"|hay|existe|existen|requiere|necesita|precisa)\s+(?:(?:en|por|via|mediante)\s+)?{_ART}{_OBJ}"
)
# Compra ya hecha ("adquirido en subasta", "adjudicado por subasta"): venta directa, no subasta.
_YA_ADQUIRIDO = re.compile(
    rf"\b(?:adquirid|adjudicad|comprad|rematad|obtenid)[oa]s?\s+(?:\w+\s+){{0,2}}?"
    rf"(?:en|por|mediante|via)\s+{_ART}{_OBJ}"
)

_SUBASTA = re.compile(r"\bsubast(?:a|as|ada|ado|ar)\b|\ben subasta\b")
_CESION_REMATE = re.compile(r"\bcesion (?:de|del) remate\b")

_ORIGEN: list[tuple[str, re.Pattern[str]]] = [
    ("notarial", re.compile(r"\bnotarial|\bnotari[oa]\b")),
    (
        "administrativa",
        re.compile(
            r"\bsubasta (?:administrativa|publica)\b|\bagencia tributaria|\baeat\b"
            r"|\bhacienda\b|\bseguridad social\b|\bayuntamiento\b|\bdiputacion\b"
        ),
    ),
    (
        "judicial",
        re.compile(r"\bjudicial|\bjuzgado|\btribunal|\bcesion (?:de|del) remate\b"),
    ),
]

WARNING_PORTAL = (
    "subasta detectada en el texto del anuncio: el precio es el publicado en el portal, "
    "sin valor de subasta ni cargas verificados"
)


@dataclass
class AuctionSignal:
    is_auction: bool = False
    origen: str | None = None
    snippet: str = ""


def detect(text: str | None) -> AuctionSignal:
    t = _YA_ADQUIRIDO.sub(" ", _NEGATIONS.sub(" ", norm(text)))
    m = _SUBASTA.search(t) or _CESION_REMATE.search(t)
    if not m:
        return AuctionSignal()
    origen = next((name for name, rx in _ORIGEN if rx.search(t)), None)
    snippet = t[max(0, m.start() - 30) : m.end() + 30].strip()
    return AuctionSignal(True, origen, snippet)


def classify(listing: Listing) -> bool:
    """Marca el anuncio como subasta si el texto lo indica. Idempotente; devuelve si lo marcó ahora.

    Los anuncios que ya son subasta (BOE o ya marcados) no se tocan.
    """
    if listing.is_auction:
        return False
    sig = detect(f"{listing.title} {listing.description}")
    if not sig.is_auction:
        return False
    listing.is_auction = True
    listing.auction_fields.setdefault("via_portal", True)
    if sig.origen:
        listing.auction_fields.setdefault("origen", sig.origen)
    listing.add_warning(WARNING_PORTAL)
    return True
