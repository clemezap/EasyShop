"""Prueba de rendimiento: tiempo de respuesta del catálogo con y sin caché (Redis).

Uso (desde la raíz del proyecto):
    python3 pruebas/rendimiento.py                  # con caché, pausa para apagar Redis, sin caché
    python3 pruebas/rendimiento.py --modo con       # solo con caché (Redis encendido)
    python3 pruebas/rendimiento.py --modo sin       # solo sin caché (Redis apagado)

Opciones:
    --peticiones 100       peticiones por escenario (por defecto 100)
    --endpoint detalle     detalle = GET /productos/{id}; lista = GET /productos
    --producto ID          producto a consultar (por defecto el primero del catálogo)
    --concurrentes 1       peticiones al mismo tiempo (1 = una tras otra)

Lee CATALOGO_URL del .env de la raíz. Cada escenario se guarda en
pruebas/resultados/rendimiento_<con|sin>.json; cuando existen los dos se genera el
reporte: tabla (Markdown), datos (CSV) y gráfica (SVG).

Se miden dos tiempos por petición:
  - cliente: lo que tarda la respuesta en llegar a esta computadora (incluye la red).
  - servidor: el campo "ms" que devuelve la API (solo la consulta a Redis o MongoDB).
"""
import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from comun import CATALOGO, RESULTADOS, pedir, percentil

ESCENARIOS = {"con": "Con caché (Redis)", "sin": "Sin caché (MongoDB)"}
COLORES = {"con": "#257de0", "sin": "#f47230"}


# --- Medición ---

def salud():
    estado, cuerpo, _ = pedir("GET", f"{CATALOGO}/health", tiempo_limite=10)
    if not isinstance(cuerpo, dict) or "redis" not in cuerpo:
        sys.exit(f"El catálogo no respondió /health ({estado}): {cuerpo}")
    if not cuerpo.get("mongodb"):
        sys.exit("MongoDB del catálogo no está disponible: no se puede medir.")
    return cuerpo


def elegir_url(args):
    if args.endpoint == "lista":
        return f"{CATALOGO}/productos", "GET /productos"
    producto = args.producto
    if not producto:
        estado, cuerpo, _ = pedir("GET", f"{CATALOGO}/productos")
        if estado != 200 or not cuerpo["datos"]:
            sys.exit("El catálogo no tiene productos. Ejecuta antes scripts/datos_ejemplo.py")
        producto = cuerpo["datos"][0]["id"]
        print(f"Producto: {cuerpo['datos'][0]['nombre']} ({producto})")
    return f"{CATALOGO}/productos/{quote(producto, safe='')}", f"GET /productos/{producto}"


def una_peticion(url):
    estado, cuerpo, ms_cliente = pedir("GET", url)
    if estado != 200:
        return {"estado": estado, "origen": "error", "cliente_ms": ms_cliente, "servidor_ms": None}
    return {"estado": estado, "origen": cuerpo["origen"],
            "cliente_ms": round(ms_cliente, 2), "servidor_ms": cuerpo["ms"]}


def medir(modo, args):
    datos_salud = salud()
    if modo == "con" and not datos_salud["redis"]:
        sys.exit("Redis del catálogo está apagado. Enciéndelo: docker compose start redis")
    if modo == "sin" and datos_salud["redis"]:
        sys.exit("Redis del catálogo sigue encendido. En la EC2 del catálogo: "
                 "cd ~/EasyShop/servicios/catalogo && docker compose stop redis")

    url, descripcion = elegir_url(args)
    print(f"\n== {ESCENARIOS[modo]}: {args.peticiones} peticiones a {descripcion} "
          f"({args.concurrentes} a la vez)")

    # Calentamiento: con caché, la primera consulta llena Redis (cache miss).
    primera = una_peticion(url)
    print(f"Primera petición (calentamiento): {primera['origen']}, "
          f"{primera['cliente_ms']:.1f} ms cliente / {primera['servidor_ms']} ms servidor")

    inicio = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrentes) as hilos:
        muestras = list(hilos.map(una_peticion, [url] * args.peticiones))
    duracion = time.perf_counter() - inicio

    for i, m in enumerate(muestras, 1):
        m["n"] = i
    errores = sum(m["origen"] == "error" for m in muestras)
    origenes = {o: sum(m["origen"] == o for m in muestras) for o in ("cache", "mongodb", "error")}
    print(f"Listo en {duracion:.1f} s  ·  origen: {origenes}")
    esperado = "cache" if modo == "con" else "mongodb"
    if origenes[esperado] != args.peticiones:
        print(f"AVISO: {args.peticiones - origenes[esperado]} respuestas no vinieron de "
              f"'{esperado}'. Revisa que Redis esté como debe y vuelve a ejecutar.")
    if errores:
        print(f"AVISO: {errores} peticiones fallaron.")

    resultado = {
        "modo": modo, "escenario": ESCENARIOS[modo], "endpoint": descripcion,
        "catalogo": CATALOGO, "peticiones": args.peticiones, "concurrentes": args.concurrentes,
        "fecha": time.strftime("%Y-%m-%d %H:%M:%S"), "duracion_s": round(duracion, 3),
        "primera": primera, "origenes": origenes, "muestras": muestras,
    }
    RESULTADOS.mkdir(exist_ok=True)
    archivo = RESULTADOS / f"rendimiento_{modo}.json"
    archivo.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Guardado en {archivo.relative_to(RESULTADOS.parents[1])}")
    imprimir_resumen(resultado)
    return resultado


