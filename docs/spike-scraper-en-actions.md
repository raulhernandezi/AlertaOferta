# Spike AO-21: ¿ejecutar el scraper en GitHub Actions?

> **Implementado (AO-22)**: `.github/workflows/scraper.yml`, solo `schedule` (sin fase manual ni latido externo, por decisión del dueño). Ver README.

Fecha: 2026-12-06. Solo investigación: no se implementa nada (eso es AO-22) y no se ha hecho ninguna
petición a los portales. Las cifras de duración son **estimaciones** a partir de la configuración y de las
dry-runs recientes; no hay logs de cron en el repo.

## Recomendación

**Viable con condiciones.** El estado ya no es problema (vive en Supabase) y los minutos tampoco: en repo
privado caben (54 %) y en **repo público (decisión del dueño) los runners estándar son gratis**. El riesgo
real es doble: (a) que los portales bloqueen las IP de datacenter (Azure) de GitHub, que solo se sabe
probando; (b) al ser público, el `schedule` **se desactiva solo a los 60 días sin actividad en el repo y sin
avisar**, por lo que un latido externo pasa a ser **recomendable** (ver "Si el repo es público").
Plan: probar primero con un workflow manual `workflow_dispatch` en dry-run (AO-22, fase 1). Si BOE,
pisos.com y Solvia responden bien desde el runner, activar el `schedule` con latido; si no, **no migrar** y
dejar el cron en WSL. Mientras tanto no se cambia nada.

## 1. Duración y presupuesto de minutos

Hoy el cron de WSL corre `0 8-23/3 * * *` (README): 8, 11, 14, 17, 20 y 23 h, es decir **6 ejecuciones/día,
~180/mes**, y solo si el PC está encendido.

Peticiones de una pasada en régimen normal (retardo 2-5 s, media ~3,5 s por petición al mismo host;
`config.yaml`):

| Fuente | Peticiones aproximadas | Notas |
|---|---|---|
| BOE | 12 búsquedas (6 provincias x 2 estados) + 2 fichas por subasta nueva | ~80 subastas vistas |
| pisos.com | ~3 páginas x 6 provincias (corta tras 2 páginas sin novedades) + fichas nuevas | ~390 vistos |
| Solvia | ~16-20 páginas de listado (recorre cada provincia entera; ~314 anuncios) + fichas nuevas | no se puede filtrar por precio |

Total ~50-60 peticiones de listado + 10-30 de fichas nuevas, por ~3,5 s: **~4-8 min por pasada** (estimación
central 5 min), más ~0,5 min de `uv sync`. Una pasada "en frío" (todo nuevo, ~860 peticiones) serían ~50 min,
pero con Supabase poblado no ocurre salvo que se pierda el estado.

Límites (documentación oficial de GitHub):

- Plan Free, repos privados: **2000 min/mes** (equivalen a 12 USD de cómputo a 0,006 USD/min en Linux de
  2 núcleos). Pasado el cupo, el uso se bloquea si no hay método de pago. Hay avisos por email al 90 % y 100 %.
  El redondeo por job al minuto no está confirmado en la página de facturación consultada; con un solo job
  por pasada el efecto es <1 min por ejecución (<30 min/mes), irrelevante para el cálculo.
- Duración máxima de un job en runner de GitHub: **6 h**. Sobra de largo; poner `timeout-minutes: 30` para
  que un cuelgue no gaste cupo.

Capacidad: con ~6 min facturables por pasada, 6 pasadas/día x 30 = **~1080 min/mes (54 %)**. Hasta ~9
pasadas/día (~1620 min) cabe con margen; 12/día (12 x 30 x 6 = 2160 min) **supera** el cupo (con pasadas de
5 min serían 1800, el 90 %). Mantener la frecuencia actual (cada 3 h) es cómodo. En repo público este límite
deja de aplicar.

## 2. Riesgo de bloqueo por IP de datacenter

- Los runners de GitHub corren sobre Azure. Los antibots (Cloudflare y similares) marcan por defecto muchos
  rangos de datacenter; hay casos documentados de sitios que bloquean IP de GitHub Actions (p. ej. Wikimedia,
  en una tarea de Phabricator). Es una referencia genérica: **no hay evidencia pública específica** de
  pisos.com, Solvia ni BOE.
- Del repo (README/CLAUDE.md): Altamira ya devuelve 403 a clientes automáticos y Haya no responde, es decir,
  parte del sector bancario aplica antibots; pisos.com ya sirve a veces fichas sin descripción (posible
  degradación anti-bot). BOE es un portal público de la Administración y es el de menor riesgo. Los
  robots.txt y ToS ya se revisaron al añadir cada fuente y no cambian por ejecutar desde otra IP; no se debe
  añadir ningún proxy ni evasión para sortear un bloqueo.
