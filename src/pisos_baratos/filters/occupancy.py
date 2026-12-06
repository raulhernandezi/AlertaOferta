"""Ocupación y situación jurídica: exclusión dura, avisos y cesión de remate.

Semántica:
- Exclusión dura: ocupado, alquilado, nuda propiedad, cesión de crédito, cuota parcial...
- Aviso (no excluye): posesión "no consta", no visitable, vivienda habitual u ocupada por el
  propio deudor (no es okupa ni inquilino, pero hará falta lanzamiento)...
- Cesión de remate: NO excluye; marca `is_cesion_remate` para etiquetar el mensaje.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..models import Listing
from ..text import norm

# Frases negadas que se eliminan antes de buscar ("sin okupas", "libre de inquilinos"...).
_OCC_WORDS = r"(?:okupas?|ocupas|ocupantes|inquilin\w*|ocupad[oa]s?|alquilad[oa]s?|arrendad[oa]s?)"
_NEGATIONS = re.compile(
    rf"\b(?:sin|ni|libre de|libres de|no esta|no estan|no tiene|no hay|nunca)\s+"
    rf"(?:\w+\s+){{0,3}}?{_OCC_WORDS}"
)

HARD_EXCLUDE: list[tuple[str, re.Pattern[str]]] = [
    ("okupas", re.compile(r"\bokupa|\bocupacion ilegal|\bocupada ilegalmente|\bocupas\b")),
    (
        "ocupado",
        re.compile(r"\bocupad[oa]s?\b|\bcon ocupantes\b|\bsin posesion\b|\bposible ocupacion\b"),
    ),
    ("inquilinos/alquilado", re.compile(r"\binquilin|\balquilad[oa]s?\b|\barrendad[oa]s?\b")),
    (
        "alquilado con renta",
        re.compile(r"\bcon renta\b|\brentabilidad actual\b|\bcontrato de alquiler en vigor"),
    ),
    ("nuda propiedad/usufructo", re.compile(r"\bnuda propiedad\b|\busufructo\b")),
    (
        "cesión de crédito / venta de deuda",
        re.compile(
            r"\bcesion (?:de|del) credito|\bventa de (?:la )?deuda|\bcompra de (?:la )?deuda"
            r"|\bventa de credito|\bcredito hipotecario|\bnpl\b"
        ),
    ),
    (
        "pro indiviso",
        re.compile(r"\bpro ?indiviso\b|\bmitad indivisa\b|\bparticipacion indivisa\b"),
    ),
]

_CUOTA = re.compile(
    r"(\d{1,3}(?:[.,]\d+)?)\s?%\s*(?:del?\s+)?(?:pleno\s+dominio|vivienda|propiedad|nuda|usufructo|indivis)"
)
# Ocupada por el propio deudor/propietario: no es okupa ni inquilino, pero implica lanzamiento.
_OCUPADA_DEUDOR = re.compile(
    r"\bocupad[oa]s? por (?:el|la|los|las|su|sus)?\s*(?:propi[ao]s?\s+)?"
    r"(?:deudor|ejecutad[oa]|obligad[oa]|propietari[oa]|titular|demandad[oa])\w*"
)
_CESION_REMATE = re.compile(r"\bcesion (?:de|del) remate\b")
# Intermediarios que anuncian subastas en portales: el precio publicado no es el de compra.
_SUBASTA_INTERMEDIARIO = re.compile(
    r"\bproceso de subasta\b|\bsubastas? (?:judicial|administrativa|online)"
)
_NO_VISITA = re.compile(r"\bno (?:se puede|es posible|admite|se permiten?) visita|\bsin visitas?\b")


@dataclass
class OccupancyResult:
    excluded: str | None = None
    warnings: list[str] = field(default_factory=list)
    is_cesion_remate: bool = False


def analyze_text(text: str) -> OccupancyResult:
    res = OccupancyResult()
    t = _NEGATIONS.sub(" ", norm(text))
    if _OCUPADA_DEUDOR.search(t):
        res.warnings.append("ocupada por el deudor/propietario (requiere lanzamiento)")
        t = _OCUPADA_DEUDOR.sub(" ", t)
    for reason, rx in HARD_EXCLUDE:
        if m := rx.search(t):
            snippet = t[max(0, m.start() - 35) : m.end() + 35].strip()
            res.excluded = f"{reason} («…{snippet}…»)"
            return res
    for m in _CUOTA.finditer(t):
        pct = float(m.group(1).replace(",", "."))
        if pct < 100:
            res.excluded = f"cuota parcial ({m.group(1)} %)"
            return res
    if _CESION_REMATE.search(t):
        res.is_cesion_remate = True
    if _SUBASTA_INTERMEDIARIO.search(t):
        res.warnings.append("anuncio de subasta vía intermediario: el precio es orientativo")
    if _NO_VISITA.search(t):
        res.warnings.append("no se puede visitar")
    return res


def analyze_auction_fields(fields: dict) -> OccupancyResult:
    """Campos estructurados del BOE: Situación posesoria, Visitable, Vivienda habitual, Título."""
    res = OccupancyResult()
    posesion = norm(fields.get("situacion_posesoria"))
    occupied_words = ("ocupad", "arrend", "inquil", "con ocupantes", "con titulo")
    is_free = "desocupad" in posesion or "libre" in posesion
    if posesion in ("", "no consta"):
        if "situacion_posesoria" in fields:
            res.warnings.append("posesión: no consta")
    elif any(w in posesion for w in occupied_words) and not is_free:
        res.excluded = f"situación posesoria: {fields['situacion_posesoria']}"
        return res

    titulo = norm(fields.get("titulo_juridico"))
    partial_rights = ("nuda", "usufructo", "superficie")
    if "pleno dominio" not in titulo and any(w in titulo for w in partial_rights):
        res.excluded = f"título jurídico: {fields['titulo_juridico']}"
        return res

    visitable = norm(fields.get("visitable"))
    if visitable in ("no", "no consta"):
        res.warnings.append("visitable: " + fields["visitable"])
    if norm(fields.get("vivienda_habitual")) == "si":
        res.warnings.append("vivienda habitual del deudor (puede requerir lanzamiento)")
    return res


def check(listing: Listing) -> str | None:
    """Aplica ambas comprobaciones al anuncio. Devuelve motivo de exclusión o None."""
    text = " ".join(
        [listing.title, listing.description, str(listing.auction_fields.get("otra_info", ""))]
    )
    results = [analyze_text(text)]
    if listing.is_auction:
        results.append(analyze_auction_fields(listing.auction_fields))
    for r in results:
        if r.excluded:
            return r.excluded
    for r in results:
        for w in r.warnings:
            listing.add_warning(w)
        listing.is_cesion_remate = listing.is_cesion_remate or r.is_cesion_remate
    if listing.has_photos is False:
        listing.add_warning("sin fotos")
    return None
