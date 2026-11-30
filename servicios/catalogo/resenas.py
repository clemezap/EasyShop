"""Reseñas de los productos."""
from datetime import datetime, timezone

from conexion import db
from errores import ProductoNoEncontrado, errores_mongo
from productos import convertir_id


def verificar_producto(_id):
    if db.productos.find_one({"_id": _id}, {"_id": 1}) is None:
        raise ProductoNoEncontrado(f"No existe el producto {_id}")


def registrar(producto_id, cliente_id, calificacion, comentario=""):
    _id = convertir_id(producto_id)
    with errores_mongo():
        verificar_producto(_id)
        resultado = db.resenas.insert_one({
            "producto_id": _id,
            "cliente_id": cliente_id,
            "calificacion": calificacion,
            "comentario": comentario,
            "fecha": datetime.now(timezone.utc),
        })
    return str(resultado.inserted_id)


def listar(producto_id):
    """Reseñas de un producto, las más recientes primero."""
    _id = convertir_id(producto_id)
    with errores_mongo():
        verificar_producto(_id)
        documentos = list(db.resenas.find({"producto_id": _id}).sort("fecha", -1))
    return [
        {
            "id": str(d["_id"]),
            "producto_id": str(d["producto_id"]),
            "cliente_id": d["cliente_id"],
            "calificacion": d["calificacion"],
            "comentario": d.get("comentario", ""),
            "fecha": d["fecha"].isoformat(),
        }
        for d in documentos
    ]
