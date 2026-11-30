"""Verificación de estado del servicio de carrito."""
import sys

from redis import RedisError

from conexion import redis


def estado():
    try:
        redis.ping()
        redis_ok = True
    except RedisError:
        redis_ok = False
    return {
        "servicio": "carrito",
        "estado": "ok" if redis_ok else "no disponible",
        "redis": redis_ok,
    }


if __name__ == "__main__":
    resultado = estado()
    print(resultado)
    sys.exit(0 if resultado["estado"] == "ok" else 1)
