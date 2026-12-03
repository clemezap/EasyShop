#!/bin/bash
# Despliega UN servicio (API + sus bases de datos) en la EC2 donde se ejecuta.
# Uso:  ./scripts/desplegar.sh catalogo|carrito|ordenes
set -e
cd "$(dirname "$0")/.."

declare -A PUERTOS=([catalogo]=8001 [carrito]=8002 [ordenes]=8003)
servicio="$1"
puerto="${PUERTOS[$servicio]}"
if [ -z "$puerto" ]; then
  echo "Uso: $0 catalogo|carrito|ordenes"
  exit 1
fi

cd "servicios/$servicio"
if [ ! -f .env ]; then
  echo "Falta servicios/$servicio/.env. Ejecuta:  cp servicios/$servicio/.env_example servicios/$servicio/.env  y llena los valores."
  exit 1
fi
if grep -qE '^[A-Z_]+=[[:space:]]*$' .env; then
  echo "Hay valores vacíos en servicios/$servicio/.env. Llénalos antes de continuar."
  exit 1
fi

echo "=== Construyendo y levantando $servicio ==="
docker compose up -d --build
docker compose ps

echo "=== Esperando a que la API responda en el puerto $puerto ==="
for _ in $(seq 1 30); do
  if respuesta=$(curl -s --max-time 3 "http://127.0.0.1:$puerto/health"); then
    if [ -n "$respuesta" ]; then
      echo "$respuesta"
      exit 0
    fi
  fi
  sleep 2
done
echo "La API no respondió. Revisa los registros con:  cd servicios/$servicio && docker compose logs api"
exit 1
