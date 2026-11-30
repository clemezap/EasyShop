#!/bin/bash
# Verifica el estado de los tres servicios.
cd "$(dirname "$0")/.."
fallos=0

for servicio in catalogo carrito ordenes; do
  python3 "servicios/$servicio/salud.py" || fallos=1
done
exit $fallos
