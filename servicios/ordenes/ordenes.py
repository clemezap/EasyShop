"""Compra e historial de órdenes."""
from decimal import Decimal, InvalidOperation

from clientes import obtener as obtener_cliente
from conexion import transaccion
from errores import ClienteNoEncontrado, DatosInvalidos, SinExistencias


def validar_articulos(articulos):
    """Valida los artículos y los devuelve ordenados por producto."""
    if not articulos:
        raise DatosInvalidos("La compra no tiene artículos")

    validados = {}
    for articulo in articulos:
        producto_id = articulo["producto_id"]
        cantidad = articulo["cantidad"]
        nombre = articulo.get("nombre") or None
        try:
            precio = Decimal(str(articulo["precio_unitario"])).quantize(Decimal("0.01"))
        except InvalidOperation as e:
            raise DatosInvalidos("El precio no es válido") from e
        if not precio.is_finite() or precio < 0:
            raise DatosInvalidos("El precio no puede ser negativo")
        if type(cantidad) is not int or cantidad < 1:
            raise DatosInvalidos("La cantidad debe ser un entero mayor que 0")
        if producto_id in validados:
            raise DatosInvalidos(f"El producto {producto_id} está repetido")
        validados[producto_id] = (producto_id, nombre, cantidad, precio)

    # Bloquear las filas siempre en el mismo orden evita que dos compras
    # se queden esperando una a la otra (deadlock).
    return [validados[producto_id] for producto_id in sorted(validados)]


def confirmar_compra(cliente_id, articulos):
    """Descuenta el inventario y crea la orden en una sola transacción.

    Cada artículo lleva producto_id, cantidad, precio_unitario y, opcionalmente,
    el nombre del producto. Si algo falla, se deshace todo (ROLLBACK).
    """
    articulos = validar_articulos(articulos)
    total = sum(cantidad * precio for _, _, cantidad, precio in articulos)

    with transaccion() as con:
        cliente = con.execute("SELECT id FROM clientes WHERE id = %s", (cliente_id,)).fetchone()
        if cliente is None:
            raise ClienteNoEncontrado(f"No existe el cliente {cliente_id}")

        for producto_id, nombre, cantidad, _ in articulos:
            # El UPDATE bloquea la fila: una compra simultánea espera su turno
            # y vuelve a evaluar la condición stock >= cantidad.
            resultado = con.execute(
                """UPDATE inventario SET stock = stock - %s
                   WHERE producto_id = %s AND stock >= %s""",
                (cantidad, producto_id, cantidad),
            )
            if resultado.rowcount == 0:
                fila = con.execute(
                    "SELECT stock FROM inventario WHERE producto_id = %s", (producto_id,)
                ).fetchone()
                quedan = fila["stock"] if fila else 0
                raise SinExistencias(
                    f"No hay existencias suficientes de {nombre or producto_id}: "
                    f"pediste {cantidad} y quedan {quedan}")

        orden = con.execute(
            "INSERT INTO ordenes (cliente_id, total) VALUES (%s, %s) RETURNING id, creada_en",
            (cliente_id, total),
        ).fetchone()

        for producto_id, nombre, cantidad, precio in articulos:
            con.execute(
                """INSERT INTO orden_detalle
                     (orden_id, producto_id, nombre, cantidad, precio_unitario)
                   VALUES (%s, %s, %s, %s, %s)""",
                (orden["id"], producto_id, nombre, cantidad, precio),
            )
    return {"orden_id": orden["id"], "total": total, "creada_en": orden["creada_en"]}


def historial(cliente_id):
    """Órdenes de un cliente con su detalle, las más recientes primero."""
    obtener_cliente(cliente_id)
    with transaccion() as con:
        filas = con.execute(
            """SELECT o.id, o.total, o.creada_en,
                      d.producto_id, d.nombre, d.cantidad, d.precio_unitario
               FROM ordenes o JOIN orden_detalle d ON d.orden_id = o.id
               WHERE o.cliente_id = %s
               ORDER BY o.id DESC, d.id""",
            (cliente_id,),
        ).fetchall()

    ordenes = {}
    for f in filas:
        orden = ordenes.setdefault(f["id"], {
            "orden_id": f["id"],
            "total": f["total"],
            "creada_en": f["creada_en"],
            "articulos": [],
        })
        orden["articulos"].append({
            "producto_id": f["producto_id"],
            "nombre": f["nombre"],
            "cantidad": f["cantidad"],
            "precio_unitario": f["precio_unitario"],
        })
    return list(ordenes.values())