# --- Estadísticas ---

def estadisticas(valores):
    valores = [v for v in valores if v is not None]
    if not valores:
        return None
    return {
        "promedio": sum(valores) / len(valores),
        "minimo": min(valores),
        "p50": percentil(valores, 50),
        "p95": percentil(valores, 95),
        "p99": percentil(valores, 99),
        "maximo": max(valores),
    }


def resumen(resultado):
    muestras = resultado["muestras"]
    return {
        "cliente": estadisticas([m["cliente_ms"] for m in muestras if m["origen"] != "error"]),
        "servidor": estadisticas([m["servidor_ms"] for m in muestras]),
        "por_segundo": len(muestras) / resultado["duracion_s"] if resultado["duracion_s"] else 0,
    }


def imprimir_resumen(resultado):
    r = resumen(resultado)
    for tipo in ("servidor", "cliente"):
        e = r[tipo]
        if e:
            print(f"  {tipo:8}  promedio {e['promedio']:7.2f} ms · p50 {e['p50']:7.2f} · "
                  f"p95 {e['p95']:7.2f} · máx {e['maximo']:7.2f}")
    print(f"  {r['por_segundo']:.1f} peticiones por segundo")


# --- Reporte ---

def tabla_markdown(con, sin):
    rc, rs = resumen(con), resumen(sin)
    filas = [
        "| Métrica | Con caché (Redis) | Sin caché (MongoDB) | Diferencia |",
        "|---|---:|---:|---:|",
    ]

    def fila(nombre, a, b):
        veces = f"{b / a:.1f}× más lento sin caché" if a else "—"
        filas.append(f"| {nombre} | {a:.2f} ms | {b:.2f} ms | {veces} |")

    for tipo, titulo in (("servidor", "servidor"), ("cliente", "cliente (incluye red)")):
        for clave, nombre in (("promedio", "Promedio"), ("p50", "Mediana (p50)"),
                              ("p95", "p95"), ("p99", "p99"), ("minimo", "Mínimo"),
                              ("maximo", "Máximo")):
            fila(f"{nombre} {titulo}", rc[tipo][clave], rs[tipo][clave])
    filas.append(f"| Peticiones por segundo | {rc['por_segundo']:.1f} | "
                 f"{rs['por_segundo']:.1f} | — |")
    def origen(r):
        return ", ".join(f"{n} de {o}" for o, n in r["origenes"].items() if n)

    filas.append(f"| Origen de las respuestas | {origen(con)} | {origen(sin)} | — |")
    return "\n".join(filas)


