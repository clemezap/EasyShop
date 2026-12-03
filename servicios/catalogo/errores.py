"""Errores controlados del servicio de catálogo."""
from contextlib import contextmanager

from pymongo.errors import PyMongoError, WriteError

ERROR_VALIDACION = 121  # código de MongoDB cuando falla $jsonSchema


class DatosInvalidos(Exception):
    pass


class ProductoNoEncontrado(Exception):
    pass


class ServicioNoDisponible(Exception):
    pass


@contextmanager
def errores_mongo():
    """Convierte los errores de MongoDB en errores del servicio."""
    try:
        yield
    except WriteError as e:
        if e.code == ERROR_VALIDACION:
            raise DatosInvalidos("El documento no cumple con el esquema") from e
        raise ServicioNoDisponible("MongoDB rechazó la operación") from e
    except PyMongoError as e:
        raise ServicioNoDisponible("MongoDB no está disponible") from e


class AccesoDenegado(Exception):
    pass
