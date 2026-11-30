"""Prueba del servicio de catálogo. Los datos que crea se borran al final."""
import sys
import time

import cache
import esquema
import productos
import resenas
import salud
from conexion import redis
from errores import DatosInvalidos, ProductoNoEncontrado, ServicioNoDisponible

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


def cronometrar(funcion, *args):
    inicio = time.perf_counter()
    resultado = funcion(*args)
    return resultado, (time.perf_counter() - inicio) * 1000


def main():
    print("--- Estado del servicio ---")
    estado = salud.estado()
    print(estado)
    revisar("MongoDB y Redis responden", estado["estado"] == "ok")
    if estado["estado"] != "ok":
        return

    print("\n--- Esquema e índices ---")
    esquema.preparar()
    revisar("Colecciones e índices creados", True)

    creados = []
    try:
        print("\n--- Productos con atributos distintos ---")
        refri = productos.crear({
            "nombre": "Refrigerador de prueba", "categoria": "electrodomesticos",
            "precio": 15999.0, "descripcion": "Color gris",
            "atributos": {"capacidad_litros": 300, "consumo_kwh": 350},
        })
        creados.append(refri)
        camisa = productos.crear({
            "nombre": "Camisa de prueba", "categoria": "ropa", "precio": 499.0,
            "atributos": {"talla": "M", "color": "azul"},
        })
        creados.append(camisa)
        revisar("Se crearon un refrigerador y una camisa", True)
        revisar("Se rechaza un precio negativo ($jsonSchema)", lanza(
            DatosInvalidos, productos.crear,
            {"nombre": "X", "categoria": "ropa", "precio": -5, "atributos": {}}))
        revisar("Se rechaza una categoría desconocida ($jsonSchema)", lanza(
            DatosInvalidos, productos.crear,
            {"nombre": "X", "categoria": "otra", "precio": 5, "atributos": {}}))

        print("\n--- Listar y filtrar ---")
        ids = {p["id"] for p in productos.listar()[0]}
        revisar("Listar el catálogo", {refri, camisa} <= ids)
        ids = {p["id"] for p in productos.listar(categoria="ropa")[0]}
        revisar("Filtrar por categoría", camisa in ids and refri not in ids)
        ids = {p["id"] for p in productos.listar(precio_min=10000, precio_max=20000)[0]}
        revisar("Filtrar por precio", refri in ids and camisa not in ids)

        print("\n--- Caché (cache-aside) ---")
        (_, origen1), ms1 = cronometrar(productos.obtener, refri)
        (producto, origen2), ms2 = cronometrar(productos.obtener, refri)
        print(f"1a consulta: {origen1} ({ms1:.1f} ms) | 2a consulta: {origen2} ({ms2:.1f} ms)")
        print(producto)
        revisar("La 1a consulta viene de MongoDB y la 2a de Redis",
                origen1 == "mongodb" and origen2 == "cache")
        ttl = redis.ttl(cache.clave_producto(refri))
        revisar(f"La clave tiene TTL ({ttl} s)", 0 < ttl <= cache.TTL_PRODUCTO)
        productos.actualizar(refri, {"precio": 14999.0})
        producto, origen = productos.obtener(refri)
        revisar("Al actualizar se invalida la caché",
                origen == "mongodb" and producto["precio"] == 14999.0)

        print("\n--- Reseñas ---")
        resenas.registrar(refri, 1, 5, "Enfría muy bien")
        time.sleep(0.05)  # para que las fechas sean distintas
        resenas.registrar(refri, 2, 3, "Hace algo de ruido")
        lista = resenas.listar(refri)
        for r in lista:
            print(f"{r['calificacion']}/5 - {r['comentario']}")
        revisar("Registrar y consultar reseñas",
                [r["comentario"] for r in lista] == ["Hace algo de ruido", "Enfría muy bien"])
        revisar("Se rechaza una calificación de 9 ($jsonSchema)",
                lanza(DatosInvalidos, resenas.registrar, refri, 1, 9))
    finally:
        for producto_id in creados:
            productos.eliminar(producto_id)

    print("\n--- Producto eliminado ---")
    revisar("Consultarlo da un error controlado",
            lanza(ProductoNoEncontrado, productos.obtener, refri))


try:
    main()
except ServicioNoDisponible as e:
    revisar(f"Servicio no disponible: {e}", False)

print(f"\n{'TODO CORRECTO' if fallos == 0 else f'{fallos} FALLO(S)'}")
sys.exit(1 if fallos else 0)
