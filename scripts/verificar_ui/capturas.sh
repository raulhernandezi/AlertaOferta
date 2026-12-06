#!/bin/bash
# Captura la web servida por el mock con Chrome headless de Windows (desde WSL).
# uso: capturas.sh <ruta-relativa-url> <ancho> <alto> <nombre>
#   ej: capturas.sh /AlertaOferta/ 1440 900 lista-d
#       móvil: ancho 390 -> se simula con un iframe porque Chrome headless no baja de ~500 px de ventana.
# Requisitos: mock en marcha (node scripts/verificar_ui/mock_postgrest.mjs web/dist) y Chrome en la ruta por defecto.
# Las capturas quedan en ${SALIDA:-/tmp/capturas-ui}/<nombre>.png
set -euo pipefail
RUTA="$1"; ANCHO="$2"; ALTO="$3"; NOMBRE="$4"
CHROME="${CHROME:-/mnt/c/Program Files/Google/Chrome/Application/chrome.exe}"
SALIDA="${SALIDA:-/tmp/capturas-ui}"; mkdir -p "$SALIDA"
PERFIL='C:\Windows\Temp\ao-chrome'
DIST="${DIST:-web/dist}"
PUERTO="${PORT:-4173}"
# el nombre de usuario se guarda en localStorage para saltar la pantalla de nombre
echo "<script>localStorage.setItem('pisos-baratos:user','Prueba')</script>" > "$DIST/seed.html"
"$CHROME" --headless=new --disable-gpu --user-data-dir="$PERFIL" --screenshot='C:\Windows\Temp\seed.png' "http://localhost:$PUERTO/seed.html" >/dev/null 2>&1 || true
if [ "$ANCHO" -lt 500 ]; then
  echo "<body style=\"margin:0;background:#888\"><iframe style=\"width:${ANCHO}px;height:${ALTO}px;border:0;background:#fff\" src=\"$RUTA\"></iframe></body>" > "$DIST/m.html"
  URL="http://localhost:$PUERTO/m.html"; VENTANA="$((ANCHO+30)),$ALTO"
else
  URL="http://localhost:$PUERTO$RUTA"; VENTANA="$ANCHO,$ALTO"
fi
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$PERFIL" --window-size="$VENTANA" \
  --virtual-time-budget=8000 --screenshot="C:\\Windows\\Temp\\$NOMBRE.png" "$URL" >/dev/null 2>&1
cp "/mnt/c/Windows/Temp/$NOMBRE.png" "$SALIDA/$NOMBRE.png"
rm -f "$DIST/seed.html" "$DIST/m.html"
echo "$SALIDA/$NOMBRE.png"
