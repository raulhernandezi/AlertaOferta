"""Modelo normalizado común a todas las fuentes."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any


@dataclass
class Listing:
    """Un inmueble anunciado, ya normalizado.

    Las fuentes devuelven primero un *stub* (lo que se ve en el listado) y luego lo
    completan con `Source.enrich()`. Los campos desconocidos quedan a None y los
    filtros los ignoran en `prefilter` y deciden en `evaluate`.
    """

    source: str
    source_id: str
    url: str
    title: str = ""
    # Precio de venta, o valor de subasta en subastas.
    price: float | None = None
    m2: float | None = None
    rooms: int | None = None
    # Tipo de inmueble tal como lo da la fuente (piso, casa, ático, vivienda...).
    property_type: str | None = None
    municipio: str | None = None
    provincia: str | None = None
    ine_code: str | None = None
    postal_code: str | None = None
    # Barrio/zona tal como lo muestra la fuente ("Villaverde", "Centro"...), para precios manuales.
    zone: str | None = None
    description: str = ""
    photo_url: str | None = None
    has_photos: bool | None = None
    # Etiquetas propias de la fuente para el mensaje (sin "#"): "ventaflash", "situacion_especial"...
    tags: list[str] = field(default_factory=list)

    # Subastas
    is_auction: bool = False
    # Importe de cargas que asume el adjudicatario (hipotecas anteriores vigentes, etc.).
    cargas: float | None = None
    # Campos crudos útiles para el mensaje: tasación, depósito, fecha fin, posesión...
    auction_fields: dict[str, Any] = field(default_factory=dict)

    # Rellenado por los filtros
    is_cesion_remate: bool = False
    discount: float | None = None
    ref_eur_m2: float | None = None
    ref_source: str | None = None
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Listing:
        """Reconstruye un Listing desde `asdict()`; ignora claves desconocidas y usa defaults."""
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    @property
    def key(self) -> tuple[str, str]:
        return (self.source, self.source_id)

    def effective_price(self, sumar_cargas: bool = True) -> float | None:
        """Precio que realmente costaría: en subastas, valor + cargas que se heredan."""
        if self.price is None:
            return None
        if self.is_auction and sumar_cargas and self.cargas:
            return self.price + self.cargas
        return self.price

    @property
    def eur_m2(self) -> float | None:
        if self.price and self.m2:
            return self.price / self.m2
        return None

    def add_warning(self, text: str) -> None:
        if text not in self.warnings:
            self.warnings.append(text)
