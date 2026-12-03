#!/bin/bash
# Inicia los tres servicios y el servidor web en esta máquina. Ctrl+C los detiene todos.
# Las bases de datos deben estar accesibles (túnel SSH: ./infraestructura/tunel.sh).
cd "$(dirname "$0")/.."

PY=python3
[ -x .venv/bin/python ] && PY="$PWD/.venv/bin/python"

pids=()
trap 'kill "${pids[@]}" 2>/dev/null; wait 2>/dev/null' EXIT INT TERM

for servicio in catalogo carrito ordenes; do
  (cd "servicios/$servicio" && exec "$PY" api.py) &
  pids+=($!)
done
(cd web && exec "$PY" servidor.py) &
pids+=($!)

sleep 2
echo
echo "Tienda:         http://127.0.0.1:8080"
echo "Administrador:  http://127.0.0.1:8080/admin/"
echo "Swagger:        http://127.0.0.1:8001/docs  ·  :8002/docs  ·  :8003/docs"
echo "(Ctrl+C para detener todo)"
wait
