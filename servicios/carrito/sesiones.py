"""Sesiones de usuario con expiración."""
import re
import secrets
from datetime import datetime, timezone

import integracion
from conexion import redis
from errores import SesionNoValida, errores_redis

TTL_SESION = 30 * 60  # 30 minutos sin actividad; cada uso la renueva
FORMATO_TOKEN = re.compile(r"^[0-9a-f]{32}$")


def clave(token):
    return f"sesion:{token}"


def iniciar(email, password):
    """Valida las credenciales con el servicio de órdenes y crea la sesión.

    Devuelve (token, cliente).
    """
    cliente = integracion.autenticar(email, password)
    return crear(cliente["id"], cliente["nombre"]), cliente


def crear(cliente_id, nombre=""):
    token = secrets.token_hex(16)
    with errores_redis(), redis.pipeline() as p:
        p.hset(clave(token), mapping={
            "cliente_id": cliente_id,
            "nombre": nombre,
            "creada_en": datetime.now(timezone.utc).isoformat(),
        })
        p.expire(clave(token), TTL_SESION)
        p.execute()
    return token


def obtener(token):
    """Datos de la sesión. Renueva su expiración (expira por inactividad)."""
    if not FORMATO_TOKEN.match(token or ""):
        raise SesionNoValida("La sesión no existe o ya expiró")
    with errores_redis(), redis.pipeline() as p:
        p.hgetall(clave(token))
        p.expire(clave(token), TTL_SESION)
        datos, _ = p.execute()
    if not datos:
        raise SesionNoValida("La sesión no existe o ya expiró")
    return {
        "cliente_id": int(datos["cliente_id"]),
        "nombre": datos.get("nombre", ""),
        "creada_en": datos["creada_en"],
    }


def tiempo_restante(token):
    """Segundos que faltan para que expire la sesión; None si no existe."""
    with errores_redis():
        ttl = redis.ttl(clave(token))
    return ttl if ttl >= 0 else None


def cerrar(token):
    with errores_redis():
        redis.delete(clave(token))
