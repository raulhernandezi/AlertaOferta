# pisos-baratos

[![CI](https://github.com/raulhernandezi/AlertaOferta/actions/workflows/ci.yml/badge.svg)](https://github.com/raulhernandezi/AlertaOferta/actions/workflows/ci.yml)
CI en GitHub Actions (`.github/workflows/ci.yml`): en cada push a `master` y en cada PR ejecuta
pytest y ruff (Python) y lint, tests y build (`web/`), sin secretos ni red hacia los portales.

Alertas por Telegram de pisos muy por debajo de su precio de mercado, para house flipping.
Rastrea portales inmobiliarios y el Portal de Subastas del BOE en Madrid y sus provincias
colindantes (Toledo, Guadalajara, Cuenca, Segovia, Ávila), en capitales de provincia y
municipios de ≥ 20.000 habitantes.

## Qué filtra

| Criterio | Regla (configurable en `config.yaml`) |
|---|---|
| Precio | ≤ 90.000 € (★ si ≤ 85.000 €). En subastas: valor de subasta **+ cargas que se heredan** ≤ 120.000 € |
| Descuento | €/m² del anuncio frente al valor tasado medio del municipio; se exige ≥ 20 % (en subastas es informativo) |
| Zona | 6 provincias; capitales o municipios ≥ 20.000 hab. (padrón INE) |
| Ocupación | Fuera: okupas, ocupado, alquilado/inquilinos, nuda propiedad, cesión de crédito/NPL, cuotas parciales (pro indiviso, "25 % vivienda") |
| Avisos (no excluyen) | Posesión "no consta", no visitable, vivienda habitual u ocupada por el deudor, sin fotos, sin m² |
| Cesión de remate | Pasa, etiquetada ⚖️ con lista de comprobaciones |

## Fuentes

| Fuente | Qué trae | Tags |
|---|---|---|
| **Subastas BOE** | Todas las procedencias del portal: judiciales, notariales, AEAT, otras administraciones tributarias (diputaciones, CCAA) y administrativas generales | `#subasta` + `#judicial` / `#notarial` / `#aeat` / `#administrativa` |
| **pisos.com** | Particulares y agencias | `#venta` |
| **Solvia** | Inmuebles de bancos y fondos (incluye ventas flash) | `#venta #banco`, `#ventaflash`, `#situacion_especial` |

Solvia marca algunos inmuebles «en situación especial» sin explicar el motivo; suele ser
ocupación o una incidencia jurídica (p. ej. venta de una parte de la nuda propiedad). No se
descartan, pero llevan aviso: pregunta antes de visitar u ofertar.

### Portales que no se rastrean, y por qué

Criterio para añadir un portal: su robots.txt permite las páginas de listado y ficha, sus
condiciones no prohíben el acceso automatizado ni la extracción de contenidos, y sirve HTML
normal (sin captcha ni bloqueo anti-bot).

- **Idealista, Fotocasa, habitaclia**: anti-bot y condiciones de uso. Idealista solo vía su API oficial.
- **Servihabitat**: su robots.txt excluye los listados (`/venta`).
- **Aliseda / Anticipa**: su aviso legal prohíbe expresamente la «extracción y/o reutilización».
- **Altamira**: bloquea a clientes automáticos (403).
- **Haya**: no respondía (diciembre de 2026). Parte de su cartera aparece ya en Solvia.
- **Seguridad Social (TGSS)**: no usa el portal de subastas del BOE; publica en
  www.seg-social.es («compra y venta de inmuebles») y en anuncios del BOE en PDF. Su sede
  electrónica ofrece una suscripción gratuita de avisos por email.

## Instalación

Requiere [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env   # y rellenar (ver Telegram)
uv run pisos test-notify
uv run pisos run --dry-run -v   # prueba sin guardar ni enviar (nunca escribe en Supabase)
```

### Telegram

1. En Telegram, habla con **@BotFather** → `/newbot` → copia el token en `TELEGRAM_BOT_TOKEN`.
2. Escribe cualquier cosa a tu bot y abre
   `https://api.telegram.org/bot<TOKEN>/getUpdates`; el número en `"chat":{"id": ...}` va en
   `TELEGRAM_CHAT_ID`. (Para un grupo: añade el bot al grupo; el id empieza por `-`.)

## Uso

```bash
uv run pisos run                 # pasada normal: guarda en Supabase y avisa por Telegram
uv run pisos run -s boe          # solo una fuente (boe | pisoscom | solvia)
uv run pisos run --dry-run -v    # muestra aceptados y motivos de descarte, sin guardar ni enviar (nunca escribe en Supabase)
uv run pisos run --dry-run --cache  # (--cache se ignora: un dry-run no escribe nunca)
uv run pisos list --days 7       # lo aceptado esta semana (--all incluye descartados)
```

Hace falta `SUPABASE_URL` y `SUPABASE_SERVICE_KEY` en `.env` (ver más abajo): sin ellas `pisos run` y
`pisos list` terminan con error, para no ejecutar contra una base vacía y volver a avisar de todo. Si Supabase
falla durante la pasada, los avisos ya enviados se guardan igualmente en cuanto se puede, las demás fuentes
siguen y el comando termina con código 1. Ejecuta **un solo `pisos run` a la vez** (en la misma máquina se
bloquea con `data/.run.lock`; desde dos máquinas podrían duplicarse avisos).

Se avisa una vez por anuncio, y otra vez si baja de precio ≥ 5 %. La primera ejecución es
lenta (descarga muchas fichas con pausas de 2–5 s entre peticiones); las siguientes solo
procesan lo nuevo.

## Ejecución periódica en WSL

WSL no arranca `cron` por defecto. Opción A (systemd en WSL):

```bash
sudo tee -a /etc/wsl.conf <<'EOF'
[boot]
systemd=true
EOF
# en PowerShell: wsl --shutdown ; vuelve a abrir WSL
crontab -e
# cada 3 horas entre las 8 y las 23:
0 8-23/3 * * * cd ~/workspace/pisos-baratos && ~/.local/bin/uv run pisos run >> data/cron.log 2>&1
```

Opción B: Programador de tareas de Windows con la acción
`wsl.exe -e bash -lc "cd ~/workspace/pisos-baratos && ~/.local/bin/uv run pisos run >> data/cron.log 2>&1"`.

Solo rastrea mientras el PC está encendido.

## Web / Supabase

La web de anuncios usa [Supabase](https://supabase.com) (Postgres, **plan Free**) como base de datos:
el scraper escribe con la service key y el frontend estático solo lee/escribe con la anon key.

1. Alta del proyecto: en <https://supabase.com/dashboard> → *New project* (organización en plan
   Free, nombre `pisos-baratos`, región de Europa). El proyecto actual es `egimuxzpwvtkpfghyfsy`
   (región `eu-west-3`, París).
2. Esquema: abre *SQL Editor*, pega el contenido de [`supabase/schema.sql`](supabase/schema.sql) y
   ejecútalo. Es idempotente: se puede relanzar sin romper nada. Crea `listings`, `favorites` y
   `comments`, sus índices y las políticas RLS.
3. Claves: *Project Settings → API*. Ahí están la **Project URL**, la clave **anon / publishable** y la
   clave **service_role**.

Valores para el frontend (la anon key es pública por diseño; los permisos los limita RLS):

```
URL:  https://egimuxzpwvtkpfghyfsy.supabase.co
anon: sb_publishable_NSS0UKzPFet1xCeySSFFSA_WQK0VOAv
```

La **service_role key se salta RLS: va SOLO en el `.env` del scraper**, nunca en el frontend ni en git:

```
SUPABASE_URL=https://egimuxzpwvtkpfghyfsy.supabase.co
SUPABASE_SERVICE_KEY=<service_role key del Dashboard>
```

`listings` guarda también el estado del scraper (anuncios descartados con su motivo en `reason`,
`notified_at` y `last_notified_price` del último aviso). La política RLS deja a `anon` leer solo las
filas con `status = 'ok'`: los descartados solo los ve la service key. Favoritos y comentarios
solo se pueden ver, crear o borrar sobre anuncios `ok`.

**Cada campo nuevo de `Listing` que deba persistirse exige una migración** (columna en
`supabase/schema.sql` + `listing_to_row`); PostgREST rechaza columnas desconocidas.

Permisos: `anon` solo lee `listings` (solo `status = 'ok'`); puede leer, crear y borrar `favorites` y `comments` (sin
editar). Al no haber login, cualquiera con la anon key puede tocar favoritos y comentarios
(decisión asumida: app privada).

### Migración única de `data/pisos.db` a Supabase

```bash
uv run pisos migrate-sqlite --dry-run   # cuenta por estado (ok / descartado / avisados), sin enviar nada
uv run pisos migrate-sqlite             # sube todo y muestra cuántos anuncios sube por estado
```

Sube **todo** lo de SQLite: anuncios `ok`, descartados (con su motivo, para no volver a descargar sus
fichas) y el estado de avisos (`notified_at`, `last_notified_price`). **Ejecútala antes del primer
`pisos run` contra Supabase**; si no, se volvería a avisar por Telegram de anuncios ya notificados.
Es reejecutable: hace upsert por `(source, source_id)`, nunca pisa con NULL un aviso que ya exista en
Supabase (conserva el más reciente) ni acorta `first_seen`/`last_seen`. Normaliza provincia y municipio
con `data/municipios.csv`, igual que `pisos sync`. El contenido de las filas y su `status` se toman de
SQLite, así que no la relances después de que `pisos run` haya actualizado anuncios en Supabase.
Se puede retirar junto con SQLite.

## Datos de referencia

- `data/municipios.csv` — población por municipio (INE, padrón). Regenerar si cambias
  provincias: `uv run python scripts/build_municipios.py`.
- `data/precios_mercado.csv` — €/m² tasado de vivienda de más de 5 años, municipios > 25.000 hab.
  (Ministerio de Vivienda, trimestral) + mediana provincial como respaldo. Actualizar cada
  trimestre: `uv run python scripts/build_precios.py`.
- `data/precios_manual.csv` — tus propios valores por municipio (código INE) o por código
  postal (`cp:28021`). Tienen prioridad. **Recomendado para Madrid capital**: la media de la
  ciudad (~5.400 €/m²) hace que casi todo parezca un chollo; pon valores por código postal
  de los barrios que te interesen.

## Aviso

Las alertas son un filtro, no un análisis. Una subasta o una cesión de remate requiere
revisar el procedimiento, cargas, posesión y deudas con un abogado antes de comprometer dinero.
