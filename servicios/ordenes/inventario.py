"""Existencias de los productos."""
from conexion import transaccion
from errores import ProductoNoEncontrado


def establecer(producto_id, stock):
    """Registra un producto en el inventario o cambia sus existencias."""
    with transaccion() as con:
        con.execute(
            """INSERT INTO inventario (producto_id, stock) VALUES (%s, %s)
               ON CONFLICT (producto_id) DO UPDATE SET stock = EXCLUDED.stock""",
            (producto_id, stock),
        )


def consultar(producto_id):
    with transaccion() as con:
        fila = con.execute(
            "SELECT stock FROM inventario WHERE producto_id = %s", (producto_id,)
        ).fetchone()
    if fila is None:
        raise ProductoNoEncontrado(f"{producto_id} no está en el inventario")
    return fila["stock"]


def listar(ids=None):
    """Existencias como {producto_id: stock}; solo de los ids pedidos si se indican."""
    with transaccion() as con:
        if ids is None:
            filas = con.execute("SELECT producto_id, stock FROM inventario").fetchall()
        else:
            filas = con.execute(
                "SELECT producto_id, stock FROM inventario WHERE producto_id = ANY(%s)",
                (list(ids),),
            ).fetchall()
    return {f["producto_id"]: f["stock"] for f in filas}
