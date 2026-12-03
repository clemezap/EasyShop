"""Verificación de estado del servicio de carrito."""
import sys

from redis import RedisError

import integracion
from conexion import CATALOGO_URL, ORDENES_URL, redis


def estado():
    try:
        redis.ping()
        redis_ok = True
    except RedisError:
        redis_ok = False
    # El carrito necesita al catálogo (precios) y a órdenes (cuentas y compra).
    catalogo_ok = integracion.responde(CATALOGO_URL)
    ordenes_ok = integracion.responde(ORDENES_URL)

    if not redis_ok:
        general = "no disponible"
    elif not (catalogo_ok and ordenes_ok):
        general = "degradado"
    else:
        general = "ok"
    return {
        "servicio": "carrito",
        "estado": general,
        "redis": redis_ok,
        "catalogo": catalogo_ok,
        "ordenes": ordenes_ok,
    }


if __name__ == "__main__":
    resultado = estado()
    print(resultado)
    sys.exit(0 if resultado["estado"] == "ok" else 1)
