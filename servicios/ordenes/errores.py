"""Errores controlados del servicio de órdenes e inventario."""


class DatosInvalidos(Exception):
    pass


class ClienteNoEncontrado(Exception):
    pass


class CorreoRegistrado(Exception):
    pass


class CredencialesInvalidas(Exception):
    pass


class ProductoNoEncontrado(Exception):
    pass


class SinExistencias(Exception):
    pass


class ServicioNoDisponible(Exception):
    pass


class AccesoDenegado(Exception):
    pass
