"""Llamadas por HTTP a los otros servicios (catálogo y órdenes).

El carrito nunca consulta MongoDB ni PostgreSQL: pide los datos a la API del
servicio dueño de cada base.
"""
from urllib.parse import quote

import httpx

from conexion import CATALOGO_URL, ORDENES_URL, TOKEN_SERVICIOS
from errores import (
    CredencialesInvalidas, DatosInvalidos, ServicioNoDisponible, SinExistencias,
)

# Los tiempos límite evitan que el carrito se quede colgado esperando a otro servicio.
http = httpx.Client(
    timeout=httpx.Timeout(5.0, connect=2.0),
    headers={"X-Token-Servicio": TOKEN_SERVICIOS} if TOKEN_SERVICIOS else {},
)


def llamar(nombre, metodo, url, **opciones):
    """Hace la petición; si el servicio no responde o falla, lanza ServicioNoDisponible."""
    try:
        respuesta = http.request(metodo, url, **opciones)
    except httpx.HTTPError as e:
        raise ServicioNoDisponible(f"El servicio de {nombre} no responde") from e
    if respuesta.status_code >= 500:
        raise ServicioNoDisponible(f"El servicio de {nombre} no está disponible")
    return respuesta


def detalle(respuesta):
    """Mensaje de error que devolvió el otro servicio."""
    try:
        return respuesta.json().get("detail", "")
    except ValueError:
        return ""


def inesperada(nombre, respuesta):
    return ServicioNoDisponible(
        f"El servicio de {nombre} respondió {respuesta.status_code}: {detalle(respuesta)}")


# --- Catálogo ---

def producto(producto_id):
    """Producto del catálogo (nombre, precio, imagen...) o None si no existe."""
    r = llamar("catálogo", "GET", f"{CATALOGO_URL}/productos/{quote(producto_id, safe='')}")
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise inesperada("catálogo", r)
    return r.json()["datos"]


# --- Órdenes ---

def existencias(producto_ids):
    """Existencias como {producto_id: stock}; los que no están en el inventario no aparecen."""
    r = llamar("órdenes", "GET", f"{ORDENES_URL}/inventario",
               params={"ids": ",".join(producto_ids)})
    if r.status_code != 200:
        raise inesperada("órdenes", r)
    return r.json()["existencias"]


def autenticar(email, password):
    """Cliente {id, nombre, email} si el correo y la contraseña son correctos."""
    r = llamar("órdenes", "POST", f"{ORDENES_URL}/clientes/autenticar",
               json={"email": email, "password": password})
    if r.status_code == 401:
        raise CredencialesInvalidas(detalle(r))
    if r.status_code == 422:
        raise DatosInvalidos("Escribe un correo y una contraseña válidos")
    if r.status_code != 200:
        raise inesperada("órdenes", r)
    return r.json()


def crear_orden(cliente_id, articulos):
    """Crea la orden y descuenta el inventario (una transacción en el servicio de órdenes)."""
    r = llamar("órdenes", "POST", f"{ORDENES_URL}/ordenes",
               json={"cliente_id": cliente_id, "articulos": articulos})
    if r.status_code == 409:
        raise SinExistencias(detalle(r))
    if r.status_code in (400, 404, 422):
        raise DatosInvalidos(detalle(r))
    if r.status_code != 201:
        raise inesperada("órdenes", r)
    return r.json()


# --- Estado ---

def responde(url):
    """True si el /health del otro servicio contesta (aunque sea degradado)."""
    try:
        return http.get(f"{url}/health", timeout=2.0).status_code < 500
    except httpx.HTTPError:
        return False
