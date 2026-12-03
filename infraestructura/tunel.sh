#!/bin/bash
# Túnel SSH hacia las bases de datos de UNA EC2 (acceso administrativo).
# Las bases solo escuchan en 127.0.0.1 de su EC2; el túnel las trae a esta máquina.
# Uso: ./infraestructura/tunel.sh <ruta_llave.pem> <IP_PUBLICA> catalogo|carrito|ordenes
if [ $# -ne 3 ]; then
  echo "Uso: $0 <ruta_llave.pem> <IP_PUBLICA> catalogo|carrito|ordenes"
  exit 1
fi

case "$3" in
  catalogo)
    echo "Túnel al catálogo: MongoDB en 127.0.0.1:27017 y Redis (caché) en 127.0.0.1:6379"
    puertos=(-L 127.0.0.1:27017:127.0.0.1:27017 -L 127.0.0.1:6379:127.0.0.1:6379) ;;
  carrito)
    # 6380 para no chocar con el Redis del catálogo si ambos túneles están abiertos
    echo "Túnel al carrito: Redis en 127.0.0.1:6380"
    puertos=(-L 127.0.0.1:6380:127.0.0.1:6379) ;;
  ordenes)
    echo "Túnel a órdenes: PostgreSQL en 127.0.0.1:5432"
    puertos=(-L 127.0.0.1:5432:127.0.0.1:5432) ;;
  *)
    echo "Servicio no válido: $3 (usa catalogo, carrito u ordenes)"
    exit 1 ;;
esac

echo "(Ctrl+C para cerrar)"
ssh -N -i "$1" \
  -o ExitOnForwardFailure=yes \
  -o ConnectTimeout=10 \
  -o ServerAliveInterval=30 \
  "${puertos[@]}" \
  ubuntu@"$2"
