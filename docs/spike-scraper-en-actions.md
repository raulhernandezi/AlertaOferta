# Spike AO-21: ¿ejecutar el scraper en GitHub Actions?

Fecha: 2026-12-06. Solo investigación: no se implementa nada (eso es AO-22) y no se ha hecho ninguna
petición a los portales. Las cifras de duración son **estimaciones** a partir de la configuración y de las
dry-runs recientes; no hay logs de cron en el repo.

## Recomendación

**Viable con condiciones.** El coste en minutos y el estado ya no son problema (el estado vive en Supabase).
El único riesgo real es que los portales bloqueen las IP de datacenter (Azure) de GitHub, y eso solo se sabe
probando. Plan: probar primero con un workflow manual `workflow_dispatch` en dry-run (AO-22, fase 1). Si BOE,
pisos.com y Solvia responden bien desde el runner, activar el `schedule`; si no, **no migrar** y dejar el cron
en WSL. Mientras tanto no se cambia nada.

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
  Contar cada job redondeado hacia arriba al minuto.
- Duración máxima de un job en runner de GitHub: **6 h**. Sobra de largo; poner `timeout-minutes: 30` para
  que un cuelgue no gaste cupo.

Capacidad: con ~6 min facturables por pasada, 6 pasadas/día x 30 = **~1080 min/mes (54 %)**. Hasta ~9
pasadas/día (~1620 min) cabe con margen; 12/día ya roza el límite. Mantener la frecuencia actual (cada 3 h)
es cómodo.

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
- Intervalo mínimo 5 min. Zona horaria **UTC** por defecto (se puede fijar `timezone: Europe/Madrid` en el
  `schedule`; con UTC hay que ajustar el cambio de horario, +1/+2 h).
- Solo corre sobre la **rama por defecto** (`master`).
- Desactivación a los 60 días sin actividad: la documentación lo limita a repositorios **públicos**. El repo es
  privado, así que no aplica (aplicaría si se hiciera público).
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

## Plan de pruebas para AO-22

1. Fase 1, solo `workflow_dispatch`: `pisos run --dry-run -v -s <fuente>` por fuente. Ver respuestas 200 y
   volumen esperado. Repetir 2-3 veces en horas distintas. Anotar la duración real de cada paso (cierra la
   estimación del apartado 1).
2. Fase 2: `workflow_dispatch` real (sin `--dry-run`) con el cron de WSL **comentado**. Verificar: sin avisos
   duplicados respecto a lo ya enviado (Supabase), Telegram correcto, minutos consumidos.
3. Forzar un fallo (secreto inválido o `timeout-minutes` bajo) y confirmar el aviso a Telegram.
4. Disparar dos veces seguidas y comprobar que `concurrency` serializa.
5. Fase 3: añadir `schedule` (p. ej. `17 6,9,12,15,18,21 * * *` UTC, equivalente a la rejilla actual de
   8-23 h en invierno, con minuto distinto de 0). Observar una semana: pasadas omitidas o retrasadas y consumo
   (Settings -> Billing).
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
- Bloqueo de IP de GitHub Actions (caso Wikimedia, no oficial): <https://phabricator.wikimedia.org/>
