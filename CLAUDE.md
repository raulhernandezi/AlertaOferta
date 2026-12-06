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
uv run pisos run --dry-run -v             # live scrape, prints accepted + rejection reasons, no DB/Telegram
uv run pisos run -s boe                   # one source only (boe | pisoscom | solvia)
uv run pisos test-notify                  # needs TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID in .env
uv run pisos list --days 7 [--all]
uv run python scripts/build_municipios.py # regenerates data/municipios.csv (INE padrón API)
uv run python scripts/build_precios.py    # regenerates data/precios_mercado.csv (MIVAU €/m², quarterly)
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
`SupabaseStorage` is the only persistence layer: SQLite (`Storage`), `pisos sync` and `pisos migrate-sqlite` were removed (AO-29).
The scraper state lives in Supabase (`SUPABASE_URL` / `SUPABASE_SERVICE_KEY` in `.env`); `sync.py` only keeps `listing_to_row`, `SyncError` and the batch constants used by `SupabaseStorage`.
The old SQLite DB was migrated once (AO-28) and is kept only as a local backup at `data/backup/pisos.db.pre-migracion` (git-ignored; don't delete it until the owner confirms everything works).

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

## Data files

`data/municipios.csv` and `data/precios_mercado.csv` are generated and committed. `data/precios_manual.csv` is
hand-edited by the owner (comment lines start with `#`). Logs and `data/backup/` are git-ignored.
The INE site omits the FNMT intermediate certificate; `build_municipios.py` fetches it from FNMT and still
verifies TLS — don't "fix" this by disabling verification.

## Constraints

- Don't scrape Idealista or Fotocasa (anti-bot + ToS); Idealista only via its official API if added.
- Tests must not hit the network.
