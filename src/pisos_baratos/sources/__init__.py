"""Registro de fuentes. Añadir una fuente = un módulo con fetch/enrich + una línea aquí."""

from .base import Source, SourceContext
from .boe import BoeSource
from .pisoscom import PisoscomSource
from .solvia import SolviaSource

REGISTRY: dict[str, type] = {
    BoeSource.name: BoeSource,
    PisoscomSource.name: PisoscomSource,
    SolviaSource.name: SolviaSource,
}

__all__ = ["REGISTRY", "Source", "SourceContext"]
