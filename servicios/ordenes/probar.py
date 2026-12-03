"""Prueba del servicio de órdenes. Los datos que crea se borran al final."""
import sys
import uuid
from decimal import Decimal

import clientes
import conexion
import inventario
import ordenes
import salud
from errores import (
    ClienteNoEncontrado, CorreoRegistrado, CredencialesInvalidas, DatosInvalidos,
    ServicioNoDisponible, SinExistencias,
)

# Productos de prueba con un id único para no tocar datos reales
REFRI = f"prueba-a-{uuid.uuid4().hex[:8]}"
CAMISA = f"prueba-b-{uuid.uuid4().hex[:8]}"
fallos = 0


def revisar(descripcion, correcto):
    global fallos
    print(f"[{'OK' if correcto else 'FALLO'}] {descripcion}")
    if not correcto:
        fallos += 1


def lanza(error, funcion, *args):
    try:
        funcion(*args)
    except error as e:
        print(f"     {type(e).__name__}: {e}")
        return True
    return False


def articulo(producto_id, cantidad, precio):
    return {"producto_id": producto_id, "cantidad": cantidad, "precio_unitario": precio}


def limpiar(cliente_id):
    with conexion.transaccion() as con:
        con.execute(
            """DELETE FROM orden_detalle WHERE orden_id IN
               (SELECT id FROM ordenes WHERE cliente_id = %s)""", (cliente_id,))
        con.execute("DELETE FROM ordenes WHERE cliente_id = %s", (cliente_id,))
        con.execute("DELETE FROM clientes WHERE id = %s", (cliente_id,))
        con.execute("DELETE FROM inventario WHERE producto_id IN (%s, %s)", (REFRI, CAMISA))


def main():
    print("--- Estado del servicio ---")
    estado = salud.estado()
    print(estado)
    revisar("PostgreSQL responde", estado["estado"] == "ok")
    if estado["estado"] != "ok":
        return

    print("\n--- Esquema ---")
    conexion.preparar()
    revisar("Tablas creadas", True)

    cliente = None
    try:
        print("\n--- Cliente e inventario ---")
        email = f"prueba-{uuid.uuid4().hex[:8]}@easyshop.test"
        cliente = clientes.registrar("Cliente de prueba", email, "secreta123")
        revisar("Registrar un cliente", clientes.obtener(cliente)["email"] == email)
        revisar("No se devuelve el hash de la contraseña",
                "password_hash" not in clientes.obtener(cliente))
        revisar("Se rechaza un email repetido",
                lanza(CorreoRegistrado, clientes.registrar, "Otro", email))
        revisar("Iniciar sesión con la contraseña correcta",
                clientes.autenticar(email, "secreta123")["id"] == cliente)
        revisar("Se rechaza una contraseña incorrecta",
                lanza(CredencialesInvalidas, clientes.autenticar, email, "otra"))
        inventario.establecer(REFRI, 1)
        inventario.establecer(CAMISA, 10)
        revisar("Registrar existencias",
                inventario.consultar(REFRI) == 1 and inventario.consultar(CAMISA) == 10)
        revisar("Se rechaza un stock negativo (CHECK)",
                lanza(DatosInvalidos, inventario.establecer, REFRI, -1))

        print("\n--- Compra correcta ---")
        orden = ordenes.confirmar_compra(
            cliente, [articulo(REFRI, 1, 15999), articulo(CAMISA, 2, 499.50)])
        print(f"Orden {orden['orden_id']}, total ${orden['total']}")
        revisar("Se crea la orden con el total correcto", orden["total"] == Decimal("16998.00"))
        revisar("Se descuenta el inventario",
                inventario.consultar(REFRI) == 0 and inventario.consultar(CAMISA) == 8)

        print("\n--- Compra sin existencias (ROLLBACK) ---")
        # La camisa sí tiene existencias, pero el refrigerador ya no.
        revisar("Se rechaza la compra", lanza(
            SinExistencias, ordenes.confirmar_compra, cliente,
            [articulo(CAMISA, 1, 499.50), articulo(REFRI, 1, 15999)]))
        revisar("No quedan datos a medias",
                inventario.consultar(CAMISA) == 8 and len(ordenes.historial(cliente)) == 1)

        print("\n--- Historial ---")
        for o in ordenes.historial(cliente):
            print(f"Orden {o['orden_id']}: ${o['total']}, {len(o['articulos'])} artículos")
        revisar("Consultar el historial del cliente",
                ordenes.historial(cliente)[0]["orden_id"] == orden["orden_id"])
        revisar("Un cliente que no existe da un error controlado",
                lanza(ClienteNoEncontrado, ordenes.historial, 0))
    finally:
        if cliente is not None:
            limpiar(cliente)


try:
    main()
except ServicioNoDisponible as e:
    revisar(f"Servicio no disponible: {e}", False)

print(f"\n{'TODO CORRECTO' if fallos == 0 else f'{fallos} FALLO(S)'}")
sys.exit(1 if fallos else 0)
