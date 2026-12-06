"""Zona: provincias objetivo + capitales o municipios con población mínima.

Lee data/municipios.csv (generado por scripts/build_municipios.py a partir del padrón INE).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from ..models import Listing
from ..text import canonical_place, norm, pretty_place

# Código INE de provincia → nombre (las seis provincias por defecto y alias habituales).
PROVINCIAS = {
    "28": "Madrid",
    "45": "Toledo",
    "19": "Guadalajara",
    "16": "Cuenca",
    "40": "Segovia",
    "05": "Ávila",
}
_PROV_BY_NAME = {norm(v): k for k, v in PROVINCIAS.items()} | {"avila": "05"}


def province_code(name_or_code: str | None) -> str | None:
    if not name_or_code:
        return None
    s = name_or_code.strip()
    if s.isdigit():
        return s.zfill(2)
    return _PROV_BY_NAME.get(norm(s))


@dataclass(frozen=True)
class Municipio:
    ine_code: str
    nombre: str
    provincia: str  # código INE de provincia, 2 dígitos
    poblacion: int
    es_capital: bool


class Geo:
    def __init__(self, municipios: list[Municipio]):
        self.by_code = {m.ine_code: m for m in municipios}
        self.by_name: dict[tuple[str, str], Municipio] = {}
        names: dict[str, list[Municipio]] = {}
        for m in municipios:
            key = canonical_place(m.nombre)
            self.by_name[(m.provincia, key)] = m
            names.setdefault(key, []).append(m)
        # Nombre → municipio solo cuando es único entre las provincias cargadas.
        self.unique_name = {k: v[0] for k, v in names.items() if len(v) == 1}

    @classmethod
    def load(cls, path: Path) -> Geo:
        with path.open(encoding="utf-8") as f:
            rows = [
                Municipio(
                    ine_code=r["ine_code"],
                    nombre=r["nombre"],
                    provincia=r["provincia"],
                    poblacion=int(r["poblacion"]),
                    es_capital=r["es_capital"] == "1",
                )
                for r in csv.DictReader(f)
            ]
        return cls(rows)

    def resolve(
        self,
        municipio: str | None = None,
        provincia: str | None = None,
        ine_code: str | None = None,
    ) -> Municipio | None:
        if ine_code and ine_code in self.by_code:
            return self.by_code[ine_code]
        key = canonical_place(municipio)
        if not key:
            return None
        prov = province_code(provincia)
        if prov:
            return self.by_name.get((prov, key))
        return self.unique_name.get(key)

    def normalize(self, listing: Listing) -> Municipio | None:
        """Resuelve el municipio del anuncio y normaliza sus campos de zona (efecto lateral).

        Deja `ine_code`, `municipio` (nombre de uso, "La Adrada") y `provincia` (código INE de
        2 dígitos) tal como los espera la web. Si no se resuelve, no toca nada y devuelve None.
        """
        m = self.resolve(listing.municipio, listing.provincia, listing.ine_code)
        if m is not None:
            listing.ine_code = m.ine_code
            listing.municipio = pretty_place(m.nombre)
            listing.provincia = m.provincia
        return m

    @staticmethod
    def eligible(m: Municipio, provincias: list[str], poblacion_min: int) -> bool:
        return m.provincia in provincias and (m.es_capital or m.poblacion >= poblacion_min)
