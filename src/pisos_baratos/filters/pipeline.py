"""Orden de filtros (tras detectar subastas en el texto): precio → tipo → zona → ocupación → descuento.

`prefilter` solo mira lo que se conoce en el listado (los campos None se ignoran) y sirve
para no descargar fichas que ya sabemos que no interesan. `evaluate` decide con la ficha.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..config import Config
from ..models import Listing
from ..text import fmt_eur, norm
from . import auction, occupancy
from .geo import Geo
from .market import Market

_BAD_TYPES = re.compile(
    r"\b(local|garaje|plaza de garaje|parking|aparcamiento|trastero|solar|parcela|terreno"
    r"|nave|edificio|oficina|finca rustica|rustica|habitacion|negocio)\b"
)


@dataclass
class Decision:
    ok: bool
    reason: str = ""
    kind: str = ""  # categoría para el resumen: precio, tipo, zona, ocupacion, descuento, datos


OK = Decision(True)


class Pipeline:
    def __init__(self, cfg: Config, geo: Geo, market: Market):
        self.cfg = cfg
        self.geo = geo
        self.market = market

    def _price_limit(self, listing: Listing) -> float:
        return self.cfg.subastas.valor_max if listing.is_auction else self.cfg.criterios.precio_max

    def _check_price(self, listing: Listing) -> Decision:
        price = listing.effective_price(self.cfg.subastas.sumar_cargas)
        if price is None:
            return OK
        limit = self._price_limit(listing)
        if price > limit:
            extra = " (incl. cargas)" if price != listing.price else ""
            return Decision(False, f"precio {fmt_eur(price)}{extra} > {fmt_eur(limit)}", "precio")
        return OK

    def _check_type(self, listing: Listing) -> Decision:
        t = norm(listing.property_type)
        if t and _BAD_TYPES.search(t):
            return Decision(False, f"tipo: {listing.property_type}", "tipo")
        return OK

    def _check_geo(self, listing: Listing) -> Decision:
        if not (listing.ine_code or listing.municipio):
            return OK
        crit = self.cfg.criterios
        m = self.geo.normalize(listing)
        if m is None:
            # municipios.csv solo contiene las provincias objetivo
            return Decision(
                False, f"fuera de zona o municipio desconocido: {listing.municipio}", "zona"
            )
        if not Geo.eligible(m, crit.provincias, crit.poblacion_min):
            return Decision(
                False, f"{listing.municipio}: {m.poblacion} hab. < {crit.poblacion_min}", "zona"
            )
        return OK

    def _check_text(self, listing: Listing) -> Decision:
        """Exclusiones duras visibles ya en el listado (p. ej. "25% VIVIENDA" en el BOE)."""
        r = occupancy.analyze_text(f"{listing.title} {listing.description}")
        return Decision(False, r.excluded, "ocupacion") if r.excluded else OK

    def prefilter(self, listing: Listing) -> Decision:
        # Antes que nada: un anuncio de portal que es una subasta usa las reglas de subasta.
        auction.classify(listing)
        for check in (self._check_price, self._check_type, self._check_geo, self._check_text):
            d = check(listing)
            if not d.ok:
                return d
        return OK

    def evaluate(self, listing: Listing) -> Decision:
        d = self.prefilter(listing)
        if not d.ok:
            return d
        if not (listing.ine_code or listing.municipio):
            return Decision(False, "sin municipio", "datos")
        if listing.price is None:
            return Decision(False, "sin precio", "datos")
        reason = occupancy.check(listing)
        if reason:
            return Decision(False, reason, "ocupacion")

        price = listing.effective_price(self.cfg.subastas.sumar_cargas)
        self.market.apply(listing, price)
        dmin = self.cfg.criterios.descuento_min
        applies = not listing.is_auction or self.cfg.subastas.aplicar_descuento_min
        if (
            dmin is not None
            and applies
            and listing.discount is not None
            and listing.discount < dmin
        ):
            return Decision(False, f"descuento {listing.discount:.0%} < {dmin:.0%}", "descuento")
        return OK
