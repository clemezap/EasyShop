"""Errores controlados del servicio de carrito."""
from contextlib import contextmanager

from redis import RedisError


class DatosInvalidos(Exception):
    pass


class CredencialesInvalidas(Exception):
    pass


class SesionNoValida(Exception):
    pass


class ProductoNoEncontrado(Exception):
    pass


class ProductoNoEstaEnCarrito(Exception):
    pass


class SinExistencias(Exception):
    pass


class CompraEnProceso(Exception):
    pass


class ServicioNoDisponible(Exception):
    pass


@contextmanager
def errores_redis():
    """Convierte los errores de Redis en un error del servicio."""
    try:
        yield
    except RedisError as e:
        raise ServicioNoDisponible("Redis no está disponible") from e
