---
name: verificar-ui
description: Verifica cambios visuales de web/ de verdad: build bajo el subpath, servidor mock de PostgREST, capturas móvil/escritorio con Chrome headless de Windows desde WSL y cálculo de contraste WCAG. Úsala tras tocar CSS/maquetación o al revisar un PR de interfaz.
---

# Verificar la UI con un navegador real

Scripts en `scripts/verificar_ui/` (versionados, sin claves):
- `mock_postgrest.mjs`: sirve `web/dist` bajo `/AlertaOferta/` y simula PostgREST con 14 anuncios de ejemplo (puerto 4173).
- `capturas.sh`: Chrome headless de Windows (`/mnt/c/Program Files/Google/Chrome/Application/chrome.exe`), guarda en `/tmp/capturas-ui/`.
- `contraste.py`: ratios WCAG desde stdin (`nombre #fg #bg`).

## Pasos
1. `cd web && VITE_BASE=/AlertaOferta/ VITE_SUPABASE_URL=http://localhost:4173 VITE_SUPABASE_ANON_KEY=dummy npm run build` (la URL apunta al mock; son valores ficticios, nunca los reales).
2. `node scripts/verificar_ui/mock_postgrest.mjs web/dist &` (en `$(pwd)`; PORT opcional).
3. Capturas, desde la raíz del repo:
   - Escritorio: `scripts/verificar_ui/capturas.sh /AlertaOferta/ 1440 900 lista-d` y `… "/AlertaOferta/?anuncio=boe:ID-0" 1440 900 detalle-d`
   - Móvil (390 px se simula con un iframe porque Chrome headless no baja de ~500 px): `… /AlertaOferta/ 390 900 lista-m`
   Abre las PNG con la herramienta Read para mirarlas.
4. Contraste: `printf 'texto #14202b #eceeea\n' | python3 scripts/verificar_ui/contraste.py` con los colores reales del CSS (texto ≥ 4,5:1; bordes y estados de controles ≥ 3:1).
5. Para medir tamaños táctiles o foco hace falta el protocolo remoto de Chrome (`--remote-debugging-port`): sondea `getBoundingClientRect` y `document.activeElement`. Si no lo haces, dilo: tests de jsdom no sustituyen a un navegador.
6. Mata el mock y borra `web/dist` si no estaba antes. No dejes ficheros en el repo.

## Qué no cubre
Lectores de pantalla, táctil real, Safari/iOS y Firefox: dilo siempre en el informe como "no verificado".
