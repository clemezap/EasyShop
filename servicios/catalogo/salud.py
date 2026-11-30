"""Verificación de estado del servicio de catálogo."""
import sys

from pymongo.errors import PyMongoError
from redis import RedisError

from conexion import mongo, redis


def estado():
    try:
        # A diferencia de ping, listar colecciones también comprueba las credenciales.
        mongo["easyshop"].list_collection_names()
        mongo_ok = True
    except PyMongoError:
        mongo_ok = False
    try:
        redis.ping()
        redis_ok = True
    except RedisError:
        redis_ok = False

    # Sin Redis el catálogo sigue funcionando, solo que sin caché.
    if not mongo_ok:
        general = "no disponible"
    elif not redis_ok:
        general = "degradado"
    else:
        general = "ok"
    return {"servicio": "catalogo", "estado": general, "mongodb": mongo_ok, "redis": redis_ok}


if __name__ == "__main__":
    resultado = estado()
    print(resultado)
    sys.exit(0 if resultado["estado"] == "ok" else 1)
