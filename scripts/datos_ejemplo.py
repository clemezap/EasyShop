"""Carga los productos establecidos de la tienda, sus existencias, reseñas y una cuenta de demostración.

Uso:  python3 scripts/datos_ejemplo.py

Lee del .env de la raíz CATALOGO_URL, ORDENES_URL (IP pública de cada EC2) y
TOKEN_SERVICIOS (crear productos y fijar existencias son operaciones protegidas).

No escribe en ninguna base directamente: cada dato lo guarda el servicio dueño
(productos y reseñas -> catálogo, existencias y clientes -> órdenes).
Se puede ejecutar varias veces: no repite productos que ya existen con el mismo nombre.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def leer_env():
    """Variables del .env de la raíz (sin dependencias externas); el entorno tiene prioridad."""
    valores = {}
    archivo = Path(__file__).resolve().parents[1] / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                clave, valor = linea.split("=", 1)
                valores[clave.strip()] = valor.strip()
    return {**valores, **os.environ}


ENV = leer_env()
CATALOGO = ENV.get("CATALOGO_URL", "http://127.0.0.1:8001").rstrip("/")
ORDENES = ENV.get("ORDENES_URL", "http://127.0.0.1:8003").rstrip("/")
TOKEN = ENV.get("TOKEN_SERVICIOS", "")

# Cuenta de prueba para la tienda (solo para desarrollo y la demostración)
DEMO = {"nombre": "Cliente Demo", "email": "demo@easyshop.test", "password": "demo1234"}

# (producto, existencias, reseñas [(calificación, comentario)])
PRODUCTOS = [
    ({"nombre": "Refrigerador 11 pies", "categoria": "electrodomesticos", "precio": 15999.0,
      "imagen": "🧊", "descripcion": "Refrigerador top mount con despachador de agua.",
      "atributos": {"capacidad_litros": 300, "consumo_kwh": 350, "color": "gris"}},
     5, [(5, "Enfría muy bien y es silencioso"), (4, "Buen tamaño para una familia")]),
    ({"nombre": "Lavadora 19 kg", "categoria": "electrodomesticos", "precio": 8999.0,
      "imagen": "🧺", "descripcion": "Lavadora de carga superior con 12 ciclos de lavado.",
      "atributos": {"carga_kg": 19, "tipo": "carga superior", "ciclos": 12}},
     3, [(4, "Lava bien, aunque es algo ruidosa")]),
    ({"nombre": "Licuadora 10 velocidades", "categoria": "electrodomesticos", "precio": 1299.0,
      "imagen": "🥤", "descripcion": "Vaso de vidrio y cuchillas de acero inoxidable.",
      "atributos": {"potencia_w": 600, "capacidad_litros": 1.5, "velocidades": 10}},
     12, []),
    ({"nombre": "Cafetera de goteo", "categoria": "electrodomesticos", "precio": 899.0,
      "imagen": "☕", "descripcion": "Cafetera programable para 12 tazas.",
      "atributos": {"tazas": 12, "programable": True}},
     20, [(5, "El café sale muy caliente")]),
    ({"nombre": "Camisa de mezclilla", "categoria": "ropa", "precio": 499.0,
      "imagen": "👕", "descripcion": "Camisa de manga larga, corte regular.",
      "atributos": {"talla": "M", "color": "azul", "material": "algodón"}},
     30, [(5, "La tela es muy cómoda")]),
    ({"nombre": "Tenis para correr", "categoria": "ropa", "precio": 1499.0,
      "imagen": "👟", "descripcion": "Suela amortiguada para entrenamiento diario.",
      "atributos": {"talla_mx": 26, "color": "negro", "genero": "unisex"}},
     15, [(4, "Ligeros, pero tallan un poco chico")]),
    ({"nombre": "Chamarra impermeable", "categoria": "ropa", "precio": 1199.0,
      "imagen": "🧥", "descripcion": "Chamarra ligera con capucha.",
      "atributos": {"talla": "L", "color": "verde olivo", "impermeable": True}},
     8, []),
    ({"nombre": "Pantalla 55 pulgadas 4K", "categoria": "electronica", "precio": 9999.0,
      "imagen": "📺", "descripcion": "Smart TV con HDR y tres entradas HDMI.",
      "atributos": {"pulgadas": 55, "resolucion": "3840x2160", "smart_tv": True}},
     6, [(5, "Excelente imagen"), (3, "El control remoto es pequeño")]),
    ({"nombre": "Laptop 14 pulgadas", "categoria": "electronica", "precio": 15499.0,
      "imagen": "💻", "descripcion": "Laptop ligera para trabajo y escuela.",
      "atributos": {"ram_gb": 16, "almacenamiento": "512 GB SSD", "procesador": "8 núcleos"}},
     4, [(5, "Muy rápida")]),
    ({"nombre": "Audífonos inalámbricos", "categoria": "electronica", "precio": 1299.0,
      "imagen": "🎧", "descripcion": "Audífonos de diadema con cancelación de ruido.",
      "atributos": {"bluetooth": "5.3", "bateria_horas": 30, "cancelacion_ruido": True}},
     25, [(4, "Buena batería")]),
    ({"nombre": "Smartphone 128 GB", "categoria": "electronica", "precio": 6999.0,
      "imagen": "📱", "descripcion": "Pantalla de 6.5 pulgadas y cámara de 50 MP.",
      "atributos": {"almacenamiento_gb": 128, "pantalla_pulgadas": 6.5, "camara_mp": 50}},
     1, []),
    ({"nombre": "Sofá de 3 plazas", "categoria": "hogar", "precio": 7499.0,
      "imagen": "🛋️", "descripcion": "Sofá tapizado en tela, patas de madera.",
      "atributos": {"plazas": 3, "material": "tela", "color": "gris"}},
     2, [(5, "Muy cómodo")]),
    ({"nombre": "Lámpara de mesa", "categoria": "hogar", "precio": 449.0,
      "imagen": "💡", "descripcion": "Lámpara LED con luz cálida.",
      "atributos": {"potencia_w": 9, "color_luz": "cálida"}},
     18, []),
    ({"nombre": "Juego de sartenes", "categoria": "hogar", "precio": 1099.0,
      "imagen": "🍳", "descripcion": "Tres sartenes antiadherentes.",
      "atributos": {"piezas": 3, "antiadherente": True}},
     9, [(4, "Nada se pega")]),
]


def pedir(metodo, url, cuerpo=None):
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    encabezados = {"Content-Type": "application/json"}
    if TOKEN:
        encabezados["X-Token-Servicio"] = TOKEN
    peticion = urllib.request.Request(url, data=datos, method=metodo, headers=encabezados)
    try:
        with urllib.request.urlopen(peticion, timeout=15) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")
    except urllib.error.URLError as e:
        sys.exit(f"No se pudo conectar con {url}: {e.reason}")


def main():
    print(f"Catálogo: {CATALOGO}  ·  Órdenes: {ORDENES}")
    estado, cuerpo = pedir("POST", f"{ORDENES}/clientes", DEMO)
    if estado == 201:
        cliente_id = cuerpo["id"]
        print(f"Cuenta de demostración creada (cliente {cliente_id})")
    elif estado == 409:
        estado, cuerpo = pedir("POST", f"{ORDENES}/clientes/autenticar",
                               {"email": DEMO["email"], "password": DEMO["password"]})
        cliente_id = cuerpo["id"] if estado == 200 else 1
        print("La cuenta de demostración ya existía")
    else:
        sys.exit(f"No se pudo crear la cuenta ({estado}): {cuerpo}")

    estado, cuerpo = pedir("GET", f"{CATALOGO}/productos")
    if estado != 200:
        sys.exit(f"El catálogo no responde ({estado}): {cuerpo}")
    existentes = {p["nombre"] for p in cuerpo["datos"]}

    for producto, stock, resenas in PRODUCTOS:
        if producto["nombre"] in existentes:
            print(f"  ya existe: {producto['nombre']}")
            continue
        estado, cuerpo = pedir("POST", f"{CATALOGO}/productos", producto)
        if estado == 403:
            sys.exit("El catálogo pidió el token: define TOKEN_SERVICIOS en el .env de la raíz.")
        if estado != 201:
            print(f"  ERROR {producto['nombre']} ({estado}): {cuerpo}")
            continue
        producto_id = cuerpo["id"]
        estado, cuerpo = pedir("PUT", f"{ORDENES}/inventario/{producto_id}", {"stock": stock})
        if estado != 200:
            print(f"  ERROR existencias de {producto['nombre']} ({estado}): {cuerpo}")
        for calificacion, comentario in resenas:
            pedir("POST", f"{CATALOGO}/productos/{producto_id}/resenas", {
                "cliente_id": cliente_id, "cliente_nombre": DEMO["nombre"],
                "calificacion": calificacion, "comentario": comentario})
        print(f"  creado: {producto['imagen']} {producto['nombre']} ({stock} en existencia)")


if __name__ == "__main__":
    main()