def conclusiones(con, sin):
    rc, rs = resumen(con), resumen(sin)
    s_con, s_sin = rc["servidor"]["promedio"], rs["servidor"]["promedio"]
    c_con, c_sin = rc["cliente"]["promedio"], rs["cliente"]["promedio"]
    red = c_con - s_con
    mejora_servidor = (1 - s_con / s_sin) * 100 if s_sin else 0
    mejora_cliente = (1 - c_con / c_sin) * 100 if c_sin else 0
    return "\n".join([
        f"- En el servidor, la consulta tarda en promedio **{s_con:.2f} ms con caché** y "
        f"**{s_sin:.2f} ms sin caché**: la caché reduce el tiempo de la consulta un "
        f"**{mejora_servidor:.0f} %** ({s_sin / s_con:.1f} veces más rápido)." if s_con else "",
        f"- Visto desde el cliente, el promedio baja de {c_sin:.2f} ms a {c_con:.2f} ms "
        f"({mejora_cliente:.0f} %). Unos {red:.1f} ms de cada respuesta son red y HTTP entre esta "
        "computadora y la EC2; la caché no los elimina, por eso la mejora vista desde el cliente "
        "es menor que en el servidor.",
        f"- Con caché, {con['origenes']['cache']} de {con['peticiones']} respuestas salieron de "
        f"Redis; la primera petición (calentamiento) salió de **{con['primera']['origen']}** y "
        "guardó el resultado con su TTL (cache-aside).",
        f"- Sin caché, las {sin['origenes']['mongodb']} respuestas salieron de MongoDB: el "
        "catálogo siguió funcionando con Redis apagado, solo más lento (tolerancia a fallos).",
        f"- p95: {rc['servidor']['p95']:.2f} ms con caché contra {rs['servidor']['p95']:.2f} ms "
        "sin caché en el servidor: con Redis los tiempos además son más estables.",
    ])


def grafica_svg(con, sin):
    """Barras agrupadas (promedio, p50, p95) del tiempo en el servidor y en el cliente."""
    metricas = [("promedio", "Promedio"), ("p50", "p50"), ("p95", "p95")]
    paneles = [("servidor", "Tiempo en el servidor (consulta)"),
               ("cliente", "Tiempo total en el cliente (incluye red)")]
    datos = {"con": resumen(con), "sin": resumen(sin)}
    ancho_panel, alto, margen_izq, base_y, alto_plot = 420, 410, 56, 330, 210
    ancho = ancho_panel * len(paneles) + 20
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" '
        f'viewBox="0 0 {ancho} {alto}" font-family="-apple-system, Segoe UI, Helvetica, Arial, '
        'sans-serif">',
        f'<rect width="{ancho}" height="{alto}" fill="#ffffff"/>',
        f'<text x="20" y="28" font-size="17" font-weight="600" fill="#191919">'
        f'Catálogo: {con["peticiones"]} peticiones a {escapar(con["endpoint"][:40])}</text>',
    ]
    # Leyenda
    x = 20
    for modo in ("con", "sin"):
        partes.append(f'<rect x="{x}" y="42" width="12" height="12" rx="2" fill="{COLORES[modo]}"/>')
        partes.append(f'<text x="{x + 18}" y="52" font-size="13" fill="#191919">'
                      f'{ESCENARIOS[modo]}</text>')
        x += 190

    for i, (tipo, titulo) in enumerate(paneles):
        x0 = 20 + i * ancho_panel
        maximo = max(datos[m][tipo][k] for m in ("con", "sin") for k, _ in metricas)
        tope = escala_bonita(maximo)
        partes.append(f'<text x="{x0}" y="{base_y - alto_plot - 22}" font-size="14" '
                      f'font-weight="600" fill="#191919">{titulo}</text>')
        # Cuadrícula y eje
        for paso in range(5):
            valor = tope * paso / 4
            y = base_y - alto_plot * paso / 4
            partes.append(f'<line x1="{x0 + margen_izq}" x2="{x0 + ancho_panel - 20}" y1="{y:.1f}" '
                          f'y2="{y:.1f}" stroke="{"#bdbdbd" if paso == 0 else "#ececec"}"/>')
            partes.append(f'<text x="{x0 + margen_izq - 6}" y="{y + 4:.1f}" font-size="11" '
                          f'text-anchor="end" fill="#666666">{formato(valor)} ms</text>')
        ancho_grupo = (ancho_panel - margen_izq - 40) / len(metricas)
        barra = min(34, (ancho_grupo - 24) / 2)
        for j, (clave, nombre) in enumerate(metricas):
            centro = x0 + margen_izq + ancho_grupo * (j + 0.5)
            for k, modo in enumerate(("con", "sin")):
                valor = datos[modo][tipo][clave]
                h = max(1.0, alto_plot * valor / tope)
                bx = centro - barra - 1 + k * (barra + 2)
                partes.append(barra_redondeada(bx, base_y, barra, h, COLORES[modo]))
                partes.append(f'<text x="{bx + barra / 2:.1f}" y="{base_y - h - 5:.1f}" '
                              f'font-size="11" text-anchor="middle" fill="#191919">'
                              f'{formato(valor)}</text>')
            partes.append(f'<text x="{centro:.1f}" y="{base_y + 18}" font-size="12" '
                          f'text-anchor="middle" fill="#666666">{nombre}</text>')
    partes.append(f'<text x="20" y="{alto - 14}" font-size="11" fill="#666666">'
                  f'Fecha: {sin["fecha"]} · {con["concurrentes"]} petición(es) a la vez · '
                  'milisegundos, menos es mejor</text>')
    partes.append("</svg>")
    return "\n".join(partes)


