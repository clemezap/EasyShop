"""Sesiones de usuario con expiración."""
import secrets
from datetime import datetime, timezone

from conexion import redis
from errores import SesionNoValida, errores_redis

TTL_SESION = 30 * 60  # 30 minutos


def clave(token):
    return f"sesion:{token}"


def crear(cliente_id):
    token = secrets.token_hex(16)
    with errores_redis(), redis.pipeline() as p:
        p.hset(clave(token), mapping={
            "cliente_id": cliente_id,
            "creada_en": datetime.now(timezone.utc).isoformat(),
        })
        p.expire(clave(token), TTL_SESION)
        p.execute()
    return token


def obtener(token):
    with errores_redis():
        datos = redis.hgetall(clave(token))
    if not datos:
        raise SesionNoValida("La sesión no existe o ya expiró")
    return {"cliente_id": int(datos["cliente_id"]), "creada_en": datos["creada_en"]}


def tiempo_restante(token):
    """Segundos que faltan para que expire la sesión; None si no existe."""
    with errores_redis():
        ttl = redis.ttl(clave(token))
    return ttl if ttl >= 0 else None


def cerrar(token):
    with errores_redis():
        redis.delete(clave(token))
