"""Contrato de una fuente.

Una fuente hace dos cosas:
- `fetch(ctx)`: recorre los listados y produce *stubs* (Listing con lo que se ve en el listado).
- `enrich(ctx, stub)`: descarga la ficha y devuelve uno o varios Listing completos
  (varios cuando una subasta tiene lotes). Lista vacía si el anuncio ya no existe.

El runner (cli.py) decide si hace falta llamar a `enrich` según lo que ya hay en Supabase,
así que las fuentes no tocan la base de datos; solo usan `ctx.is_known` para parar la
paginación cuando dejan de aparecer anuncios nuevos.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Protocol

from ..config import Config
from ..http import Http
from ..models import Listing

log = logging.getLogger(__name__)


@dataclass
class SourceContext:
    cfg: Config
    http: Http
    is_known: Callable[[str], bool] = lambda _id: False


class Source(Protocol):
    name: str

    def fetch(self, ctx: SourceContext) -> Iterator[Listing]: ...

    def enrich(self, ctx: SourceContext, stub: Listing) -> list[Listing]: ...


def paginate(
    ctx: SourceContext,
    page_url: Callable[[int], str],
    parse: Callable[[str], list[Listing]],
    max_pages: int,
    stale_limit: int | None,
    label: str,
) -> Iterator[Listing]:
    """Recorre las páginas 1..max_pages de un listado y produce cada anuncio una sola vez.

    Para al llegar a un 404 o a una página sin anuncios. Si `stale_limit` no es None, para también
    tras `stale_limit` páginas seguidas sin anuncios nuevos (solo vale si el listado está ordenado
    por fecha de publicación).
    """
    stale = 0
    seen: set[str] = set()  # los destacados se repiten en varias páginas
    for page in range(1, max_pages + 1):
        resp = ctx.http.get(page_url(page))
        if resp.status_code == 404:
            break
        resp.raise_for_status()
        cards = parse(resp.text)
        if not cards:
            break
        new = [c for c in cards if not ctx.is_known(c.source_id)]
        log.info("%s p%d: %d anuncios, %d nuevos", label, page, len(cards), len(new))
        for c in cards:
            if c.source_id not in seen:
                seen.add(c.source_id)
                yield c
        stale = 0 if new else stale + 1
        if stale_limit is not None and stale >= stale_limit:
            break
