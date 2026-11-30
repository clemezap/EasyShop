"""Caché del catálogo en Redis con el patrón cache-aside."""
import json
import logging

from redis import RedisError

from conexion import redis

TTL_PRODUCTO = 300  # segundos
TTL_LISTA = 60


def clave_producto(producto_id):
    return f"catalogo:producto:{producto_id}"


def clave_lista(categoria, precio_min, precio_max):
    minimo = "-" if precio_min is None else float(precio_min)
    maximo = "-" if precio_max is None else float(precio_max)
    return f"catalogo:lista:{categoria or '-'}:{minimo}:{maximo}"


def obtener_o_cargar(clave, ttl, cargar):
    """Cache-aside: busca en Redis; si no está, carga de MongoDB y lo guarda.

    Devuelve (valor, origen). Si Redis falla, responde con MongoDB.
    """
    try:
        guardado = redis.get(clave)
    except RedisError:
        logging.warning("Redis no disponible: se consulta MongoDB")
        return cargar(), "mongodb"

    if guardado is not None:
        return json.loads(guardado), "cache"

    valor = cargar()
    try:
        redis.set(clave, json.dumps(valor), ex=ttl)
    except RedisError:
        logging.warning("Redis no disponible: no se guardó en caché")
    return valor, "mongodb"


def tiempo_restante(clave):
    """Segundos que le quedan a una clave; None si no está en caché."""
    try:
        ttl = redis.ttl(clave)
    except RedisError:
        return None
    return ttl if ttl >= 0 else None


def invalidar(producto_id):
    """Borra el producto y todos los listados guardados en caché."""
    try:
        claves = [clave_producto(producto_id), *redis.scan_iter("catalogo:lista:*")]
        redis.delete(*claves)
    except RedisError:
        # Si Redis está caído, los datos viejos desaparecen al vencer su TTL.
        logging.warning("Redis no disponible: no se invalidó la caché")
