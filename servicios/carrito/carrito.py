"""Carrito de compra: un Hash por cliente (campo = producto_id, valor = cantidad)."""
from conexion import redis
from errores import DatosInvalidos, ProductoNoEstaEnCarrito, errores_redis

TTL_CARRITO = 24 * 60 * 60  # 24 horas; se renueva cada vez que se modifica


def clave(cliente_id):
    return f"carrito:{cliente_id}"


def validar_cantidad(cantidad):
    if type(cantidad) is not int or cantidad < 1:
        raise DatosInvalidos("La cantidad debe ser un entero mayor que 0")


def agregar(cliente_id, producto_id, cantidad=1):
    """Agrega un producto; si ya estaba, suma la cantidad."""
    validar_cantidad(cantidad)
    with errores_redis(), redis.pipeline() as p:
        p.hincrby(clave(cliente_id), producto_id, cantidad)
        p.expire(clave(cliente_id), TTL_CARRITO)
        p.execute()


def modificar(cliente_id, producto_id, cantidad):
    """Cambia la cantidad de un producto que ya está en el carrito."""
    validar_cantidad(cantidad)
    with errores_redis():
        if not redis.hexists(clave(cliente_id), producto_id):
            raise ProductoNoEstaEnCarrito(f"{producto_id} no está en el carrito")
        with redis.pipeline() as p:
            p.hset(clave(cliente_id), producto_id, cantidad)
            p.expire(clave(cliente_id), TTL_CARRITO)
            p.execute()


def eliminar(cliente_id, producto_id):
    with errores_redis():
        if redis.hdel(clave(cliente_id), producto_id) == 0:
            raise ProductoNoEstaEnCarrito(f"{producto_id} no está en el carrito")
        redis.expire(clave(cliente_id), TTL_CARRITO)


def obtener(cliente_id):
    """Devuelve {producto_id: cantidad}."""
    with errores_redis():
        contenido = redis.hgetall(clave(cliente_id))
    return {producto_id: int(cantidad) for producto_id, cantidad in contenido.items()}


def tiempo_restante(cliente_id):
    """Segundos que faltan para que expire el carrito; None si está vacío."""
    with errores_redis():
        ttl = redis.ttl(clave(cliente_id))
    return ttl if ttl >= 0 else None


def vaciar(cliente_id):
    with errores_redis():
        redis.delete(clave(cliente_id))


def quitar_comprados(cliente_id, producto_ids):
    """Quita del carrito lo que se acaba de comprar (Redis borra el Hash si queda vacío).

    Si mientras se confirmaba la compra se agregó otro producto, ese se conserva.
    """
    with errores_redis():
        redis.hdel(clave(cliente_id), *producto_ids)
