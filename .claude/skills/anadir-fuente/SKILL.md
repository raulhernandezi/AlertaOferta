---
name: anadir-fuente
description: Cómo añadir un nuevo portal inmobiliario o de subastas al scraper pisos (criterios legales, registro, configuración, parsers puros, fixtures y tests). Úsala cuando el usuario pida una nueva fuente o portal.
---

# Añadir una fuente nueva

1. **Criterios de admisión** (todos): el `robots.txt` permite las rutas de listado; los ToS no prohíben el acceso automatizado ni la extracción; sirve HTML plano sin desafío anti-bot. Descartados y no reintentar: Idealista, Fotocasa, habitaclia, Servihabitat, Aliseda/Anticipa, Altamira, Haya (razones en el README). Si dudas, pregunta al usuario antes de escribir código.
2. **Fuente** en `src/pisos_baratos/sources/<nombre>.py` implementando `fetch(ctx)` y `enrich(ctx, stub) -> list[Listing]`. Las fuentes nunca tocan la base de datos; solo `ctx.is_known(id)` para dejar de paginar. Parsers como funciones puras (`parse_search`, `parse_list`, `parse_detail`…). Paginación con `sources/base.paginate()` (`stale_limit` solo si el listado está ordenado por fecha). Respeta el retardo educado entre peticiones.
3. **Registro**: añade la clase a `REGISTRY` en `sources/__init__.py` y un bloque `fuentes.<nombre>` en `config.py` y `config.yaml` (el runner lee `cfg.fuentes.<nombre>.activa`).
4. **Datos normalizados**: devuelve `models.Listing` con campos desconocidos a `None`; el código INE del municipio (cinco dígitos, con cero a la izquierda en provincias < 10) permite el filtro de zona y la referencia de mercado. Si es un servicer bancario, inclúyelo en `SERVICER_SOURCES` (etiqueta `#banco`).
5. **Tests offline**: descarga páginas reales a `tests/fixtures/<nombre>/` (recorta `<style>` y blobs grandes) y prueba cada parser contra ellas. Ningún test toca la red.
6. **Prueba real mínima**: `uv run pisos run --dry-run -s <nombre> -v` (necesita `SUPABASE_URL` y `SUPABASE_SERVICE_KEY` en `.env` solo para leer; no escribe). Revisa los motivos de rechazo.
7. Actualiza el README (lista de fuentes) y, si cambia el esquema, usa la skill `cambiar-esquema`.
