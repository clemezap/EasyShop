"""Une el carrito (Redis) con los otros servicios: detalle del carrito y confirmar la compra."""
import logging

from redis import RedisError

import carrito
import integracion
from conexion import redis
from errores import (
    CompraEnProceso, DatosInvalidos, ProductoNoEncontrado, ServicioNoDisponible, errores_redis,
)

TTL_CANDADO = 30  # segundos; si el servicio se cae a media compra, el candado se libera solo


def clave_candado(cliente_id):
    return f"compra:{cliente_id}"


def detallar(cliente_id):
    """Carrito con nombre, precio e imagen (catálogo) y existencias (órdenes).

    Si otro servicio no responde, el carrito se muestra igual con un aviso.
    """
    contenido = carrito.obtener(cliente_id)
    avisos = []

    productos = {}
    try:
        for producto_id in contenido:
            productos[producto_id] = integracion.producto(producto_id)
    except ServicioNoDisponible as e:
        # Si el catálogo no responde no se intenta con el resto de los productos.
        avisos.append(f"{e}: no se pueden mostrar los precios.")
        productos = None

    existencias = None
    if contenido:
        try:
            existencias = integracion.existencias(list(contenido))
        except ServicioNoDisponible as e:
            avisos.append(f"{e}: no se pueden mostrar las existencias.")

    articulos = []
    total = 0
    for producto_id, cantidad in contenido.items():
        producto = productos.get(producto_id) if productos is not None else None
        articulo = {
            "producto_id": producto_id,
            "cantidad": cantidad,
            # None = no se sabe porque el catálogo no respondió
            "en_catalogo": None if productos is None else producto is not None,
            "nombre": producto and producto["nombre"],
            "precio": producto and producto["precio"],
            "imagen": producto and producto.get("imagen"),
            "subtotal": producto and round(producto["precio"] * cantidad, 2),
            "existencias": None if existencias is None else existencias.get(producto_id, 0),
        }
        total += articulo["subtotal"] or 0
        articulos.append(articulo)

    return {
        "articulos": articulos,
        "cantidad_total": sum(contenido.values()),
        "total": round(total, 2),
        "ttl": carrito.tiempo_restante(cliente_id),
        "avisos": avisos,
    }


def confirmar(cliente_id):
    """Confirma la compra: precios del catálogo -> orden en órdenes -> vacía el carrito."""
    candado = clave_candado(cliente_id)
    # Evita crear dos órdenes si el cliente pulsa "Confirmar" dos veces seguidas.
    with errores_redis():
        if not redis.set(candado, 1, nx=True, ex=TTL_CANDADO):
            raise CompraEnProceso("Ya se está confirmando una compra con este carrito")
    try:
        contenido = carrito.obtener(cliente_id)
        if not contenido:
            raise DatosInvalidos("El carrito está vacío")

        # El precio sale del catálogo, nunca del navegador.
        articulos, imagenes = [], {}
        for producto_id, cantidad in contenido.items():
            producto = integracion.producto(producto_id)
            if producto is None:
                raise ProductoNoEncontrado(
                    f"Un producto del carrito ya no existe en el catálogo ({producto_id}). "
                    "Quítalo para continuar.")
            imagenes[producto_id] = producto.get("imagen")
            articulos.append({
                "producto_id": producto_id,
                "nombre": producto["nombre"],
                "cantidad": cantidad,
                "precio_unitario": producto["precio"],
            })

        # El servicio de órdenes descuenta el inventario y crea la orden en una
        # transacción; si no hay existencias responde 409 y el carrito se conserva.
        orden = integracion.crear_orden(cliente_id, articulos)

        try:
            carrito.quitar_comprados(cliente_id, list(contenido))
        except ServicioNoDisponible:
            logging.error("Orden %s creada, pero no se vació el carrito %s",
                          orden["orden_id"], cliente_id)
            orden["aviso"] = "La compra se registró, pero no se pudo vaciar el carrito."

        orden["articulos"] = [
            {**a, "imagen": imagenes[a["producto_id"]],
             "subtotal": round(a["precio_unitario"] * a["cantidad"], 2)}
            for a in articulos
        ]
        return orden
    finally:
        try:
            redis.delete(candado)
        except RedisError:
            pass  # vence solo con su TTL
