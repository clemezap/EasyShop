#!/bin/bash
# Inicia solo la página web (tienda y administrador) en esta máquina.
# Los servicios corren en sus EC2: sus direcciones se leen de CATALOGO_URL,
# CARRITO_URL y ORDENES_URL en el .env de la raíz.
cd "$(dirname "$0")/.."

PY=python3
[ -x .venv/bin/python ] && PY="$PWD/.venv/bin/python"

if [ -f .env ]; then
  echo "Servicios configurados en .env:"
  grep -E '^(CATALOGO|CARRITO|ORDENES)_URL=' .env | sed 's/^/  /'
else
  echo "No hay .env en la raíz: se usarán los servicios locales (127.0.0.1)."
fi
echo
echo "Tienda:         http://127.0.0.1:8080"
echo "Administrador:  http://127.0.0.1:8080/admin/"
echo "(Ctrl+C para detener)"
cd web && exec "$PY" servidor.py
