#!/bin/bash
# Levanta MongoDB, Redis y PostgreSQL en UNA sola máquina (solo para desarrollo).
# En AWS cada servicio se despliega en su EC2 con:  ./scripts/desplegar.sh <servicio>
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "Falta el archivo .env. Ejecuta: cp .env_example .env  y llena los valores."
  exit 1
fi
if grep -qE '^(MONGO_USER|MONGO_PASSWORD|REDIS_PASSWORD|POSTGRES_USER|POSTGRES_PASSWORD)=[[:space:]]*$' .env; then
  echo "Hay valores vacíos en .env. Llénalos antes de continuar."
  exit 1
fi

docker compose up -d && docker compose ps