def barra_redondeada(x, base, ancho, alto, color):
    """Barra con las esquinas superiores redondeadas (4 px) y la base recta."""
    r = min(4, ancho / 2, alto)
    return (f'<path d="M{x:.1f},{base} V{base - alto + r:.1f} Q{x:.1f},{base - alto:.1f} '
            f'{x + r:.1f},{base - alto:.1f} H{x + ancho - r:.1f} Q{x + ancho:.1f},{base - alto:.1f} '
            f'{x + ancho:.1f},{base - alto + r:.1f} V{base} Z" fill="{color}"/>')


def escala_bonita(maximo):
    if maximo <= 0:
        return 1
    potencia = 10 ** len(str(int(maximo))) / 10
    for factor in (1, 2, 2.5, 5, 10):
        if potencia * factor >= maximo * 1.1:
            return potencia * factor
    return potencia * 10


def formato(valor):
    return f"{valor:.0f}" if valor >= 100 else f"{valor:.1f}" if valor >= 10 else f"{valor:.2f}"


def escapar(texto):
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generar_reporte():
    archivos = {m: RESULTADOS / f"rendimiento_{m}.json" for m in ESCENARIOS}
    if not all(a.exists() for a in archivos.values()):
        return
    con, sin = (json.loads(archivos[m].read_text(encoding="utf-8")) for m in ("con", "sin"))

    with open(RESULTADOS / "rendimiento.csv", "w", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        escritor.writerow(["escenario", "n", "origen", "estado", "cliente_ms", "servidor_ms"])
        for r in (con, sin):
            for m in r["muestras"]:
                escritor.writerow([r["modo"], m["n"], m["origen"], m["estado"],
                                   m["cliente_ms"], m["servidor_ms"]])

    (RESULTADOS / "rendimiento.svg").write_text(grafica_svg(con, sin), encoding="utf-8")

    reporte = "\n".join([
        "# Prueba de rendimiento del catálogo: con y sin caché",
        "",
        f"- Endpoint: `{con['endpoint']}` en `{con['catalogo']}`",
        f"- Peticiones por escenario: {con['peticiones']} con caché ({con['concurrentes']} a la "
        f"vez) y {sin['peticiones']} sin caché ({sin['concurrentes']} a la vez), más una de "
        "calentamiento en cada uno que no se cuenta",
        f"- Con caché: {con['fecha']} · Sin caché (Redis detenido): {sin['fecha']}",
        "- Tiempo en el servidor: campo `ms` de la API (solo la consulta a Redis o MongoDB).",
        "- Tiempo en el cliente: desde que se envía la petición hasta recibir la respuesta.",
        "",
        "## Resultados",
        "",
        tabla_markdown(con, sin),
        "",
        "![Gráfica](rendimiento.svg)",
        "",
        "## Conclusiones",
        "",
        conclusiones(con, sin),
        "",
        "Datos de cada petición: `rendimiento.csv`.",
        "",
    ])
    (RESULTADOS / "rendimiento.md").write_text(reporte, encoding="utf-8")
    print("\nReporte: pruebas/resultados/rendimiento.md (tabla y conclusiones), "
          "rendimiento.svg (gráfica) y rendimiento.csv (datos)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--modo", choices=["ambos", "con", "sin"], default="ambos")
    parser.add_argument("--peticiones", type=int, default=100)
    parser.add_argument("--endpoint", choices=["detalle", "lista"], default="detalle")
    parser.add_argument("--producto")
    parser.add_argument("--concurrentes", type=int, default=1)
    args = parser.parse_args()
    if args.peticiones < 1 or args.concurrentes < 1:
        sys.exit("--peticiones y --concurrentes deben ser mayores que 0")

    print(f"Catálogo: {CATALOGO}")
    if args.modo in ("ambos", "con"):
        medir("con", args)
    if args.modo == "ambos":
        input("\nAhora detén Redis en la EC2 del catálogo:\n"
              "    cd ~/EasyShop/servicios/catalogo && docker compose stop redis\n"
              "y presiona Enter para continuar... ")
    if args.modo in ("ambos", "sin"):
        medir("sin", args)
        print("\nNo olvides encender Redis: docker compose start redis")
    generar_reporte()


if __name__ == "__main__":
    main()
