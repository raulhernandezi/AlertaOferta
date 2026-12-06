# pisos-baratos

[![CI](https://github.com/raulhernandezi/AlertaOferta/actions/workflows/ci.yml/badge.svg)](https://github.com/raulhernandezi/AlertaOferta/actions/workflows/ci.yml)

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
| Subasta en portales de venta | Si el texto de un anuncio de pisos.com, Solvia, etc. dice "en proceso de subasta", "subasta judicial", "cesión de remate"... se trata como subasta (`#subasta`, tope de subastas, origen). Frases negadas ("sin subasta", "fuera de subasta") no cuentan. El aviso lo indica: el precio es el publicado, sin valor de subasta ni cargas verificados |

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
cp .env.example .env   # rellena Telegram y Supabase en los pasos siguientes (las líneas SUPABASE_* vienen comentadas: descoméntalas)
```

Orden para montarlo todo desde cero (cada paso solo necesita los anteriores):

1. `uv sync` y `cp .env.example .env`.
2. Telegram (abajo) y `uv run pisos test-notify`.
3. Proyecto Supabase y `supabase/schema.sql`, y `SUPABASE_URL` / `SUPABASE_SERVICE_KEY` en `.env`: ver
   [Web](#web-scraper--supabase--frontend). **`pisos run` (también con `--dry-run`) y `pisos list` ya
   necesitan estas credenciales**: el estado del scraper vive en Supabase.
4. Primera prueba: `uv run pisos run --dry-run -v` (no guarda ni envía nada; nunca escribe en Supabase) y
   después `uv run pisos run`.
5. `web/.env` y desarrollo local; secrets y despliegue en Pages.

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
uv run pisos run --reevaluar --dry-run  # sin rastrear: qué cambiaría al re-evaluar lo guardado cuyo texto indica subasta
uv run pisos run --reevaluar     # lo aplica; solo avisa de lo descartado antes por precio con texto completo (el resto queda en ok marcado «SIN AVISAR»)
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

## Ejecución automática en GitHub Actions

El scraper corre solo en GitHub Actions (`.github/workflows/scraper.yml`): cada 3 horas entre las 8 y las 23
(hora de Madrid; cron `17 8-23/3 * * *` con `timezone: Europe/Madrid`) ejecuta `uv run pisos run`. Solo se
dispara por calendario (no hay ejecución manual). El estado vive en Supabase, así que no hace falta guardar nada
entre pasadas. Si el cron se retrasa o se omite alguna vez, la siguiente pasada recoge lo pendiente.

**Secrets necesarios** (Settings > Secrets and variables > Actions, o `gh secret set <NOMBRE>`):
`SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`. El workflow comprueba al
principio que existen y falla con un mensaje claro si falta alguno.

**Importante: desactiva el cron local de WSL** (`crontab -e`, comenta la línea y comprueba con `crontab -l`; o
quita la tarea de Windows) para no tener dos planificadores a la vez: el lock `data/.run.lock` no protege entre
máquinas y los avisos podrían duplicarse.

Gestión con `gh`:

```bash
gh run list --workflow scraper.yml        # últimas pasadas
gh run view <id> --log                    # log de una pasada
gh workflow disable scraper.yml           # parar el scraper automático
gh workflow enable scraper.yml            # volver a activarlo
```

- **Avisos de fallo**: si `pisos run` falla durante la pasada (fuentes, Supabase), el propio scraper avisa por
  Telegram. Además, un paso final avisa con el enlace a la pasada ante cualquier fallo o cancelación (dependencias,
  Supabase que no abre, timeout), así que a veces recibirás dos avisos. Con `timeout-minutes` GitHub cancela el
  job y los pasos con `cancelled()` deberían ejecutarse, pero no lo he podido comprobar en un run real. Si faltan
  los secrets de Telegram no hay aviso por esta vía; solo el email que GitHub envía por los fallos de workflows
  programados.
- **Logs públicos**: el repo es público, así que cualquiera ve los logs. El workflow no usa `-v` ni vuelca el
  entorno; los secrets se enmascaran. Nunca añadas `set -x` ni imprimas variables.
- **Límite de 60 días**: GitHub desactiva los `schedule` de repos públicos tras 60 días sin actividad en el repo,
  sin avisar. Un job aparte tras cada pasada ejecuta `gh workflow enable scraper.yml` (único con permiso `actions: write`), que según se
  informa cuenta como actividad y evita la desactivación, pero **no es una garantía oficial**. Si dejara de haber
  avisos, mira la pestaña Actions y reactiva el workflow a mano. No hay latido externo.
- **Bloqueo de IP**: los portales podrían bloquear las IP de GitHub (Azure); en ese caso la pasada falla y
  avisa como cualquier otro error.

## Ejecución periódica en WSL (alternativa)

Ya no es la vía principal; úsala solo si desactivas el workflow de Actions (nunca las dos a la vez).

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

## Web: scraper + Supabase + frontend

### Arquitectura

```
pisos run (scraper, Python)  ──service key──▶  Supabase (Postgres)  ◀──anon key──  web/ (React, estática)
                                                                                    └─ GitHub Pages
```

- El **scraper** escribe en Supabase con la **service_role key** (se salta RLS). No hay paso de
  sincronización aparte: `pisos run` guarda cada anuncio al procesarlo.
- La **web** (`web/`, React + TypeScript + Vite) es estática, se sirve desde GitHub Pages y solo usa la
  **anon / publishable key**, que es pública por diseño: lo que puede hacer lo limita RLS.
- La **service key nunca va al frontend ni al repositorio** (ni en `web/.env`, ni en secrets de Pages).

### 1. Crear el proyecto Supabase

1. En <https://supabase.com/dashboard> → *New project* (plan Free, nombre `pisos-baratos`, región de Europa).
   El identificador del proyecto (`<ref-del-proyecto>`) aparece en la URL del Dashboard.
2. *SQL Editor* → pega el contenido de [`supabase/schema.sql`](supabase/schema.sql) y ejecútalo. Es
   idempotente: se puede relanzar sin romper nada. Crea `listings`, `favorites` y `comments`, sus índices y
   las políticas RLS.
3. *Project Settings → API*: ahí están la **Project URL**, la clave **anon / publishable** y la clave
   **service_role**.

Qué permite RLS a la clave anon (la que lleva el frontend):

| Tabla | Lectura | Alta | Borrado | Edición |
|---|---|---|---|---|
| `listings` | solo filas con `status = 'ok'` | no | no | no |
| `favorites`, `comments` | solo de anuncios `ok` | sí (sin login) | sí | no |
| `usuarios` | todas las filas | no | no | no |

Los anuncios descartados (con su motivo en `reason`) y el estado de avisos (`notified_at`,
`last_notified_price`) viven en la misma tabla `listings`, pero solo los ve la service key. En la web no hay
login: al entrar se elige uno de los usuarios de la tabla `usuarios` (lista cerrada; se guarda en el
navegador), y eso solo **identifica**, no autentica. `favorites.user_name` y `comments.user_name` son FK a
`usuarios.nombre`, así que la base rechaza nombres fuera de la lista. Para dar de alta a alguien: en el SQL Editor,
`insert into public.usuarios (nombre) values ('Nombre');`. Para renombrar: `update public.usuarios set nombre = 'Nuevo'
where nombre = 'Antiguo';` (arrastra favoritos y comentarios). No se puede borrar un usuario con favoritos o
comentarios.

### 2. Variables de entorno

**Scraper** (`.env` en la raíz, ignorado por git; plantilla en `.env.example`):

```
SUPABASE_URL=https://<ref-del-proyecto>.supabase.co
SUPABASE_SERVICE_KEY=<clave service_role del Dashboard>
```

Sin ellas `pisos run` y `pisos list` terminan con error (para no ejecutar contra una base vacía y volver a
avisar de todo). `--dry-run` nunca escribe en Supabase.

**Frontend** (`web/.env`, ignorado por git; plantilla en `web/.env.example`):

```
VITE_SUPABASE_URL=https://<ref-del-proyecto>.supabase.co
VITE_SUPABASE_ANON_KEY=<clave anon / publishable>
# VITE_BASE=/AlertaOferta/   (solo al servir bajo un subpath; por defecto «/»)
```

Si faltan las dos primeras, la app muestra un error claro al arrancar.

**Rotación de claves.** Si rotas la clave anon/publishable: actualiza el secret `VITE_SUPABASE_ANON_KEY`
(y relanza el workflow de Pages) **y** tu `web/.env` local. Si rotas la service key (Dashboard de Supabase →
*Project Settings → API Keys*): actualiza `SUPABASE_SERVICE_KEY` en el `.env` del scraper y donde se ejecute el
cron; nunca en GitHub Pages ni en `web/`.

### 3. Cargar datos

```bash
uv run pisos run            # rastrea, guarda en Supabase y avisa por Telegram
uv run pisos run -s boe     # solo una fuente
```

La primera pasada es lenta (ver «Uso»). Los anuncios `ok` aparecen en la web en cuanto se guardan. **Cada
campo nuevo de `Listing` que deba persistirse exige una migración**: columna en `supabase/schema.sql` y en
`listing_to_row` (PostgREST rechaza columnas desconocidas).

### 4. Desarrollo local de la web

Requiere Node 22.

```bash
cd web
cp .env.example .env     # y rellenar con la URL y la anon key
npm ci
npm run dev              # http://localhost:5173
```

Tests, lint y build (lo mismo que ejecuta el CI):

```bash
cd web && npm run lint && npm test && npm run build   # tests sin red; build comprueba tipos y genera dist/
```

Más detalle (variables, identificación, estructura) en [`web/README.md`](web/README.md).

### 5. Despliegue en GitHub Pages

El workflow `.github/workflows/pages.yml` construye `web/` y lo publica en
<https://raulhernandezi.github.io/AlertaOferta/> en cada push a `master` que toque `web/**` o el propio `pages.yml`, y a
mano desde *Actions → Run workflow* (`workflow_dispatch`). Configuración, una sola vez:

1. Secrets del repositorio (nunca en el código): `gh secret set VITE_SUPABASE_URL` y
   `gh secret set VITE_SUPABASE_ANON_KEY` (te pedirá el valor), o *Settings → Secrets and variables →
   Actions*. Solo la anon key: **jamás la service key**. Si falta alguno, el workflow falla al principio con
   un mensaje claro.
2. *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. Lanza el workflow o haz push a `master`. Si rotas la clave, actualiza el secret y relánzalo.

### CI

`.github/workflows/ci.yml` se ejecuta en cada push a `master` y en cada PR, sin secretos ni red hacia los
portales: job Python (`uv sync --locked`, `pytest`, `ruff check`, `ruff format --check`) y job web
(`npm ci`, `lint`, `test`, `build`). Para reproducirlo en local:

```bash
uv sync && uv run pytest && uv run ruff check . && uv run ruff format --check .
```

### Datos de municipios para los desplegables

`web/src/data/municipios.json` (provincias y municipios de los filtros) se genera desde
`data/municipios.csv`. Regéneralo si cambian las provincias o el CSV:

```bash
uv run python scripts/build_web_data.py
```

### Limitaciones conocidas

- **Sin login**: cualquiera que tenga la anon key (va en el JS público) puede leer, crear y borrar
  favoritos y comentarios de cualquier usuario de la lista, incluido borrar comentarios ajenos. Decisión asumida: app
  de uso privado. Lo que nunca expone es `listings` descartados ni escritura en `listings`.
- Un solo `pisos run` a la vez (ver «Uso»).

### Copia local de la base antigua

El estado ya no se guarda en local: antes vivía en un SQLite que se migró una vez a Supabase. La copia
antigua se conserva en `data/backup/pisos.db.pre-migracion` (ignorada por git) hasta confirmar que todo
funciona; después puedes borrarla.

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
