"""Colecciones, validación $jsonSchema e índices de MongoDB."""
from conexion import db
from errores import errores_mongo

CATEGORIAS = ["electrodomesticos", "ropa", "electronica", "hogar"]

ESQUEMAS = {
    "productos": {
        "bsonType": "object",
        "required": ["nombre", "categoria", "precio", "atributos"],
        "properties": {
            "nombre": {"bsonType": "string", "minLength": 1},
            "categoria": {"enum": CATEGORIAS},
            "precio": {"bsonType": ["double", "int", "decimal"], "minimum": 0},
            "descripcion": {"bsonType": "string"},
            "atributos": {"bsonType": "object"},
            "creado_en": {"bsonType": "date"},
        },
    },
    "resenas": {
        "bsonType": "object",
        "required": ["producto_id", "cliente_id", "calificacion", "fecha"],
        "properties": {
            "producto_id": {"bsonType": "objectId"},
            "cliente_id": {"bsonType": "int"},
            "calificacion": {"bsonType": "int", "minimum": 1, "maximum": 5},
            "comentario": {"bsonType": "string", "maxLength": 500},
            "fecha": {"bsonType": "date"},
        },
    },
}


def preparar():
    """Crea las colecciones y los índices. Se puede ejecutar varias veces."""
    with errores_mongo():
        existentes = db.list_collection_names()
        for nombre, esquema in ESQUEMAS.items():
            validador = {"$jsonSchema": esquema}
            if nombre in existentes:
                db.command("collMod", nombre, validator=validador)
            else:
                db.create_collection(nombre, validator=validador)

        db.productos.create_index([("categoria", 1), ("precio", 1)])
        db.productos.create_index([("precio", 1)])
        db.resenas.create_index([("producto_id", 1), ("fecha", -1)])
