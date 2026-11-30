"""Clientes de la tienda."""
from conexion import transaccion
from errores import ClienteNoEncontrado


def registrar(nombre, email):
    with transaccion() as con:
        fila = con.execute(
            "INSERT INTO clientes (nombre, email) VALUES (%s, %s) RETURNING id",
            (nombre, email),
        ).fetchone()
    return fila["id"]


def obtener(cliente_id):
    with transaccion() as con:
        fila = con.execute("SELECT * FROM clientes WHERE id = %s", (cliente_id,)).fetchone()
    if fila is None:
        raise ClienteNoEncontrado(f"No existe el cliente {cliente_id}")
    return fila
