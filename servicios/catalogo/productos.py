"""Productos del catálogo."""
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId

import cache
from conexion import db
from errores import DatosInvalidos, ProductoNoEncontrado, errores_mongo

CAMPOS = {"nombre", "categoria", "precio", "descripcion", "imagen", "atributos"}


def convertir_id(producto_id):
    try:
        return ObjectId(producto_id)
    except (InvalidId, TypeError) as e:
        raise ProductoNoEncontrado(f"No existe el producto {producto_id}") from e


def validar_campos(datos):
    desconocidos = set(datos) - CAMPOS
    if not datos or desconocidos:
        raise DatosInvalidos(f"Campos permitidos: {', '.join(sorted(CAMPOS))}")


def a_dict(producto):
    """Convierte el documento de MongoDB a un diccionario compatible con JSON."""
    producto["id"] = str(producto.pop("_id"))
    if "creado_en" in producto:
        producto["creado_en"] = producto["creado_en"].isoformat()
    resumen = producto.pop("resumen_resenas", None) or {"cantidad": 0, "suma": 0}
    cantidad = resumen["cantidad"]
    producto["calificacion"] = {
        "cantidad": cantidad,
        "promedio": round(resumen["suma"] / cantidad, 1) if cantidad else None,
    }
    return producto


def listar(categoria=None, precio_min=None, precio_max=None):
    """Lista el catálogo con filtros opcionales. Devuelve (productos, origen)."""
    filtro = {}
    if categoria is not None:
        filtro["categoria"] = categoria
    rango = {}
    if precio_min is not None:
        rango["$gte"] = precio_min
    if precio_max is not None:
        rango["$lte"] = precio_max
    if rango:
        filtro["precio"] = rango

    def cargar():
        with errores_mongo():
            return [a_dict(p) for p in db.productos.find(filtro).sort("precio", 1)]

    clave = cache.clave_lista(categoria, precio_min, precio_max)
    return cache.obtener_o_cargar(clave, cache.TTL_LISTA, cargar)


def obtener(producto_id):
    """Detalle de un producto. Devuelve (producto, origen)."""
    _id = convertir_id(producto_id)

    def cargar():
        with errores_mongo():
            producto = db.productos.find_one({"_id": _id})
        if producto is None:
            raise ProductoNoEncontrado(f"No existe el producto {producto_id}")
        return a_dict(producto)

    return cache.obtener_o_cargar(cache.clave_producto(_id), cache.TTL_PRODUCTO, cargar)


def crear(datos):
    validar_campos(datos)
    documento = {
        **datos,
        "creado_en": datetime.now(timezone.utc),
        "resumen_resenas": {"cantidad": 0, "suma": 0},
    }
    with errores_mongo():
        _id = db.productos.insert_one(documento).inserted_id
    cache.invalidar(_id)
    return str(_id)


def actualizar(producto_id, cambios):
    _id = convertir_id(producto_id)
    validar_campos(cambios)
    with errores_mongo():
        resultado = db.productos.update_one({"_id": _id}, {"$set": cambios})
    if resultado.matched_count == 0:
        raise ProductoNoEncontrado(f"No existe el producto {producto_id}")
    cache.invalidar(_id)


def eliminar(producto_id):
    """Elimina el producto junto con sus reseñas."""
    _id = convertir_id(producto_id)
    with errores_mongo():
        resultado = db.productos.delete_one({"_id": _id})
        if resultado.deleted_count == 0:
            raise ProductoNoEncontrado(f"No existe el producto {producto_id}")
        cache.invalidar(_id)
        db.resenas.delete_many({"producto_id": _id})
