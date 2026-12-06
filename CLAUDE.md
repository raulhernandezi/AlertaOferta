# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Python CLI that scrapes Spanish property portals and the BOE auction portal and sends Telegram alerts
for homes well below market price. The owner uses it for house flipping (buy cheap, renovate, resell).
User-facing text (README, Telegram messages, config comments, CLI help) is in **Spanish**; keep it that way.

## Commands

```bash
uv sync                                   # install (dev group includes pytest, ruff, xlrd)
uv run pytest                             # all tests (offline, use saved HTML fixtures)
uv run pytest tests/test_sources.py::test_boe_lotes   # single test
uv run ruff check . && uv run ruff format .
uv run pisos run --dry-run -v             # live scrape, prints accepted + rejection reasons, no Supabase writes/Telegram
uv run pisos run -s boe                   # one source only (boe | pisoscom | solvia)
uv run pisos test-notify                  # needs TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID in .env
uv run pisos list --days 7 [--all]
uv run python scripts/build_municipios.py # regenerates data/municipios.csv (INE padrón API)
uv run python scripts/build_precios.py    # regenerates data/precios_mercado.csv (MIVAU €/m², quarterly)
uv run python scripts/build_web_data.py   # regenerates web/src/data/municipios.json from data/municipios.csv

# Frontend (web/, Node 22)
cd web && npm ci                          # install
npm run dev                               # http://localhost:5173 (needs web/.env, see Web frontend)
npm run lint && npm test && npm run build # oxlint, vitest (offline), tsc -b + vite build (what CI runs)
```

A live run is slow on first execution (polite 2–5 s delay per request per host; BOE needs 2 detail pages per
auction). Later runs skip anything already stored in Supabase. `pisos run` and `pisos list` need `SUPABASE_URL` /
`SUPABASE_SERVICE_KEY` in `.env` (without them: error + exit 1; never run against an empty DB, it would re-notify
everything).

## Architecture

Flow of one `pisos run` (`runner.py`):

```
Source.fetch() → stubs ─→ Pipeline.prefilter() ─→ already in Supabase with same price? → touch & skip
                                                └→ Source.enrich() → full Listing(s) → Pipeline.evaluate()
                                                   → SupabaseStorage.record() → should_notify() → Telegram → mark_notified() + flush
```

`SupabaseStorage` loads all known state in memory at start and uploads writes in batches (`flush()`/`commit()`).
Runner persistence rules (`runner._flush`): right after each successful Telegram send the notice state is
flushed (pending upserts + notice patches, single attempt) so a later failure can't cause a duplicate; each source flushes
at its end and the run flushes once more at the end, with retries (`FLUSH_RETRY_DELAYS`). A Supabase failure never
aborts other sources nor loses detected notices (pending state stays in memory); it is recorded in
`stats.errores["supabase"]`, reported on Telegram and `pisos run` exits 1. Delivery is at-least-once: if the
process dies between send and flush the notice can repeat. `--dry-run` only reads, never writes to Supabase (`--cache` is ignored there). Only one `pisos run` at a time: a local lock (`data/.run.lock`) prevents overlapping runs on the same
machine; runs from different machines can overwrite each other's notice state.
`SupabaseStorage` is the only persistence layer;
`sync.py` only keeps `listing_to_row`, `SyncError` and the batch constants it uses. State lives in Supabase
(`SUPABASE_URL` / `SUPABASE_SERVICE_KEY` in `.env`). The old SQLite DB was migrated once and survives only as a
local backup at `data/backup/pisos.db.pre-migracion` (ignored by VCS; don't delete it until the owner confirms).
**The service key is for the scraper only: never put it in `web/`, in the Pages secrets, or in the repo.**

- **`models.Listing`** is the single normalized type. Unknown fields stay `None`; `prefilter` ignores `None`
  so stubs with partial data (BOE search results have no price/municipio) still pass to `enrich`.
- **Sources** (`sources/`) implement `fetch(ctx)` + `enrich(ctx, stub) -> list[Listing]` and never touch the
  DB; they only call `ctx.is_known(id)` to stop paginating. Register new ones in `sources/__init__.py`
  `REGISTRY` and add a matching `fuentes.<name>` block in `config.py`/`config.yaml` (runner reads
  `cfg.fuentes.<name>.activa`). Parsers are pure functions (`parse_search`, `parse_list`, `parse_detail`…)
  tested against real HTML saved in `tests/fixtures/<source>/` — when a site changes, re-download a page there.
- **BOE** (`sources/boe.py`): POST search per province × state (PU, EJ), then `detalleSubasta.php?ver=1`
  (valor, tasación) and `ver=3` (bien: localidad, CP, situación posesoria, cargas). Multi-lot auctions
  expand to one Listing per lot with id `SUB-XXX#<n>`; `SupabaseStorage.has_prefix` handles that. m² is
  extracted from registry text, including Spanish number words (`sources/numbers.py`).
- **pisos.com** (`sources/pisoscom.py`): `/venta/pisos-<prov>/hasta-<max>/fecharecientedesde-desc/<page>/`.
  The INE municipality code comes from each card's `data-ga-ecom` (`P45/M45165/...`; leading zeros are
  dropped for Ávila: `P5/M5019` = 05019). Details are fetched only for candidates that survive prefilter.
  pisos.com intermittently serves detail pages without the description; `parse_detail` then falls back to
  the "características" block (plus card text) for hard exclusions and adds a warning "ocupación no verificada".
  Only a page with neither description nor features raises (block page) so it is retried next run.
  Bank servicers write "venta sin posesión" for occupied homes; that is a hard exclusion.
