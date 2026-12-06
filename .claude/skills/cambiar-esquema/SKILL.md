---
name: cambiar-esquema
description: Procedimiento para modificar el esquema de Supabase (supabase/schema.sql, políticas RLS, listing_to_row, frontend y migración real). Úsala cuando haya que añadir una columna persistida, una tabla o cambiar políticas.
---

# Cambiar el esquema de Supabase

Contexto: el scraper (service key, salta RLS) escribe `listings`; la web (clave anon) solo lee `listings` con `status = 'ok'` y puede select/insert/delete en `favorites` y `comments` solo sobre anuncios `ok`. No hay UPDATE para anon.

1. Edita `supabase/schema.sql` de forma **idempotente** (`create table if not exists`, `add column if not exists`, `drop policy if exists` + `create policy`). Una columna nueva sobre datos existentes: nullable o con default razonable; nada de `NOT NULL` sin default si ya hay filas.
2. Si el campo se persiste desde `Listing`: añádelo también en `listing_to_row` (`src/pisos_baratos/sync.py`) y donde `SupabaseStorage` reconstruya el estado. PostgREST rechaza columnas desconocidas (HTTP 400) y, al revés, una columna que el código no envía queda `NULL`.
3. RLS: toda tabla nueva con `enable row level security`; nunca `using (true)` para escritura sin pensar en quién puede llamarla con la clave pública (recuerda que cualquiera que abra la web la tiene). Las FK comprueban sin pasar por RLS: usa `exists(... status='ok')` en las políticas, como en `favorites`/`comments`.
4. Índices para cada filtro/orden nuevo del listado (ver `listings_effective_price_idx` y `(status, first_seen desc)`).
5. Frontend: `web/src/types.ts`, `lib/listings.ts` (select/filtros) y tests; si cambia la forma de las consultas, el mock `scripts/verificar_ui/mock_postgrest.mjs`.
6. Aplica a la base real con la herramienta MCP de Supabase (`apply_migration`, con nombre `aoNN_descripcion`) **solo con aprobación del usuario** si hay riesgo para datos; antes mira las tablas con `list_tables`. Después pasa `get_advisors` (seguridad) y comprueba con la clave anon que lo que debe estar cerrado lo está (p. ej. un `curl` con la publishable sin `status=eq.ok` no ve descartados).
7. Tests Python sin red (`httpx.MockTransport`) y `uv run pytest`; documenta en CLAUDE.md/README si cambia el contrato.
