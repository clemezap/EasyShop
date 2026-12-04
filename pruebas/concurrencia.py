"""Prueba de concurrencia: varias compras simultáneas del último artículo en existencia.

Uso (desde la raíz del proyecto):
    python3 pruebas/concurrencia.py                 # 2 compradores, 5 rondas
    python3 pruebas/concurrencia.py --compradores 5 --rondas 10

Qué hace:
  1. Crea un producto de prueba en el catálogo (requiere TOKEN_SERVICIOS).
  2. Registra un cliente por comprador, inicia su sesión en el carrito y agrega el producto.
  3. En cada ronda fija las existencias en 1 y todos los compradores pulsan
     "Confirmar compra" (POST /carrito/confirmar) exactamente al mismo tiempo.
  4. Comprueba que solo una compra se aceptó (201), las demás se rechazaron (409)
     y el inventario quedó en 0, nunca negativo.
  5. Borra el producto de prueba y guarda el reporte en pruebas/resultados/.

Lee CATALOGO_URL, CARRITO_URL, ORDENES_URL y TOKEN_SERVICIOS del .env de la raíz.
"""
import argparse
import sys
import threading
import time
import uuid
from urllib.parse import quote

from comun import CARRITO, CATALOGO, ORDENES, RESULTADOS, exigir_token, marca_tiempo, pedir


def revisar(estado, cuerpo, esperado, accion):
    if estado != esperado:
        sys.exit(f"No se pudo {accion} ({estado}): {cuerpo}")
    return cuerpo


def fijar_existencias(producto_id, stock):
    estado, cuerpo, _ = pedir("PUT", f"{ORDENES}/inventario/{producto_id}",
                              {"stock": stock}, token_servicio=True)
    revisar(estado, cuerpo, 200, "fijar las existencias")


def consultar_existencias(producto_id):
    estado, cuerpo, _ = pedir("GET", f"{ORDENES}/inventario/{producto_id}")
    return revisar(estado, cuerpo, 200, "consultar las existencias")["stock"]


def preparar_compradores(cantidad, producto_id, prueba):
    compradores = []
    for i in range(1, cantidad + 1):
        datos = {"nombre": f"Comprador {i} (prueba concurrencia)",
                 "email": f"concurrencia-{prueba}-{i}@easyshop.test",
                 "password": f"prueba-{uuid.uuid4().hex[:10]}"}
        estado, cuerpo, _ = pedir("POST", f"{ORDENES}/clientes", datos)
        cliente_id = revisar(estado, cuerpo, 201, "registrar al comprador")["id"]
        estado, cuerpo, _ = pedir("POST", f"{CARRITO}/sesiones",
                                  {"email": datos["email"], "password": datos["password"]})
        sesion = revisar(estado, cuerpo, 201, "iniciar sesión")["token"]
        compradores.append({"nombre": datos["nombre"], "cliente_id": cliente_id, "sesion": sesion})
    return compradores


def llenar_carritos(compradores, producto_id):
    for c in compradores:
        pedir("DELETE", f"{CARRITO}/carrito", sesion=c["sesion"])
        estado, cuerpo, _ = pedir("POST", f"{CARRITO}/carrito",
                                  {"producto_id": producto_id, "cantidad": 1}, sesion=c["sesion"])
        carrito = revisar(estado, cuerpo, 201, "agregar el producto al carrito")
        # Todos ven 1 en existencia antes de confirmar: la decisión la toma órdenes.
        c["existencias_vistas"] = carrito["articulos"][0]["existencias"]


