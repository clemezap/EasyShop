#!/bin/bash
# Verifica el estado de los tres servicios por su endpoint /health.
# Usa CATALOGO_URL, CARRITO_URL y ORDENES_URL del .env de la raíz (o los locales).
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a

fallos=0
for par in "catalogo|${CATALOGO_URL:-http://127.0.0.1:8001}" \
           "carrito|${CARRITO_URL:-http://127.0.0.1:8002}" \
           "ordenes|${ORDENES_URL:-http://127.0.0.1:8003}"; do
  nombre="${par%%|*}"
  url="${par#*|}"
  respuesta=$(curl -s --max-time 5 -w ' [%{http_code}]' "$url/health") || respuesta="sin respuesta"
  echo "$nombre ($url): $respuesta"
  case "$respuesta" in *'"estado":"ok"'*) ;; *) fallos=1 ;; esac
done
exit $fallos
