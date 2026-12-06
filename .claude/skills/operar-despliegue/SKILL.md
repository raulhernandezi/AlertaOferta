---
name: operar-despliegue
description: Operaciones del despliegue y secretos: rotar claves de Supabase, crear secrets de GitHub, Pages y el scraper programado en Actions (ver runs, parar, reactivar, keepalive de 60 días). Úsala cuando el usuario hable de claves, secrets, Pages, el cron o fallos del scraper en Actions.
---

# Operar el despliegue

Repo público `raulhernandezi/AlertaOferta`. Web en https://raulhernandezi.github.io/AlertaOferta/ (workflow `pages.yml`); scraper en `scraper.yml` cada 3 h (8:17–23:17 Madrid), solo `schedule`.

## Reglas
- Nunca imprimas ni commitees claves. La service key no va a `web/`, ni a los secrets de Pages, ni al repo.
- **Claude no sube secrets**: `gh secret set` con claves reales lo bloquea el sistema de permisos y es lo correcto. Indica al usuario el comando para que lo ejecute él con `!`:
  ```
  ! for k in TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID SUPABASE_URL SUPABASE_SERVICE_KEY; do grep -E "^$k=" .env | cut -d= -f2- | tr -d '"\n' | gh secret set $k; done
  ```
  Después verifica con `gh secret list` (solo nombres).
- Hacer público/privado el repo o activar Pages son cambios de ajustes: solo si el usuario lo pide.

## Rotar claves
- **Publishable (anon)**: Supabase → Project Settings → API Keys: crear una nueva, borrar la antigua (la legacy `anon` JWT sigue activa hasta desactivarla). Después (con la herramienta MCP `get_publishable_keys`, sin imprimir el valor) actualizar el secret `VITE_SUPABASE_ANON_KEY`, el `web/.env` local y relanzar Pages (`gh workflow run pages.yml`). Comprueba: la antigua devuelve 401 y la nueva 200 contra `/rest/v1/listings?limit=1`.
- **Service key / secret key**: crear nueva en el dashboard, actualizar `.env` local y el secret `SUPABASE_SERVICE_KEY` (lo pone el usuario), borrar la antigua. Nunca en Pages.

## Pages
`pages.yml` se lanza con push a master que toque `web/**` o el propio workflow, o a mano (`gh workflow run pages.yml`). Falla pronto si faltan `VITE_SUPABASE_URL`/`VITE_SUPABASE_ANON_KEY`. Si falla: `gh run view <id> --log-failed`. Comprobación de salida: `curl -s -o /dev/null -w '%{http_code}' https://raulhernandezi.github.io/AlertaOferta/` y que el bundle JS incluye la clave nueva y no la antigua.

## Scraper en Actions
- Ver: `gh run list --workflow scraper.yml --limit 5`, `gh run view <id> --log` (los logs son públicos; el job no usa `-v`).
- Parar/reanudar: `gh workflow disable scraper.yml` / `gh workflow enable scraper.yml`.
- No hay `workflow_dispatch` por decisión del usuario; si hiciera falta probar, añadirlo es una línea pero hay que preguntarle.
- Un job `keepalive` reactiva el workflow en cada pasada para evitar que GitHub lo desactive tras 60 días sin actividad (no garantizado por GitHub).
- Fallos típicos: portales que bloquean IP de GitHub, primera pasada en frío > 45 min (`timeout-minutes`), secrets ausentes (el job lo dice sin mostrar valores). El estado vive en Supabase, así que reintentar es seguro.
- No ejecutes `pisos run` desde otra máquina mientras el cron de Actions esté activo (no hay lock entre máquinas: se podrían repetir avisos).
