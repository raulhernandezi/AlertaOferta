"""Precio de referencia €/m² y cálculo del descuento.

Prioridad de búsqueda:
  1. data/precios_manual.csv con clave "cp:<código postal>"
  2. data/precios_manual.csv con clave "zona:<ine>:<texto>" si <texto> aparece en la zona
     del anuncio (barrio en pisos.com, dirección en el BOE)
  3. data/precios_manual.csv con clave = código INE del municipio
  4. data/precios_mercado.csv por código INE (valor tasado MIVAU, municipios > 25.000 hab.)
  5. data/precios_mercado.csv con clave "prov:<código>" (mediana provincial) → con aviso
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from ..models import Listing
from ..text import norm


@dataclass(frozen=True)
class Ref:
    eur_m2: float
    fuente: str
    aproximada: bool = False


class Market:
    def __init__(self, oficial: dict[str, Ref], manual: dict[str, Ref]):
        self.oficial = oficial
        self.manual = manual

    @staticmethod
    def _read(path: Path, default_source: str) -> dict[str, Ref]:
        out: dict[str, Ref] = {}
        if not path.exists():
            return out
        with path.open(encoding="utf-8") as f:
            lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]
        for r in csv.DictReader(lines):
            try:
                eur = float(r["eur_m2"])
            except (KeyError, TypeError, ValueError):
                continue
            fuente = r.get("fuente") or r.get("nota") or default_source
            if r.get("fecha"):
                fuente = f"{fuente} {r['fecha']}"
            out[r["clave"].strip()] = Ref(eur, fuente)
        return out

    @classmethod
    def load(cls, data_dir: Path) -> Market:
        return cls(
            oficial=cls._read(data_dir / "precios_mercado.csv", "MIVAU"),
            manual=cls._read(data_dir / "precios_manual.csv", "manual"),
        )

    def reference(
        self, ine_code: str | None, postal_code: str | None, zone: str | None = None
    ) -> Ref | None:
        if postal_code and (r := self.manual.get(f"cp:{postal_code}")):
            return r
        if ine_code and zone:
            z = norm(zone)
            prefix = f"zona:{ine_code}:"
            for key, r in self.manual.items():
                if key.startswith(prefix) and norm(key.removeprefix(prefix)) in z:
                    return r
        if ine_code:
            if r := self.manual.get(ine_code):
                return r
            if r := self.oficial.get(ine_code):
                return r
            if r := self.oficial.get(f"prov:{ine_code[:2]}"):
                return Ref(r.eur_m2, r.fuente, aproximada=True)
        return None

    def apply(self, listing: Listing, price: float | None) -> None:
        """Rellena discount / ref_eur_m2 en el anuncio (o añade aviso si no se puede)."""
        ref = self.reference(listing.ine_code, listing.postal_code, listing.zone)
        if not ref:
            listing.add_warning("sin precio de referencia de la zona")
            return
        listing.ref_eur_m2 = ref.eur_m2
        listing.ref_source = ref.fuente
        if ref.aproximada:
            listing.add_warning("referencia €/m² provincial (aproximada)")
        if not price or not listing.m2:
            listing.add_warning("descuento no calculable (faltan m²)")
            return
        listing.discount = 1 - (price / listing.m2) / ref.eur_m2