- **Pagination**: `sources/base.paginate()` walks pages until 404/empty page; with `stale_limit` it also stops
  after N pages without new ids (only valid for listings sorted by date, i.e. pisos.com).
- **Solvia** (`sources/solvia.py`, servicer): `/es/comprar/viviendas/<prov>?numeroPagina=N`. The server-rendered
  HTML ignores price/sort filters (they run client-side against `/api/`, which robots.txt disallows — don't use
  it), so each province is walked entirely and price is filtered in `prefilter`. The detail page's data is in
  `<script id="ng-state">` → `propertyBasicDetail` (`poblacion.id` = INE code; its `cp` field is NOT a postal
  code). m² use a dot decimal ("83.19 m2"), so don't use `parse_es_number` for them. Card labels:
  "EN SITUACIÓN ESPECIAL" → warning + tag `situacion_especial` (not excluded); "Venta flash" → tag `ventaflash`;
  label texts go into `description` so "SIN POSESIÓN" hits the text exclusions. Fixtures have `<style>` blocks and
  the `transfer-translate-es` ng-state entry stripped to keep them small.
- **Ruled-out portals** (see README for reasons): Idealista, Fotocasa, habitaclia, Servihabitat (robots.txt),
  Aliseda/Anticipa (ToS bans extraction), Altamira (403 anti-bot), Haya (unreachable). Don't add them.
  A new portal must allow listing paths in robots.txt, not ban automated access/extraction in its ToS, and serve
  plain HTML without a challenge.
- **Filters** (`filters/`), applied in order price → type → zone → text exclusions → occupancy → discount:
  - `geo.py`: `data/municipios.csv` contains only the target provinces; eligible = capital or ≥ `poblacion_min`.
    Names are matched via `text.canonical_place` ("Rozas de Madrid, Las" == "LAS ROZAS DE MADRID").
  - `occupancy.py` has three outcomes, keep them distinct: **hard exclusion** (okupa, ocupado, alquilado,
    inquilino, nuda propiedad, cesión de crédito/NPL, partial ownership like "25% VIVIENDA"),
    **warning only** (posesión no consta, no visitable, vivienda habitual / ocupada por el deudor,
    no photos), and **cesión de remate** → allowed but flagged `is_cesion_remate` (the owner explicitly
    wants these). Negated phrases ("sin okupas", "libre de inquilinos") are stripped before matching.
  - `market.py`: €/m² reference lookup order: manual `cp:<CP>` → manual `zona:<INE>:<text>` →
    manual INE code → MIVAU by INE → `prov:<code>` median (adds warning). Missing m² or reference never
    rejects a listing; it adds a warning.
