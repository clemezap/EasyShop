#!/bin/bash
# Confirma que las tres bases de datos responden.
cd "$(dirname "$0")/.."

echo "=== MongoDB (esperado: { ok: 1 }) ==="
docker compose exec -T mongo sh -c 'mongosh --quiet -u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --eval "db.adminCommand({ ping: 1 })"'

echo "=== Redis (esperado: PONG) ==="
docker compose exec -T redis redis-cli PING

echo "=== PostgreSQL (esperado: accepting connections) ==="
docker compose exec -T postgres sh -c 'pg_isready -h 127.0.0.1 -U "$POSTGRES_USER" -d easyshop'
