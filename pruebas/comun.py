"""Funciones compartidas por las pruebas de rendimiento y concurrencia (sin dependencias externas)."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
RESULTADOS = Path(__file__).resolve().parent / "resultados"


def leer_env():
    """Variables del .env de la raíz; las variables de entorno tienen prioridad."""
    valores = {}
    archivo = RAIZ / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip()
    return {**valores, **os.environ}


ENV = leer_env()
CATALOGO = ENV.get("CATALOGO_URL", "http://127.0.0.1:8001").rstrip("/")
CARRITO = ENV.get("CARRITO_URL", "http://127.0.0.1:8002").rstrip("/")
ORDENES = ENV.get("ORDENES_URL", "http://127.0.0.1:8003").rstrip("/")
TOKEN = ENV.get("TOKEN_SERVICIOS", "")


def pedir(metodo, url, cuerpo=None, token_servicio=False, sesion=None, tiempo_limite=20):
    """Hace la petición y devuelve (estado, cuerpo, milisegundos medidos en el cliente)."""
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    encabezados = {"Content-Type": "application/json"}
    if token_servicio:
        encabezados["X-Token-Servicio"] = TOKEN
    if sesion:
        encabezados["Authorization"] = f"Bearer {sesion}"
    peticion = urllib.request.Request(url, data=datos, method=metodo, headers=encabezados)
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=tiempo_limite) as r:
            contenido = r.read()
            estado = r.status
    except urllib.error.HTTPError as e:
        contenido = e.read()
        estado = e.code
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo conectar con {url}: {e.reason}")
    ms = (time.perf_counter() - inicio) * 1000
    try:
        cuerpo = json.loads(contenido or b"null")
    except json.JSONDecodeError:
        cuerpo = contenido.decode(errors="replace")
    return estado, cuerpo, ms


def exigir_token():
    if not TOKEN:
        sys.exit("Falta TOKEN_SERVICIOS en el .env de la raíz (el mismo de las EC2).")


def percentil(valores, p):
    """Percentil con interpolación lineal (p entre 0 y 100)."""
    ordenados = sorted(valores)
    if not ordenados:
        return 0.0
    k = (len(ordenados) - 1) * p / 100
    abajo = int(k)
    arriba = min(abajo + 1, len(ordenados) - 1)
    return ordenados[abajo] + (ordenados[arriba] - ordenados[abajo]) * (k - abajo)


def marca_tiempo():
    return time.strftime("%Y%m%d_%H%M%S")
