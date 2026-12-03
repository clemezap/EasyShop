"""Reseñas de los productos."""
import logging
from datetime import datetime, timezone

import cache
from conexion import db
from errores import ProductoNoEncontrado, errores_mongo
from productos import convertir_id


def verificar_producto(_id):
    if db.productos.find_one({"_id": _id}, {"_id": 1}) is None:
        raise ProductoNoEncontrado(f"No existe el producto {_id}")


def registrar(producto_id, cliente_id, calificacion, comentario="", cliente_nombre=""):
    _id = convertir_id(producto_id)
    with errores_mongo():
        verificar_producto(_id)
        resultado = db.resenas.insert_one({
            "producto_id": _id,
            "cliente_id": cliente_id,
            "cliente_nombre": cliente_nombre,
            "calificacion": calificacion,
            "comentario": comentario,
            "fecha": datetime.now(timezone.utc),
        })
        # Actualiza el resumen embebido en el producto. Si esto fallara,
        # sincronizar_resumenes() lo corrige al reiniciar el servicio.
        db.productos.update_one(
            {"_id": _id},
            {"$inc": {"resumen_resenas.cantidad": 1, "resumen_resenas.suma": calificacion}},
        )
    # El producto y los listados en caché ya tienen un resumen viejo.
    cache.invalidar(_id)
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
            "cliente_nombre": d.get("cliente_nombre") or f"Cliente {d['cliente_id']}",
            "calificacion": d["calificacion"],
            "comentario": d.get("comentario", ""),
            "fecha": d["fecha"].isoformat(),
        }
        for d in documentos
    ]


def sincronizar_resumenes():
    """Recalcula el resumen de reseñas de cada producto a partir de la colección resenas."""
    with errores_mongo():
        conteos = {
            r["_id"]: {"cantidad": r["cantidad"], "suma": r["suma"]}
            for r in db.resenas.aggregate([{"$group": {
                "_id": "$producto_id",
                "cantidad": {"$sum": 1},
                "suma": {"$sum": "$calificacion"},
            }}])
        }
        cambiados = []
        for p in db.productos.find({}, {"resumen_resenas": 1}):
            correcto = conteos.get(p["_id"], {"cantidad": 0, "suma": 0})
            if p.get("resumen_resenas") != correcto:
                db.productos.update_one({"_id": p["_id"]}, {"$set": {"resumen_resenas": correcto}})
                cambiados.append(p["_id"])
    for _id in cambiados:
        cache.invalidar(_id)
    if cambiados:
        logging.info("Resumen de reseñas corregido en %d producto(s)", len(cambiados))
