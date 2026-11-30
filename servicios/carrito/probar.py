"""Prueba del servicio de carrito. Los datos que crea se borran al final."""
import sys

import carrito
import salud
import sesiones
from conexion import redis
from errores import (
    DatosInvalidos, ProductoNoEstaEnCarrito, ServicioNoDisponible, SesionNoValida,
)

CLIENTE = 999999  # cliente de prueba
REFRI = "665f1c2e9b1a4c0012ab3456"
CAMISA = "665f1c2e9b1a4c0012ab3457"
fallos = 0


def revisar(descripcion, correcto):
    global fallos
    print(f"[{'OK' if correcto else 'FALLO'}] {descripcion}")
    if not correcto:
        fallos += 1


def lanza(error, funcion, *args):
    try:
        funcion(*args)
    except error:
        return True
    return False


def main():
    print("--- Estado del servicio ---")
    estado = salud.estado()
    print(estado)
    revisar("Redis responde", estado["estado"] == "ok")
    if estado["estado"] != "ok":
        return

    token = None
    try:
        print("\n--- Carrito ---")
        carrito.vaciar(CLIENTE)
        carrito.agregar(CLIENTE, REFRI)
        carrito.agregar(CLIENTE, CAMISA, 2)
        print(carrito.obtener(CLIENTE))
        revisar("Agregar productos", carrito.obtener(CLIENTE) == {REFRI: 1, CAMISA: 2})
        carrito.agregar(CLIENTE, CAMISA)
        revisar("Agregar el mismo producto suma la cantidad",
                carrito.obtener(CLIENTE)[CAMISA] == 3)
        carrito.modificar(CLIENTE, CAMISA, 5)
        revisar("Modificar la cantidad", carrito.obtener(CLIENTE)[CAMISA] == 5)
        ttl = redis.ttl(carrito.clave(CLIENTE))
        revisar(f"El carrito expira en 24 h ({ttl} s)", 0 < ttl <= carrito.TTL_CARRITO)
        carrito.eliminar(CLIENTE, REFRI)
        print(carrito.obtener(CLIENTE))
        revisar("Eliminar un producto", carrito.obtener(CLIENTE) == {CAMISA: 5})
        revisar("Se rechaza una cantidad de 0",
                lanza(DatosInvalidos, carrito.agregar, CLIENTE, REFRI, 0))
        revisar("Eliminar un producto que no está da un error controlado",
                lanza(ProductoNoEstaEnCarrito, carrito.eliminar, CLIENTE, REFRI))
        carrito.vaciar(CLIENTE)
        revisar("Vaciar el carrito", carrito.obtener(CLIENTE) == {})

        print("\n--- Sesiones ---")
        token = sesiones.crear(CLIENTE)
        print(sesiones.obtener(token))
        revisar("Crear y consultar una sesión", sesiones.obtener(token)["cliente_id"] == CLIENTE)
        ttl = redis.ttl(sesiones.clave(token))
        revisar(f"La sesión expira en 30 min ({ttl} s)", 0 < ttl <= sesiones.TTL_SESION)
        sesiones.cerrar(token)
        revisar("Una sesión cerrada ya no es válida",
                lanza(SesionNoValida, sesiones.obtener, token))
    finally:
        carrito.vaciar(CLIENTE)
        if token:
            sesiones.cerrar(token)


try:
    main()
except ServicioNoDisponible as e:
    revisar(f"Servicio no disponible: {e}", False)

print(f"\n{'TODO CORRECTO' if fallos == 0 else f'{fallos} FALLO(S)'}")
sys.exit(1 if fallos else 0)
