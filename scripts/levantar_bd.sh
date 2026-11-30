#!/bin/bash
# Levanta MongoDB, Redis y PostgreSQL.
cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "Falta el archivo .env. Ejecuta: cp .env_example .env  y llena los valores."
  exit 1
fi
if grep -qE '^[A-Z_]+=[[:space:]]*$' .env; then
  echo "Hay valores vacíos en .env. Llénalos antes de continuar."
  exit 1
fi

docker compose up -d && docker compose ps