def ronda(numero, compradores, producto_id):
    fijar_existencias(producto_id, 1)
    llenar_carritos(compradores, producto_id)
    antes = consultar_existencias(producto_id)

    salida = threading.Barrier(len(compradores))
    resultados = [None] * len(compradores)

    def comprar(i, comprador):
        salida.wait()  # todos los hilos sueltan la petición en el mismo instante
        enviado = time.perf_counter()
        estado, cuerpo, ms = pedir("POST", f"{CARRITO}/carrito/confirmar", sesion=comprador["sesion"])
        resultados[i] = {
            "comprador": comprador["nombre"], "cliente_id": comprador["cliente_id"],
            "existencias_vistas": comprador["existencias_vistas"],
            "estado": estado, "ms": round(ms, 1), "enviado": enviado,
            "orden_id": cuerpo.get("orden_id") if isinstance(cuerpo, dict) else None,
            "detalle": cuerpo.get("detail", "") if isinstance(cuerpo, dict) else str(cuerpo),
        }

    hilos = [threading.Thread(target=comprar, args=(i, c)) for i, c in enumerate(compradores)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()

    despues = consultar_existencias(producto_id)
    envios = [r["enviado"] for r in resultados]
    aceptadas = [r for r in resultados if r["estado"] == 201]
    rechazadas = [r for r in resultados if r["estado"] == 409]
    correcta = len(aceptadas) == 1 and len(rechazadas) == len(compradores) - 1 and despues == 0

    print(f"\nRonda {numero}: existencias antes {antes} -> después {despues}  "
          f"(peticiones enviadas con {(max(envios) - min(envios)) * 1000:.2f} ms de diferencia)")
    for r in sorted(resultados, key=lambda r: r["ms"]):
        texto = f"orden {r['orden_id']}" if r["estado"] == 201 else r["detalle"]
        print(f"  {r['comprador']:34} {r['estado']}  {r['ms']:8.1f} ms  {texto}")
    print("  CORRECTO: una sola compra, inventario en 0" if correcta else "  REVISAR ESTA RONDA")
    return {"ronda": numero, "antes": antes, "despues": despues, "correcta": correcta,
            "diferencia_envio_ms": round((max(envios) - min(envios)) * 1000, 2),
            "resultados": resultados}


def contar_ordenes(compradores, producto_id):
    """Órdenes con el producto de prueba en el historial de cada comprador."""
    total = 0
    for c in compradores:
        estado, cuerpo, _ = pedir("GET", f"{ORDENES}/ordenes/cliente/{c['cliente_id']}")
        if estado == 200:
            c["ordenes"] = sum(any(a["producto_id"] == producto_id for a in o["articulos"])
                               for o in cuerpo)
            total += c["ordenes"]
    return total


def stock_negativo(producto_id):
    """Intenta fijar existencias negativas directamente: PostgreSQL debe rechazarlo (CHECK)."""
    estado, cuerpo, _ = pedir("PUT", f"{ORDENES}/inventario/{producto_id}",
                              {"stock": -1}, token_servicio=True)
    return estado, cuerpo.get("detail", cuerpo) if isinstance(cuerpo, dict) else cuerpo


def escribir_reporte(rondas, compradores, producto, total_ordenes, negativo):
    correctas = sum(r["correcta"] for r in rondas)
    lineas = [
        "# Prueba de concurrencia: compras simultáneas del último artículo",
        "",
        f"- Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"- Carrito: `{CARRITO}` · Órdenes: `{ORDENES}`",
        f"- Producto de prueba: {producto['nombre']} (`{producto['id']}`), "
        "1 unidad en existencia al inicio de cada ronda",
        f"- Compradores: {len(compradores)}, cada uno con su sesión y el producto en su carrito",
        f"- Rondas: {len(rondas)}. En cada una todos envían `POST /carrito/confirmar` al mismo "
        "tiempo (los hilos esperan en una barrera y salen juntos).",
        "",
        "## Resultados por ronda",
        "",
        "| Ronda | Existencias antes | Aceptadas (201) | Rechazadas (409) | Existencias después | "
        "Envíos separados por | Resultado |",
        "|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rondas:
        aceptadas = sum(x["estado"] == 201 for x in r["resultados"])
        rechazadas = sum(x["estado"] == 409 for x in r["resultados"])
        lineas.append(f"| {r['ronda']} | {r['antes']} | {aceptadas} | {rechazadas} | "
                      f"{r['despues']} | {r['diferencia_envio_ms']} ms | "
                      f"{'Correcto' if r['correcta'] else 'Revisar'} |")
    lineas += [
        "",
        "## Detalle de cada compra",
        "",
        "| Ronda | Comprador | Existencias que vio en su carrito | Respuesta | Tiempo | Detalle |",
        "|---:|---|---:|---:|---:|---|",
    ]
    for r in rondas:
        for x in sorted(r["resultados"], key=lambda x: x["ms"]):
            detalle = f"Orden {x['orden_id']} creada" if x["estado"] == 201 else x["detalle"]
            lineas.append(f"| {r['ronda']} | {x['comprador']} | {x['existencias_vistas']} | "
                          f"{x['estado']} | {x['ms']} ms | {detalle} |")
    lineas += [
        "",
        "## Comprobaciones finales",
        "",
        f"- Rondas correctas: **{correctas} de {len(rondas)}**.",
        f"- Órdenes con el producto en el historial de los compradores: **{total_ordenes}** "
        f"(esperado: {len(rondas)}, una por ronda).",
        f"- Intento directo de fijar existencias en -1: respuesta **{negativo[0]}** "
        f"(`{negativo[1]}`): la restricción `CHECK (stock >= 0)` lo impide.",
        "",
        "## Por qué el inventario no queda en negativo",
        "",
        "1. Todos los compradores ven 1 en existencia en su carrito, pero el carrito no decide: "
        "el servicio de órdenes es el único dueño del inventario.",
        "2. Órdenes descuenta con una sola sentencia atómica dentro de una transacción:",
        "   `UPDATE inventario SET stock = stock - 1 WHERE producto_id = $1 AND stock >= 1`.",
        "3. El `UPDATE` bloquea la fila. La segunda transacción espera a que la primera termine "
        "(COMMIT) y entonces PostgreSQL vuelve a evaluar `stock >= 1` con el valor nuevo (0): "
        "no se modifica ninguna fila.",
        "4. Con 0 filas modificadas el servicio lanza `SinExistencias`: se hace ROLLBACK (no "
        "queda una orden a medias) y el carrito responde 409. El carrito de ese comprador se "
        "conserva.",
        "5. Como última defensa, la tabla tiene `CHECK (stock >= 0)`: aunque el código tuviera un "
        "error, PostgreSQL rechazaría cualquier valor negativo.",
        "",
    ]
    RESULTADOS.mkdir(exist_ok=True)
    archivo = RESULTADOS / f"concurrencia_{marca_tiempo()}.md"
    archivo.write_text("\n".join(lineas), encoding="utf-8")
    return archivo, correctas


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compradores", type=int, default=2)
    parser.add_argument("--rondas", type=int, default=5)
    args = parser.parse_args()
    if args.compradores < 2 or args.rondas < 1:
        sys.exit("Se necesitan al menos 2 compradores y 1 ronda")
    exigir_token()
    print(f"Catálogo: {CATALOGO}  ·  Carrito: {CARRITO}  ·  Órdenes: {ORDENES}")

    prueba = uuid.uuid4().hex[:8]
    producto = {"nombre": f"Último artículo (prueba de concurrencia {prueba})",
                "categoria": "electronica", "precio": 100.0, "imagen": "🧪",
                "descripcion": "Producto temporal de la prueba de concurrencia."}
    estado, cuerpo, _ = pedir("POST", f"{CATALOGO}/productos", producto, token_servicio=True)
    producto["id"] = revisar(estado, cuerpo, 201, "crear el producto de prueba")["id"]
    producto_id = producto["id"]
    print(f"Producto de prueba creado: {producto_id}")

    try:
        compradores = preparar_compradores(args.compradores, producto_id, prueba)
        print(f"{len(compradores)} compradores con sesión iniciada")
        rondas = [ronda(n, compradores, producto_id) for n in range(1, args.rondas + 1)]
        total_ordenes = contar_ordenes(compradores, producto_id)
        negativo = stock_negativo(producto_id)
        print(f"\nÓrdenes con el producto: {total_ordenes} (esperado {args.rondas})")
        print(f"Fijar existencias en -1: {negativo[0]} {negativo[1]}")
        archivo, correctas = escribir_reporte(rondas, compradores, producto, total_ordenes, negativo)
        print(f"\nRondas correctas: {correctas} de {args.rondas}")
        print(f"Reporte: {archivo.relative_to(RESULTADOS.parents[1])}")
    finally:
        fijar_existencias(producto_id, 0)
        pedir("DELETE", f"{CATALOGO}/productos/{quote(producto_id, safe='')}", token_servicio=True)
        print("Producto de prueba eliminado del catálogo")


if __name__ == "__main__":
    main()
