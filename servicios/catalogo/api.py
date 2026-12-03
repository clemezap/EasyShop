"""API e interfaz web del servicio de catálogo: http://127.0.0.1:8001"""
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Body, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import cache
import esquema
import productos
import resenas
import salud
from errores import AccesoDenegado, DatosInvalidos, ProductoNoEncontrado, ServicioNoDisponible
from seguridad import requiere_token

WEB = Path(__file__).parent / "web"
Entero = Annotated[int, Field(ge=-(2**31), le=2**31 - 1)]  # int de 32 bits de MongoDB


@asynccontextmanager
async def al_iniciar(_):
    try:
        esquema.preparar()
        resenas.sincronizar_resumenes()
    except ServicioNoDisponible as e:
        logging.warning("No se preparó el esquema: %s. Reinicia el servicio.", e)
    yield


app = FastAPI(title="EasyShop - Catálogo", lifespan=al_iniciar)


# --- Errores controlados ---

def responder_error(codigo):
    return lambda _peticion, error: JSONResponse({"detail": str(error)}, codigo)


app.add_exception_handler(DatosInvalidos, responder_error(400))
app.add_exception_handler(AccesoDenegado, responder_error(403))
app.add_exception_handler(ProductoNoEncontrado, responder_error(404))
app.add_exception_handler(ServicioNoDisponible, responder_error(503))


@app.exception_handler(RequestValidationError)
def peticion_invalida(_: Request, error: RequestValidationError):
    campos = ", ".join(str(e["loc"][-1]) for e in error.errors())
    return JSONResponse({"detail": f"Valor no válido en: {campos}"}, 422)


# --- Estado ---

@app.get("/health")
def health():
    estado = salud.estado()
    return JSONResponse(estado, 503 if estado["estado"] == "no disponible" else 200)


# --- Productos ---

@app.get("/categorias")
def listar_categorias():
    return [{"id": clave, "nombre": nombre} for clave, nombre in esquema.CATEGORIAS.items()]


def medir(funcion, *args):
    """Ejecuta la consulta y agrega el origen y los milisegundos que tardó."""
    inicio = time.perf_counter()
    datos, origen = funcion(*args)
    return {"datos": datos, "origen": origen, "ms": round((time.perf_counter() - inicio) * 1000, 1)}


@app.get("/productos")
def listar_productos(categoria: str | None = None,
                     precio_min: float | None = None, precio_max: float | None = None):
    return medir(productos.listar, categoria, precio_min, precio_max)


@app.get("/productos/{producto_id}")
def obtener_producto(producto_id: str):
    respuesta = medir(productos.obtener, producto_id)
    respuesta["ttl"] = cache.tiempo_restante(cache.clave_producto(producto_id))
    return respuesta


# Crear, editar y eliminar productos es del administrador (requiere el token).
SoloServicios = [Depends(requiere_token)]


@app.post("/productos", status_code=201, dependencies=SoloServicios)
def crear_producto(datos: Annotated[dict, Body()]):
    # Los valores los valida MongoDB con $jsonSchema.
    return {"id": productos.crear(datos)}


@app.put("/productos/{producto_id}", dependencies=SoloServicios)
def actualizar_producto(producto_id: str, cambios: Annotated[dict, Body()]):
    productos.actualizar(producto_id, cambios)
    return {"id": producto_id}


@app.delete("/productos/{producto_id}", status_code=204, dependencies=SoloServicios)
def eliminar_producto(producto_id: str):
    productos.eliminar(producto_id)


# --- Reseñas ---

class Resena(BaseModel):
    cliente_id: Entero
    cliente_nombre: str = Field(default="", max_length=100)
    calificacion: Entero
    comentario: str = ""


@app.get("/productos/{producto_id}/resenas")
def listar_resenas(producto_id: str):
    return resenas.listar(producto_id)


@app.post("/productos/{producto_id}/resenas", status_code=201)
def registrar_resena(producto_id: str, r: Resena):
    return {"id": resenas.registrar(
        producto_id, r.cliente_id, r.calificacion, r.comentario, r.cliente_nombre)}


# --- Interfaz ---

@app.get("/", include_in_schema=False)
def interfaz():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