- **Comprobación barata y segura**: workflow `workflow_dispatch` (sin `schedule`) que ejecute
  `uv run pisos run --dry-run -v -s boe` y luego `-s solvia` y `-s pisoscom`, una vez cada una. El dry-run no
  escribe en Supabase ni envía Telegram. Criterio de éxito: sin 403/429/captcha y con un número de anuncios
  parecido al de las dry-runs locales (BOE 80, pisos.com 390, Solvia 314). Repetirlo en 2-3 horas distintas
  (las IP de runner cambian). Son pocas peticiones por fuente, con la carga normal sobre los portales.

## 3. `schedule` de Actions

- Docs oficiales: el evento "puede retrasarse en periodos de mucha carga" y bajo carga alta "algunos jobs en
  cola pueden descartarse" (sin aviso de fallo). Conviene evitar el minuto 0 de cada hora, el más cargado:
  usar un minuto como `17`. Hay reportes de la comunidad (no oficiales) de retrasos de horas y días
  omitidos; lo habitual son minutos.
- Intervalo mínimo 5 min. Zona horaria **UTC** por defecto. La doc oficial (sintaxis de workflows) permite
  `timezone` con un nombre IANA dentro de `on.schedule`, p. ej. `- cron: '17 8-23/3 * * *'` con
  `timezone: "Europe/Madrid"`; así se evita el desfase de horario de verano/invierno (en un salto de hora
  primaveral, las horas omitidas avanzan a la siguiente válida).
- Solo corre sobre la **rama por defecto** (`master`).
- Desactivación a los 60 días sin actividad: la documentación lo limita a repositorios **públicos**. Con el
  repo privado no aplicaba; **al hacerlo público sí** (ver sección "Si el repo es público").
- Los avisos de fallo de `schedule` van al usuario que editó por última vez el cron del workflow.
- Una pasada omitida solo retrasa avisos: cada pasada recoge lo pendiente. Para detectarlas, un "latido"
  (apartado 7).

## 4. Secretos

- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` como *repository secrets*
  (o un *environment*). La service key da acceso total a la BD: es el secreto crítico.
- Docs: salvo `GITHUB_TOKEN`, los secretos no se pasan a workflows lanzados desde forks. Aun así, el workflow
  de scraping **solo** con `schedule` y `workflow_dispatch`, **nunca** `pull_request` ni
  `pull_request_target`; no ejecutar código de PRs con secretos.
- `permissions: contents: read` (el scraper no necesita más).
- Fijar acciones por versión mayor o SHA (`actions/checkout`, `astral-sh/setup-uv`). Los secretos se
  enmascaran en logs, pero no volcar el entorno. Rotar la service key si se sospecha fuga.

## 5. Concurrencia y doble ejecución

El lock `data/.run.lock` solo protege dentro de una máquina; WSL y Actions contra el mismo Supabase podrían
solapar y duplicar avisos.

- En Actions: `concurrency: { group: pisos-run, cancel-in-progress: false }` a nivel de workflow. Solo se
  mantiene una ejecución pendiente (la pendiente más antigua se cancela) y la que está en curso no se
  interrumpe. Sirve también para dos disparos manuales seguidos. No protege contra el cron de WSL.
- **Regla de conmutación**: nunca dos planificadores activos. Para migrar: 1) comentar la línea del
  `crontab` en WSL (`crontab -e`) y comprobar con `crontab -l`; 2) esperar a que termine una pasada en curso;
  3) activar el `schedule`. Para volver: desactivar el workflow (Actions -> Disable workflow) y luego
  reactivar el cron. Las pruebas de la fase 1 usan `--dry-run`, así que pueden convivir con el cron.
- Mejora opcional (fuera del alcance): lock en Supabase (p. ej. advisory lock o fila con caducidad) para
  blindar cualquier combinación de máquinas.

## 6. Alternativa: seguir con el cron en WSL

| | WSL (hoy) | Actions |
|---|---|---|
| IP | residencial, la menos sospechosa | datacenter Azure, riesgo de bloqueo |
| Coste/límites | ninguno | 2000 min/mes (uso ~54 %) |
| Disponibilidad | solo con el PC encendido y WSL/cron activo | 24/7, sin PC |
| Fiabilidad horaria | exacta | retrasos y omisiones ocasionales |
| Mantenimiento | cron manual, sin avisos si falla | YAML versionado, logs, avisos de fallo |
| Secretos | `.env` local | GitHub Secrets (la service key sale de la máquina) |

La ventaja decisiva de Actions es que funciona con el PC apagado. Si eso no es un problema, WSL es más
simple y menos expuesto a bloqueos.

## 7. Avisos si el workflow falla

- Paso final `if: failure()` que envíe un mensaje a Telegram con `curl` a la API del bot (mismos secretos) e
  incluya el enlace a la ejecución (`$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID`).
  Cubre `pisos run` con código 1 (p. ej. Supabase caído) y `timeout-minutes`.
- Respaldo gratuito: GitHub avisa por email de los fallos de workflows programados (al último que tocó el
  cron).
- No cubre las ejecuciones **omitidas**. Opcional: un servicio de latido (healthchecks.io o similar) al final
  de cada pasada correcta, que avise si falta. Valorar solo si se nota.

## Si el repo es público

El dueño ha decidido hacer el repo público (GitHub Pages gratis; claves rotadas e inyectadas como secrets).
Efectos sobre este spike:

- **Minutos**: la doc dice que el uso de Actions es gratis para runners estándar de GitHub en repos públicos
  (sigue habiendo los límites técnicos de Actions, p. ej. 6 h por job). El tope de 2000 min/mes deja de ser
  restricción y se podría subir la frecuencia, aunque conviene no abusar de los portales: mantener cada 3 h.
- **Auto-desactivado del `schedule`**: en repos públicos se desactiva tras 60 días sin actividad en el repo y
  el fallo es **silencioso** (solo un aviso en la página de Actions; no hay pasadas ni error). Mitigaciones:
  mantener actividad real (commits; las ejecuciones del propio workflow no cuentan), reactivar a mano en
  Actions -> workflow -> *Enable workflow* cuando ocurra, y un **latido externo** (p. ej. healthchecks.io
  llamado al final de cada pasada correcta) que avise si faltan pasadas. Pasa de opcional a recomendable.
  Un paso del workflow que se reactive a sí mismo con `gh api` es posible, pero necesita un token con permiso
  `actions: write` y añade superficie; no se recomienda de entrada.
- **Logs públicos**: cualquiera ve los logs de las ejecuciones. No usar `-v` en el workflow programado (vuelca
  anuncios y motivos de descarte), no imprimir el entorno ni `set -x` con secretos, y no pasar secretos en la
  línea de comandos. Los secretos se enmascaran en logs, pero solo si se usan tal cual.
- **Código y datos visibles**: también `config.yaml`, `data/precios_manual.csv` y los criterios de búsqueda.
  Publicar el scraper hace visible qué portales se rastrean; robots.txt y ToS no cambian por ello.
- **PRs de forks**: en Settings -> Actions -> General dejar *Fork pull request workflows* con aprobación
  obligatoria para colaboradores externos. Los secretos no se pasan a forks, pero aun así **prohibido**
  `pull_request_target` (ejecuta con secretos y contexto del repo base) y `workflow_run` encadenado sobre
  código de forks. Mantener `timeout-minutes` para limitar abusos de runners.
- **Historial git**: ya auditado, no contiene secretos. Repetir una comprobación rápida justo antes de
  publicar (y mantener las claves rotadas).
- **IP de GitHub**: ser público no cambia que las IP de Actions pueden ser bloqueadas por los portales; la
  fase 1 sigue siendo necesaria.

## Plan de pruebas para AO-22

1. Fase 1, solo `workflow_dispatch`: `pisos run --dry-run -v -s <fuente>` por fuente. Ver respuestas 200 y
   volumen esperado. Repetir 2-3 veces en horas distintas. Anotar la duración real de cada paso (cierra la
   estimación del apartado 1).
2. Fase 2: `workflow_dispatch` real (sin `--dry-run`) con el cron de WSL **comentado**. Verificar: sin avisos
   duplicados respecto a lo ya enviado (Supabase), Telegram correcto, minutos consumidos.
3. Forzar un fallo (secreto inválido o `timeout-minutes` bajo) y confirmar el aviso a Telegram.
4. Disparar dos veces seguidas y comprobar que `concurrency` serializa.
5. Fase 3: añadir `schedule` con `cron: '17 8-23/3 * * *'` y `timezone: "Europe/Madrid"` (misma rejilla que
   el cron actual, minuto distinto de 0, sin desfase por horario de verano). Observar una semana: pasadas
   omitidas o retrasadas y consumo (Settings -> Billing, solo relevante si sigue privado). Configurar el
   latido externo (obligatorio si el repo es público).
6. Documentar en el README como alternativa al cron de WSL, con la regla de conmutación.

## Decisión que se necesita del usuario

1. ¿Autoriza la fase 1 (workflow manual en dry-run)? Es lo único que decide la viabilidad.
2. Si funciona: ¿migrar del todo (apagar el cron WSL) o mantener WSL y dejar Actions como respaldo
   documentado, sin `schedule` activo? Recomendación: migrar solo si importa que corra con el PC apagado.
3. Frecuencia: se propone mantener cada 3 h (8-23 h).
4. ¿Aviso de fallo solo por Telegram, o también latido externo para detectar ejecuciones omitidas?

## Fuentes

- Eventos que disparan workflows (`schedule`, forks y secretos): <https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows>
- Límites de Actions (6 h por job, concurrencia): <https://docs.github.com/en/actions/reference/limits>
- Facturación de Actions (Free, 0,006 USD/min Linux): <https://docs.github.com/en/billing/concepts/product-billing/github-actions>
- Concurrencia: <https://docs.github.com/en/actions/concepts/workflows-and-actions/concurrency>
- Sintaxis de workflows (`timezone` en `on.schedule`): <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>
- Facturación y uso gratuito en repos públicos: <https://docs.github.com/en/actions/concepts/billing-and-usage>

Sobre el bloqueo de IP de datacenter no hay fuente oficial; solo comentarios generales de la comunidad, por lo
que se trata como riesgo no cuantificado.
