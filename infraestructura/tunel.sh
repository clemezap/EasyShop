#!/bin/bash
# Túnel SSH hacia las bases de datos de la EC2.
# Uso: ./infraestructura/tunel.sh <ruta_llave.pem> <IP_PUBLICA>
if [ $# -ne 2 ]; then
  echo "Uso: $0 <ruta_llave.pem> <IP_PUBLICA>"
  exit 1
fi

echo "Abriendo túnel: MongoDB 27017, Redis 6379, PostgreSQL 5432 (Ctrl+C para cerrar)"
ssh -N -i "$1" \
  -o ExitOnForwardFailure=yes \
  -o ConnectTimeout=10 \
  -o ServerAliveInterval=30 \
  -L 127.0.0.1:27017:127.0.0.1:27017 \
  -L 127.0.0.1:6379:127.0.0.1:6379 \
  -L 127.0.0.1:5432:127.0.0.1:5432 \
  ubuntu@"$2"