- **Auctions in non-auction sources** (`filters/auction.py`, AO-32): `Pipeline.prefilter` first calls
  `auction.classify`, which marks a listing `is_auction` when title/description say "subasta", "cesión de remate"... (negations glued to the phrase like "sin subasta"/"fuera de subasta"/"no es subasta" are stripped, never
  skipping arbitrary words; "adquirido en subasta" is ignored). It sets `auction_fields["via_portal"]=True` (+ `origen` when guessable) and a warning (price is the
  portal's, no valor de subasta/cargas). From then on the auction rules apply (`subastas.valor_max`, descuento not
  enforced) and `format.py` words the line as "según el anuncio". Persisted via existing columns (`is_auction`,
  `origen`, `auction_fields`), no schema change. Already-stored listings are skipped by "touch & skip", so
  `pisos run --reevaluar [--dry-run] [-s src]` (`runner.reevaluar`) re-evaluates stored rows not yet marked as auction
  whose text matches, without scraping; it only notifies never-notified listings previously discarded for price whose stored text is complete (not the
  card's "..." snippet); other discarded→ok ones (e.g. discarded for occupancy) are saved as ok but flagged
  "SIN AVISAR" in the output for manual review. Existing warnings are kept.
- **Auction pricing**: effective price = valor de subasta + `cargas` (debts the buyer inherits), compared to
  `subastas.valor_max`, not `precio_max`. `descuento_min` is not enforced on auctions by default
  (`subastas.aplicar_descuento_min`) because judicial valor de subasta ≈ tasación.
- **BOE origin**: `boe.auction_origin()` → `auction_fields["origen"]` (judicial | notarial | aeat |
  administrativa) from "Tipo de subasta", falling back to the id prefix (SUB-J*, SUB-N*, SUB-AT, SUB-RC/GA…).
  The search uses origin "Todos", so AEAT and other administrations are already covered.
- **Telegram format** (`notify/format.py`): first line is searchable tags (`#subasta|#venta`, auction origin,
  `#banco` for `SERVICER_SOURCES`, `#remate`, `#estrella`, `#bajada`, `Listing.tags` from the source,
  `#<source>`); price, m²/€/m², vs-market and rooms (`#3hab`) each on their own line;
  location is `📍 #municipio_con_guiones_bajos`.
- **Notification policy** (`SupabaseStorage.should_notify`): once per listing, again only if price dropped by
  ≥ `aviso_bajada_precio` since the last alert. Rejected listings are stored too (status `descartado`) so
  their detail pages are not re-downloaded.

## Web frontend (`web/`) and Supabase

```
scraper (service key) ──▶ Supabase Postgres ◀── web/ (anon key) ── static build on GitHub Pages
```

- **Schema** (`supabase/schema.sql`, idempotent, applied by hand in the Supabase SQL Editor): `listings`
  (PK `source, source_id`; scraper state too: `status` ok|descartado, `reason`, `notified_at`,
  `last_notified_price`), `favorites` and `comments` (FK to `listings`; `user_name` 1-50 chars and FK to
  `usuarios.nombre`, `ON UPDATE CASCADE ON DELETE RESTRICT`, created `NOT VALID` so pre-existing rows don't block
  the migration), `usuarios` (closed list of users, AO-30; new users are added by SQL only).
  RLS: `anon` reads only `listings` with `status = 'ok'`; may select/insert/delete (no update) `favorites` and
  `comments` only for `ok` listings; may only select `usuarios`. `service_role` bypasses RLS. There is no login:
  the user picked from `usuarios` (kept in `localStorage`) only identifies, so anyone with the anon key can
  delete any comment (known, accepted limitation).
  A new persisted `Listing` field needs a column in `schema.sql` **and** in `listing_to_row` (PostgREST rejects
  unknown columns).
- **Stack**: React 19 + TypeScript + Vite, `@supabase/supabase-js`, oxlint, Vitest + Testing Library (jsdom,
  no network). No router. Env in `web/.env` (ignored by VCS; template `web/.env.example`): `VITE_SUPABASE_URL`,
  `VITE_SUPABASE_ANON_KEY` (public by design), optional `VITE_BASE` (subpath, `/AlertaOferta/` on Pages).
- **Layout** (`web/src/`): `lib/` pure logic + Supabase queries (`supabase.ts` client, `listings.ts`,
  `filters.ts`, `favorites.ts`, `comments.ts`, `detalle.ts`, `user.ts`) with their `*.test.ts`; `hooks/`;
  `context/`; `components/`; `badges.ts`/`format.ts` (display helpers), `detalleDatos.ts` (detail view data); `types.ts` (`Listing`); `App.tsx`/`main.tsx` (entry; fonts via `@fontsource-variable/*`, design tokens as CSS variables in `index.css`, mobile-first with `min-width` breakpoints at 640/1024/1440 px; `App` gates on the user name); `context/*ContextValue.ts` (context objects, kept apart from providers for fast refresh); `data/municipios.json` (generated by `scripts/build_web_data.py`: `provincia` is the
  2-digit INE code and `municipio` is `pretty_place(name)`, i.e. exactly what the scraper stores).
- **State patterns**: filters + order live in the URL query string (`useFilters`, `lib/filters.ts`
  `parseFiltros`/`serializarFiltros`, written with `history.replaceState`, re-read on `popstate`); the detail is a
  full **page view** (not a modal; no router because Pages only serves `index.html`) driven by
  `?anuncio=<source>:<source_id>` (`useClaveDetalle`); `components/Paginas.tsx` switches between the list and
  `ListingDetailHost` -> `ListingDetail` (comments are its `children`). The list stays mounted but `hidden` while a
  listing is open, and `lib/detalle.ts` saves scrollY + the focused element on open (`tomarContexto` on return);
  "Volver al listado" = `cerrarDetalle` (history.back when we pushed the entry, else drops the param), so filters in
  the URL and the browser Back button keep working; `useListings` paginates (`TAMANO_PAGINA`); `FavoritesProvider` loads all
  favorites once with optimistic add/remove (mounted with `key={user}`); `CommentsProvider` loads comment counts
  once, `CommentsThread` handles the per-listing thread; `UserProvider`/`useUser` load `usuarios` and hold the
  name (`NamePrompt` is a radio list; the app is gated until a name present in `usuarios` is chosen, a stale
  `localStorage` name is ignored). New filters: add to `Filtros`/`FILTROS_VACIOS`, parse/serialize, apply in
  `aplicarFiltros`.
- **CI** (`.github/workflows/ci.yml`, push to master + PRs, no secrets): Python job (`uv sync --locked`, pytest,
  `ruff check`, `ruff format --check`) and web job (`npm ci`, lint, test, build). **Pages**
  (`pages.yml`, push to master touching `web/**` or `pages.yml` itself, or manual `workflow_dispatch`): builds `web/` with `VITE_BASE=/AlertaOferta/` and
  secrets `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` (fails early if missing), then deploys to
  <https://raulhernandezi.github.io/AlertaOferta/>. Keep real URLs/keys out of the repo; docs use placeholders.
  **Scraper** (`scraper.yml`, AO-22): runs `uv run pisos run` on `schedule` only (`17 8-23/3 * * *`, `timezone: Europe/Madrid`; no `workflow_dispatch`, never `pull_request*`), with secrets `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`; `concurrency: scraper` (no cancel), `timeout-minutes: 45`, no `-v` (public logs). secrets are in step-level `env` only; the runner notifies on source/Supabase errors and a `failure() || cancelled()` step notifies on any failure (may duplicate); a separate `keepalive` job (`gh workflow enable`, the only one with `actions: write`) mitigates the 60-day schedule auto-disable (unofficial). The local WSL cron must be off. `docs/spike-scraper-en-actions.md` is the research behind it.

## Claude Code workflow (`.claude/`)

Tasks come from Jira (project AO) and run through agents; the procedures live in versioned skills/agents/hooks:

- **Skills** (`.claude/skills/`): `ciclo-pr` (orchestrator in the main session: pick task → implementer → reviewer →
  merge when CI is green → Jira "In test" → clean worktrees/branches), `jira-tarea` (implementer steps),
  `anadir-fuente`, `cambiar-esquema`, `operar-despliegue` (keys/secrets/Pages/scraper cron), `verificar-ui`.
- **Agents** (`.claude/agents/`): `implementador-jira` (worktree, background, never merges) and `revisor-pr`
  (comments on the PR, never fixes or merges).
- **Hooks** (`.claude/settings.json` → `.claude/hooks/`): `pr_merge_gate.py` blocks `gh pr merge` unless the PR's CI is
  green; `secret_scan.py` blocks `git commit`/`git push` that add keys/tokens (extra project patterns go in
  `.claude/local/secret_patterns.txt`).
- **Jira data is NOT in the repo**: URL, cloudId and transition ids live in `.claude/local/jira.md` (git-ignored; agents
  in worktrees don't see it, so the orchestrator passes it in the prompt). Never write them to versioned files.
- Claude never uploads secrets (`gh secret set`): the owner does it with `! …` (see `operar-despliegue`).

## Data files

`data/municipios.csv` and `data/precios_mercado.csv` are generated and committed. `data/precios_manual.csv` is
hand-edited by the owner (comment lines start with `#`). Logs and `data/backup/` are git-ignored.
The INE site omits the FNMT intermediate certificate; `build_municipios.py` fetches it from FNMT and still
verifies TLS — don't "fix" this by disabling verification.

## Constraints

- Don't scrape Idealista or Fotocasa (anti-bot + ToS); Idealista only via its official API if added.
- Tests (Python and web) must not hit the network.
- The Supabase service key never goes to the frontend, the Pages secrets or the repo; commit only placeholders.
